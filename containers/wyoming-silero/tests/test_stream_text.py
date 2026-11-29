"""Unit and property tests for the streaming text pipeline."""
import random
import unittest

from stream_text import MarkdownStreamFilter, SentenceSplitter, StreamingTextPreparer
from text_prep import prepare_text
from wyoming_server import split_text


def normalize(text: str) -> str:
    return " ".join(text.split())


def stream_parts(text: str, chunk_sizes) -> list[str]:
    preparer = StreamingTextPreparer()
    parts: list[str] = []
    index = 0
    sizes = iter(chunk_sizes)
    while index < len(text):
        size = next(sizes)
        parts.extend(preparer.feed(text[index : index + size]))
        index += size
    parts.extend(preparer.finish())
    return parts


def random_sizes(text: str, seed: int, low: int = 1, high: int = 9):
    rng = random.Random(seed)
    sizes = []
    remaining = len(text)
    while remaining > 0:
        size = min(rng.randint(low, high), remaining)
        sizes.append(size)
        remaining -= size
    return sizes


# Realistic Russian assistant replies: headings, lists, units, dates, times,
# English words, markdown links, code, abbreviations and decimals.
SAMPLES = [
    "# Погода на сегодня\n\nСейчас **+32.0 °C**, ветер 5 м/с, влажность 40%.\n"
    "К вечеру похолодает до 20.3 градуса.\n\n"
    "- Утром: 15:30 — дождь 🌧️\n- Днём: солнечно, UV-индекс 7\n- Ночью: ясно\n\n"
    "Подробнее: [сайт](https://example.com/a.b?c=d). Тайм-аут 1.5 с.",
    "## Омлет\n\n1. Возьми 3 яйца и 50 мл молока.\n2. Взбей **венчиком** 30 секунд.\n"
    "3. Готовь на сковороде 5–7 минут при 180 °C.\n\nПриятного аппетита! 🍳",
    "Встреча назначена на 5 мая 2026 г. в 14:00. Она продлится 1.5 часа, т. е. до 15:30. "
    "См. стр. 42 и рис. 3.",
    "Вот пример:\n```python\nprint('hello')\nwhile True:\n    pass\n```\n"
    "Он выведет `hello` и зависнет.",
    "Скачай [архив](https://example.com/very/long/path/file.zip) и распакуй его. "
    "Инструкция: https://example.com/docs/install.html. Если не помогло — пиши в *поддержку*.",
    "Включи Wi-Fi и проверь IPv6. Зайди в Home Assistant, открой Settings → Devices. "
    "Термин VPN используется повсеместно. Цена — 12.99 USD.",
    "Это т. е. пример. А. С. Пушкин писал об этом в 1830 г. Ул. Ленина, д. 5. "
    "Тысячи людей, млн рублей, и т. д.",
    "| Город | Температура |\n|---|---|\n| Москва | 21.5 °C |\n| Сочи | 28 °C |\n\n"
    "Данные за 12.11.2026.",
    "Температура от 10 до 20 градусов. Количество — от 1 до 3 штук. "
    "Процент вырос с 5% до 7.5%.",
    "Он сказал: «Привет. Как дела?» Потом ушёл. Внутри было тихо… Очень тихо.",
    "Отлично! 🎉🎉 Всё готово 🚀\n\nЖду обратной связи 😊",
    "Очень длинное предложение без единой точки которое продолжается и продолжается "
    "и содержит много слов подряд чтобы проверить принудительную разбивку по словам "
    "когда лимит превышен " * 8 + "конец.",
]


