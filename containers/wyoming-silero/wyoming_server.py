#!/usr/bin/env python3
import argparse
import asyncio
import contextlib
import logging
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial

import numpy as np
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.error import Error
from wyoming.event import Event
from wyoming.info import Attribution, Describe, Info, TtsProgram, TtsVoice
from wyoming.server import AsyncEventHandler, AsyncServer
from wyoming.tts import (
    Synthesize,
    SynthesizeChunk,
    SynthesizeStart,
    SynthesizeStop,
    SynthesizeStopped,
)

from stream_text import StreamingTextPreparer
from text_prep import prepare_text

_LOGGER = logging.getLogger(__name__)
_SENTENCE_RE = re.compile(r"(?<=[.!?…])\s+|\n+")
_MAX_CHARS = 700
_CHUNK_SAMPLES = 2048
_ATTRIBUTION = Attribution(name="Silero", url="https://github.com/snakers4/silero-models")

# Streaming limits. The queue bounds how far a client may run ahead of the
# synthesis worker; the text cap bounds what a single stream may accumulate.
_QUEUE_SIZE = 1024
_MAX_STREAM_CHARS = 20000
_GROUP_CHARS = 160
_MAX_GROUP_SENTENCES = 2


def split_text(text: str) -> list[str]:
    parts: list[str] = []
    for sentence in _SENTENCE_RE.split(text):
        sentence = sentence.strip()
        while len(sentence) > _MAX_CHARS:
            cut = sentence.rfind(" ", 0, _MAX_CHARS)
            cut = cut if cut > 0 else _MAX_CHARS
            parts.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            parts.append(sentence)
    return parts


def _to_pcm16(audio) -> np.ndarray:
    """Convert model output (torch tensor or array-like) to 16-bit PCM."""
    if hasattr(audio, "clamp"):
        audio = audio.clamp(-1, 1).numpy()
    return (np.asarray(audio, dtype=np.float32) * 32767).astype(np.int16)


class _StreamState:
    """State of one ``synthesize-start`` ... ``synthesize-stop`` request."""

    def __init__(self, speaker: str) -> None:
        self.speaker = speaker
        self.preparer = StreamingTextPreparer()
        self.started_at = time.monotonic()
        self.first_audio_at: float | None = None
        self.chars = 0
        self.parts = 0
        self.sentences = 0
        self.produced = False
        self.truncated = False


