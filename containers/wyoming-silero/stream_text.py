"""Incremental text preparation for streaming (LLM token by token) input.

``prepare_text`` in :mod:`text_prep` is written for a complete reply: it drops
markdown, links, code blocks and URLs and spells out numbers. Applying it to
arbitrary fragments would be wrong, so this module cuts the incoming stream into
pieces that are safe to prepare on their own:

1. :class:`MarkdownStreamFilter` consumes fragments and removes the constructs
   that only make sense as a whole: fenced code blocks (`````...`````), markdown
   links and images (kept as text / dropped) and bare URLs. Nothing is emitted
   until the construct is complete, so a construct split across chunks is never
   spoken as fragments and code is never spoken at all.
2. :class:`SentenceSplitter` cuts the filtered text into complete sentences at
   sentence punctuation or newlines. It refuses boundaries inside numbers
   (``32.0``), list markers (``1. ``), abbreviations (``т. е.``, ``г.``,
   ``стр.``) and initials, and force-flushes a very long run at a word
   boundary (:data:`MAX_CHARS`).
3. :class:`StreamingTextPreparer` applies :func:`text_prep.prepare_text` to each
   complete sentence and drops pieces that become empty (emoji only).

Concatenating the pieces of a stream equals preparing the whole text once, which
is what the legacy (single :class:`~wyoming.tts.Synthesize`) path does.
"""
import re

from text_prep import prepare_text

MAX_CHARS = 700
"""Force a flush of a run without sentence punctuation after this many chars."""

MAX_HOLD = 4096
"""Stop waiting for a markdown construct to close after this many chars."""

_WS_RE = re.compile(r"\s+")
_WHITESPACE_RE = re.compile(r"\s")

# Fenced code blocks, markdown links/images, bare URLs. Mirrors the order in
# text_prep._MARKDOWN, but computed incrementally.
_TOKEN_RE = re.compile(r"```|!\[|\[|https?://")

# A suffix that may still grow into one of the tokens above ("https:/" + "/").
_PARTIAL_PREFIX_RE = re.compile(r"(?:h|ht|htt|http|https|https:|https:/|!|!\[|\[|`|``)\Z")

# Characters that may close a sentence after its punctuation.
_CLOSERS = "\"')]}\u00bb\u201d\u2019\u203a"

# Russian/Latin abbreviations that end in a period without ending a sentence.
_ABBREVIATIONS = {
    "акад", "в", "вв", "г", "гг", "гр", "д", "доц", "др", "изд", "им", "коп",
    "млн", "млрд", "напр", "обл", "ок", "п", "пр", "проф", "проч", "ред", "рис",
    "р", "руб", "с", "см", "соч", "стр", "т", "тов", "тыс", "ул", "чел", "шт",
    "э", "dr", "etc", "fig", "mr", "mrs", "ms", "no", "vs",
}

# "1." at the start of a line is a list marker, not a sentence end.
_LIST_MARKER_RE = re.compile(r"(?:^|\n)[ \t]*\d{1,2}$")
_WORD_BEFORE_DOT_RE = re.compile(r"([^\W\d_]+)$")
_NEXT_CHAR_OK_RE = re.compile(r"[0-9«\"'(\[¡¿\u2018\u201c]")


def prepare_part(text: str) -> str:
    """Prepare one complete piece of text for the model."""
    return _WS_RE.sub(" ", prepare_text(text)).strip()


def _trailing_backticks(text: str) -> int:
    count = 0
    for char in reversed(text):
        if char != "`" or count == 2:
            break
        count += 1
    return count