class SentenceSplitterTest(unittest.TestCase):
    def split(self, *fragments: str) -> list[str]:
        splitter = SentenceSplitter()
        parts: list[str] = []
        for fragment in fragments:
            parts.extend(splitter.feed(fragment))
        parts.extend(splitter.finish())
        return parts

    def test_decimal_is_not_split(self):
        self.assertEqual(self.split("Цена 32.", "0 рубля."), ["Цена 32.0 рубля."])

    def test_time_and_percent_are_not_split(self):
        self.assertEqual(
            self.split("В 15:30 влажность 40", "%. Завтра 41", ".5%."),
            ["В 15:30 влажность 40%.", "Завтра 41.5%."],
        )

    def test_list_marker_is_not_a_sentence(self):
        self.assertEqual(
            self.split("1. Первый пункт\n", "2. Второй пункт\n"),
            ["1. Первый пункт", "2. Второй пункт"],
        )

    def test_russian_abbreviations_and_initials(self):
        parts = self.split("Это т. е. пример. ", "А. С. Пушкин писал в 1830 г. ")
        self.assertEqual(parts, ["Это т. е. пример.", "А. С. Пушкин писал в 1830 г."])
        self.assertNotIn("А.", parts)

    def test_newline_is_a_boundary(self):
        self.assertEqual(self.split("Строка без точки\nДругая строка"), ["Строка без точки", "Другая строка"])

    def test_long_run_is_force_flushed_at_a_word(self):
        splitter = SentenceSplitter()
        parts = splitter.feed("слово " * 400)
        self.assertTrue(parts)
        self.assertTrue(all(len(part) <= 700 for part in parts))
        self.assertTrue(all(not part.endswith("слов") for part in parts))
        parts.extend(splitter.finish())
        self.assertEqual(normalize(" ".join(parts)), normalize("слово " * 400))


class MarkdownFilterTest(unittest.TestCase):
    def test_fence_split_across_fragments_is_dropped(self):
        out = MarkdownStreamFilter()
        text = out.feed("Вот код:\n``") + out.feed("`python\nprint(1)\n``") + out.feed("`\nГотово.")
        text += out.finish()
        self.assertIn("Вот код:", text)
        self.assertIn("Готово.", text)
        self.assertNotIn("print", text)

    def test_unfinished_fence_is_dropped_at_the_end(self):
        out = MarkdownStreamFilter()
        text = out.feed("Смотри:\n```\nсекрет") + out.finish()
        self.assertNotIn("секрет", text)

    def test_link_split_across_fragments(self):
        out = MarkdownStreamFilter()
        text = out.feed("Открой [сай") + out.feed("т](https://exa") + out.feed("mple.com). Всё.")
        text += out.finish()
        self.assertIn("сайт", text)
        self.assertNotIn("http", text)
        self.assertNotIn("](", text)

    def test_bare_url_is_dropped(self):
        out = MarkdownStreamFilter()
        text = out.feed("Ссылка https://exa") + out.feed("mple.com/a?b=c и всё.") + out.finish()
        self.assertNotIn("http", text)
        self.assertIn("и всё.", text)

    def test_plain_brackets_survive(self):
        out = MarkdownStreamFilter()
        text = out.feed("Сноска [1] тут.") + out.finish()
        self.assertIn("[1]", text)


class StreamingEquivalenceTest(unittest.TestCase):
    """Streaming preparation must equal preparing the whole reply once."""

    def test_random_chunk_splits(self):
        for sample in SAMPLES:
            expected = normalize(" ".join(split_text(prepare_text(sample))))
            for seed in range(12):
                with self.subTest(sample=sample[:30], seed=seed):
                    sizes = random_sizes(sample, seed, 1, 25 if seed % 2 else 3)
                    actual = normalize(" ".join(stream_parts(sample, sizes)))
                    self.assertEqual(actual, expected)

    def test_character_by_character(self):
        for sample in SAMPLES:
            with self.subTest(sample=sample[:30]):
                expected = normalize(" ".join(split_text(prepare_text(sample))))
                actual = normalize(" ".join(stream_parts(sample, [1] * len(sample))))
                self.assertEqual(actual, expected)

    def test_emoji_only_yields_nothing(self):
        self.assertEqual(stream_parts("😊🙂", [1, 2]), [])


if __name__ == "__main__":
    unittest.main()