class SileroEventHandler(AsyncEventHandler):
    def __init__(self, info: Info, args, model, lock: asyncio.Lock, executor: ThreadPoolExecutor, *handler_args, **kwargs):
        super().__init__(*handler_args, **kwargs)
        self.info_event = info.event()
        self.args = args
        self.model = model
        self.lock = lock
        self.executor = executor
        # Events are queued for a per-connection worker so that reading the
        # socket is never blocked by synthesis (wyoming awaits handle_event
        # serially in AsyncEventHandler.run).
        self._queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=_QUEUE_SIZE)
        self._worker: asyncio.Task | None = None
        self._stream: _StreamState | None = None

    # -- event loop --------------------------------------------------------

    async def handle_event(self, event: Event) -> bool:
        if Describe.is_type(event.type) or (
            Synthesize.is_type(event.type)
            or SynthesizeStart.is_type(event.type)
            or SynthesizeChunk.is_type(event.type)
            or SynthesizeStop.is_type(event.type)
        ):
            return await self._submit(event)
        return True

    async def run(self) -> None:
        try:
            await super().run()
        except Exception:
            # wyoming 1.8 raises IncompleteReadError when the socket closes in
            # the middle of an event; a broken client must not log a traceback.
            _LOGGER.debug("Connection ended abruptly", exc_info=True)
        finally:
            await self.disconnect()

    async def disconnect(self) -> None:
        worker = self._worker
        self._worker = None
        self._stream = None
        if worker is not None:
            worker.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await worker
        # Release the socket promptly; wyoming does not close it after run().
        with contextlib.suppress(Exception):
            self.writer.close()
            await self.writer.wait_closed()

    async def _submit(self, event: Event) -> bool:
        if self._worker is not None and self._worker.done():
            return False
        if self._worker is None:
            self._worker = asyncio.create_task(self._worker_loop(), name="silero events")
        # Bounded queue: a client that floods chunks waits instead of growing
        # memory without limit.
        try:
            await asyncio.wait_for(self._queue.put(event), timeout=60)
        except TimeoutError:
            _LOGGER.error("Event queue is stuck, closing the connection")
            return False
        return True

    async def _worker_loop(self) -> None:
        while True:
            event = await self._queue.get()
            try:
                await self._dispatch(event)
            except asyncio.CancelledError:
                raise
            except OSError:
                # Client went away; its handler is being torn down.
                _LOGGER.debug("Write to client failed", exc_info=True)
                return
            except Exception:
                _LOGGER.exception("Error handling %s", event.type)
                try:
                    await self.write_event(Error(text="Silero TTS error", code="tts-error").event())
                except OSError:
                    return
                await self._abort_stream()

    async def _dispatch(self, event: Event) -> None:
        if Describe.is_type(event.type):
            await self.write_event(self.info_event)
            return

        if SynthesizeStart.is_type(event.type):
            await self._start_stream(SynthesizeStart.from_event(event))
            return

        if SynthesizeChunk.is_type(event.type):
            await self._handle_chunk(SynthesizeChunk.from_event(event))
            return

        if Synthesize.is_type(event.type):
            if self._stream is not None:
                # Sent for backwards compatibility after the chunks; the text
                # was already streamed, so speaking it again would duplicate.
                _LOGGER.debug("Ignoring synthesize during an active stream")
                return
            await self._handle_legacy(Synthesize.from_event(event))
            return

        if SynthesizeStop.is_type(event.type):
            if self._stream is None:
                _LOGGER.debug("Ignoring synthesize-stop without a stream")
                return
            await self._speak_parts(self._stream.preparer.finish())
            await self._finish_stream()
            return

    # -- streaming ---------------------------------------------------------

    def _resolve_speaker(self, voice) -> str:
        speaker = voice.name if voice and voice.name else self.args.default_speaker
        if speaker not in self.model.speakers:
            _LOGGER.warning("Unknown voice %r, using %s", speaker, self.args.default_speaker)
            speaker = self.args.default_speaker
        return speaker

    async def _start_stream(self, start: SynthesizeStart) -> None:
        if self._stream is not None:
            _LOGGER.warning("synthesize-start during an active stream, finishing it first")
            await self._finish_stream()
        self._stream = _StreamState(self._resolve_speaker(start.voice))
        # Emitted up front so that even an empty stream has valid audio.
        await self.write_event(
            AudioStart(rate=self.args.sample_rate, width=2, channels=1).event()
        )

    async def _handle_chunk(self, chunk: SynthesizeChunk) -> None:
        stream = self._stream
        if stream is None:
            _LOGGER.debug("Ignoring synthesize-chunk without synthesize-start")
            return

        text = chunk.text
        remaining = _MAX_STREAM_CHARS - stream.chars
        if remaining <= 0:
            if not stream.truncated:
                _LOGGER.warning("Stream exceeded %d chars, ignoring the rest", _MAX_STREAM_CHARS)
                stream.truncated = True
            return
        if len(text) > remaining:
            text = text[:remaining]
            if not stream.truncated:
                _LOGGER.warning("Stream exceeded %d chars, truncating", _MAX_STREAM_CHARS)
                stream.truncated = True
        stream.chars += len(text)
        await self._speak_parts(stream.preparer.feed(text))

    async def _speak_parts(self, parts: list[str]) -> None:
        if not parts:
            return
        self._stream.sentences += len(parts)
        index = 0
        if not self._stream.produced:
            # Speak the first sentence on its own: lowest possible latency.
            await self._speak(parts[0])
            index = 1
        while index < len(parts):
            group = parts[index]
            count = 1
            index += 1
            while (
                index < len(parts)
                and count < _MAX_GROUP_SENTENCES
                and len(group) + 1 + len(parts[index]) <= _GROUP_CHARS
            ):
                group += " " + parts[index]
                count += 1
                index += 1
            await self._speak(group)

    async def _speak(self, text: str) -> None:
        stream = self._stream
        if stream is None or not text:
            return
        try:
            async with self.lock:
                pcm = await asyncio.get_running_loop().run_in_executor(
                    self.executor, self._synthesize, text, stream.speaker
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.error("Failed to synthesize part: %r", text[:80], exc_info=True)
            return

        stream.parts += 1
        stream.produced = True
        if stream.first_audio_at is None:
            stream.first_audio_at = time.monotonic()
            _LOGGER.info(
                "Streaming: first audio after %.2f s (%d chars received)",
                stream.first_audio_at - stream.started_at,
                stream.chars,
            )

        rate, width, channels = self.args.sample_rate, 2, 1
        for start in range(0, len(pcm), _CHUNK_SAMPLES):
            await self.write_event(
                AudioChunk(
                    rate=rate,
                    width=width,
                    channels=channels,
                    audio=pcm[start : start + _CHUNK_SAMPLES].tobytes(),
                ).event()
            )

    async def _finish_stream(self) -> None:
        stream = self._stream
        if stream is None:
            return
        self._stream = None
        if stream.sentences and not stream.produced:
            await self.write_event(Error(text="Silero could not synthesize the text", code="tts-error").event())
        await self.write_event(AudioStop().event())
        await self.write_event(SynthesizeStopped().event())
        first = (
            f"{stream.first_audio_at - stream.started_at:.2f}s"
            if stream.first_audio_at is not None
            else "n/a"
        )
        _LOGGER.info(
            "Stream done: %d chars, %d parts, first audio %s, total %.2f s",
            stream.chars,
            stream.parts,
            first,
            time.monotonic() - stream.started_at,
        )

    async def _abort_stream(self) -> None:
        """Drop the current stream after an unexpected error."""
        stream, self._stream = self._stream, None
        if stream is None:
            return
        try:
            await self.write_event(AudioStop().event())
            await self.write_event(SynthesizeStopped().event())
        except OSError:
            pass

    # -- legacy single-shot request ---------------------------------------

    def _synthesize(self, text: str, speaker: str) -> np.ndarray:
        audio = self.model.apply_tts(text=text, speaker=speaker, sample_rate=self.args.sample_rate)
        return _to_pcm16(audio)

    async def _handle_legacy(self, synthesize: Synthesize) -> None:
        speaker = self._resolve_speaker(synthesize.voice)
        sentences = split_text(prepare_text(synthesize.text))
        _LOGGER.info("Synthesizing %d chars (%d parts) speaker=%s", len(synthesize.text), len(sentences), speaker)
        rate, width, channels = self.args.sample_rate, 2, 1
        await self.write_event(AudioStart(rate=rate, width=width, channels=channels).event())
        produced = False
        try:
            for sentence in sentences:
                try:
                    async with self.lock:
                        pcm = await asyncio.get_running_loop().run_in_executor(
                            self.executor, self._synthesize, sentence, speaker
                        )
                except asyncio.CancelledError:
                    raise
                except Exception:
                    _LOGGER.error("Failed to synthesize part: %r", sentence[:80], exc_info=True)
                    continue
                produced = True
                for start in range(0, len(pcm), _CHUNK_SAMPLES):
                    chunk = pcm[start : start + _CHUNK_SAMPLES]
                    await self.write_event(
                        AudioChunk(rate=rate, width=width, channels=channels, audio=chunk.tobytes()).event()
                    )
        finally:
            await self.write_event(AudioStop().event())
        if sentences and not produced:
            await self.write_event(Error(text="Silero could not synthesize the text", code="tts-error").event())


async def async_main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", default=os.getenv("MODEL_PATH", "/opt/models/silero.pt"))
    parser.add_argument("--model-name", default=os.getenv("SILERO_MODEL", "v5_6_ru"))
    parser.add_argument("--sample-rate", type=int, choices=(8000, 24000, 48000), default=int(os.getenv("SAMPLE_RATE", "24000")))
    parser.add_argument("--default-speaker", default=os.getenv("DEFAULT_SPEAKER", "aidar"))
    parser.add_argument("--num-threads", type=int, default=int(os.getenv("NUM_THREADS", "4")))
    parser.add_argument("--uri", default=os.getenv("URI", "tcp://0.0.0.0:10200"))
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO)

    import torch

    torch.set_num_threads(args.num_threads)
    _LOGGER.info("Loading Silero %s from %s", args.model_name, args.model_path)
    model = torch.package.PackageImporter(args.model_path).load_pickle("tts_models", "model")
    if args.default_speaker not in model.speakers:
        raise ValueError(f"DEFAULT_SPEAKER {args.default_speaker!r} not in {model.speakers}")
    model.apply_tts(text="Проверка.", speaker=args.default_speaker, sample_rate=args.sample_rate)  # warm-up

    info = Info(
        tts=[
            TtsProgram(
                name="Silero",
                description="Silero TTS Wyoming server",
                attribution=_ATTRIBUTION,
                installed=True,
                version=args.model_name,
                supports_synthesize_streaming=True,
                voices=[
                    TtsVoice(
                        name=speaker,
                        description=f"Silero {args.model_name} {speaker}",
                        attribution=_ATTRIBUTION,
                        installed=True,
                        languages=["ru"],
                        version=args.model_name,
                    )
                    for speaker in model.speakers
                ],
            )
        ]
    )

    # One worker thread keeps the model busy with a single synthesis at a time.
    # Unlike asyncio.Lock + to_thread, cancelling a request (client disconnect)
    # cannot release the lock while the abandoned call is still running.
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="silero")
    server = AsyncServer.from_uri(args.uri)
    _LOGGER.info(
        "Ready on %s (voices: %s, %d Hz, streaming enabled)",
        args.uri,
        ", ".join(model.speakers),
        args.sample_rate,
    )
    try:
        await server.run(partial(SileroEventHandler, info, args, model, asyncio.Lock(), executor))
    finally:
        executor.shutdown(wait=False)


if __name__ == "__main__":
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        pass