class MarkdownStreamFilter:
    """Incrementally removes constructs that must not be split."""

    def __init__(self) -> None:
        self._buf = ""
        self._in_fence = False
        self._in_url = False

    def feed(self, fragment: str) -> str:
        """Add a fragment, return the text that is safe to process further."""
        self._buf += fragment
        return self._drain(final=False)

    def finish(self) -> str:
        """Flush at the end of the stream."""
        text = self._drain(final=True)
        self._buf = ""
        self._in_fence = False
        self._in_url = False
        return text

    # -- internals ---------------------------------------------------------

    def _drain(self, final: bool) -> str:
        out: list[str] = []
        while True:
            if self._in_url:
                # Dropping the rest of a URL that never ended (see MAX_HOLD).
                boundary = _WHITESPACE_RE.search(self._buf)
                if boundary is None:
                    self._buf = ""
                    break
                self._in_url = False
                self._buf = self._buf[boundary.start() :]
                continue

            if self._in_fence:
                end = self._buf.find("```")
                if end < 0:
                    if final:
                        self._buf = ""  # Unfinished code block: never speak it.
                        break
                    # Keep only a possible partial closing fence.
                    keep = _trailing_backticks(self._buf)
                    self._buf = self._buf[len(self._buf) - keep :] if keep else ""
                    break
                self._buf = self._buf[end + 3 :]
                self._in_fence = False
                out.append(" ")
                continue

            match = _TOKEN_RE.search(self._buf)
            if match is None:
                if final:
                    out.append(self._buf)
                    self._buf = ""
                else:
                    keep = _PARTIAL_PREFIX_RE.search(self._buf)
                    cut = keep.start() if keep else len(self._buf)
                    out.append(self._buf[:cut])
                    self._buf = self._buf[cut:]
                break

            start = match.start()
            token = match.group(0)
            out.append(self._buf[:start])

            if token == "```":
                self._buf = self._buf[start + 3 :]
                self._in_fence = True
                out.append(" ")
                continue

            if token in ("[", "!["):
                consumed, replacement, hold = self._resolve_link(start, final)
                if hold:
                    self._buf = self._buf[start:]
                    break
                out.append(replacement)
                self._buf = self._buf[start + consumed :]
                continue

            # Bare URL: drop everything up to the next whitespace.
            boundary = _WHITESPACE_RE.search(self._buf, match.end())
            if boundary is None:
                if final:
                    self._buf = ""
                elif len(self._buf) - start > MAX_HOLD:
                    self._buf = ""
                    self._in_url = True
                else:
                    self._buf = self._buf[start:]
                out.append(" ")
                break
            self._buf = self._buf[boundary.start() :]
            out.append(" ")

        return "".join(out)

    def _resolve_link(self, start: int, final: bool) -> tuple[int, str, bool]:
        """Resolve ``[text](url)`` / ``![alt](url)`` at *start*.

        Returns ``(consumed, replacement, hold)``: how many characters of
        ``self._buf[start:]`` were consumed, what to emit instead, and whether
        more text is needed before deciding.
        """
        buf = self._buf
        image = buf.startswith("![", start)
        open_bracket = start + 1 if image else start
        close = buf.find("]", open_bracket + 1)

        if close < 0:
            if final or len(buf) - start > MAX_HOLD:
                # Not a link after all: keep it (prepare_text strips the
                # brackets) instead of dropping text forever.
                return (open_bracket - start + 1, buf[start : open_bracket + 1], False)
            return (0, "", True)

        paren = close + 1
        if paren >= len(buf):
            if final:
                return (close + 1 - start, buf[start : close + 1], False)
            return (0, "", True)

        if buf[paren] != "(":
            # Plain brackets such as "[1]": nothing to unwrap.
            return (close + 1 - start, buf[start : close + 1], False)

        end = buf.find(")", paren + 1)
        if end < 0:
            if final or len(buf) - start > MAX_HOLD:
                return (paren - start, buf[start:paren], False)
            return (0, "", True)

        if image:
            return (end + 1 - start, " ", False)
        return (end + 1 - start, buf[open_bracket + 1 : close], False)


class SentenceSplitter:
    """Cuts a text stream into complete sentences."""

    def __init__(self) -> None:
        self._buf = ""

    def feed(self, text: str) -> list[str]:
        self._buf += text
        parts: list[str] = []
        while True:
            cut = self._find_cut(self._buf)
            if cut is None:
                break
            end, resume = cut
            part = self._buf[:end].strip()
            self._buf = self._buf[resume:]
            if part:
                parts.append(part)

        while len(self._buf) > MAX_CHARS:
            cut = self._buf.rfind(" ", 0, MAX_CHARS)
            cut = cut if cut > 0 else MAX_CHARS
            part = self._buf[:cut].strip()
            self._buf = self._buf[cut:].lstrip()
            if part:
                parts.append(part)
        return parts

    def finish(self) -> list[str]:
        remaining = self._buf.strip()
        self._buf = ""
        return [remaining] if remaining else []

    # -- internals ---------------------------------------------------------

    @staticmethod
    def _find_cut(text: str) -> tuple[int, int] | None:
        """Return ``(cut_at, resume_at)`` for the first complete sentence."""
        index = 0
        length = len(text)
        while index < length:
            char = text[index]
            if char == "\n":
                return index, index + 1
            if char not in ".!?…":
                index += 1
                continue

            end = index
            while end < length and text[end] in ".!?…":
                end += 1
            while end < length and text[end] in _CLOSERS:
                end += 1

            # The boundary is only known once something follows it: "32." may
            # still become "32.0" in the next chunk.
            if end >= length or not text[end].isspace():
                index = end
                continue

            if char == "." and _is_abbreviation(text, index):
                index = end
                continue

            following = end
            while following < length and text[following].isspace():
                following += 1
            if following < length and not (
                text[following].isupper() or _NEXT_CHAR_OK_RE.match(text[following])
            ):
                # Lowercase continuation: likely "т. е." or a stray period.
                index = end
                continue

            return end, following
        return None


def _is_abbreviation(text: str, dot: int) -> bool:
    """True if the period at *dot* most likely belongs to an abbreviation."""
    before = text[:dot]
    if _LIST_MARKER_RE.search(before):
        return True
    word = _WORD_BEFORE_DOT_RE.search(before)
    if word is None:
        return False  # "32." -> number, not an abbreviation
    token = word.group(1)
    if len(token) == 1:
        return True  # Initial or "г.", "т." (and therefore "т. е.")
    return token.lower() in _ABBREVIATIONS


class StreamingTextPreparer:
    """Turns arbitrary text fragments into prepared sentences."""

    def __init__(self) -> None:
        self._filter = MarkdownStreamFilter()
        self._splitter = SentenceSplitter()

    def feed(self, fragment: str) -> list[str]:
        if not fragment:
            return []
        return self._prepare(self._splitter.feed(self._filter.feed(fragment)))

    def finish(self) -> list[str]:
        raw = self._splitter.feed(self._filter.finish())
        raw.extend(self._splitter.finish())
        return self._prepare(raw)

    @staticmethod
    def _prepare(sentences: list[str]) -> list[str]:
        parts = (prepare_part(sentence) for sentence in sentences)
        return [part for part in parts if part]
