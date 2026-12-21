#!/usr/bin/env python3
import argparse
import asyncio
import ctypes
import hashlib
import logging
import os
import tempfile
import wave
from functools import partial
from pathlib import Path

import onnx_asr
import onnxruntime as ort
from huggingface_hub import model_info, snapshot_download
from onnx_asr.loader import create_asr_resolver
from wyoming.asr import Transcribe, Transcript, TranscriptChunk, TranscriptStop
from wyoming.audio import AudioChunk, AudioStop
from wyoming.error import Error
from wyoming.event import Event
from wyoming.info import AsrModel, AsrProgram, Attribution, Describe, Info
from wyoming.server import AsyncEventHandler, AsyncServer

_LOGGER = logging.getLogger(__name__)


def latin_dominant(text: str) -> bool:
    """True when the letters of text are mostly Latin: the Russian model
    answers English speech with Latin gibberish (or none), so this routes
    the utterance to the English model instead."""
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    cyrillic = sum(1 for ch in text if "а" <= ch.lower() <= "я" or ch.lower() == "ё")
    return latin >= 3 and latin > cyrillic
_malloc_trim = ctypes.CDLL("libc.so.6").malloc_trim


def load_cached_model(name: str, cache_root: str, cache_key: str, revision: str | None, providers: list[str]):
    root = Path(cache_root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / hashlib.sha256(f"{name}\0{cache_key}\0{revision or ''}".encode()).hexdigest()
    if path.is_dir():
        return onnx_asr.load_model(name, path, providers=providers)

    resolver = create_asr_resolver(name, revision=revision)
    if not resolver.repo_id:
        raise ValueError("MODEL must be an onnx-asr model alias or Hugging Face repository")
    files = list(resolver.model_spec.file_patterns(None).values())
    patterns = ["README.md", "config.json", "config.yaml", *files]
    patterns += [file.removeprefix("**/") for file in files if file.startswith("**/")]
    patterns += [str(Path(file).with_suffix(".onnx?data")) for file in files if Path(file).suffix == ".onnx"]
    commit = model_info(resolver.repo_id, revision=revision).sha
    _LOGGER.info("Downloading %s revision=%s into %s", resolver.repo_id, commit, path)
    with tempfile.TemporaryDirectory(prefix=".download-", dir=root) as temporary:
        staging = Path(temporary) / "model"
        snapshot_download(resolver.repo_id, revision=commit, local_dir=staging, allow_patterns=patterns)
        model = onnx_asr.load_model(name, staging, providers=providers)
        staging.rename(path)
        return model


class GigaAMEventHandler(AsyncEventHandler):
    def __init__(self, info: Info, args, model, longform_model, en_model, model_lock: asyncio.Lock, *handler_args, **kwargs):
        super().__init__(*handler_args, **kwargs)
        self.info_event = info.event()
        self.args = args
        self.model = model
        self.longform_model = longform_model
        self.en_model = en_model
        self.model_lock = model_lock
        self.audio_buffer: bytearray | None = None
        self.audio_format: tuple[int, int, int] | None = None
        # Streaming partials: while audio streams in, the trailing window
        # is re-decoded every partial interval and the NEW words since the
        # last window decode are emitted as TranscriptChunk deltas (the
        # final Transcript at audio-stop stays authoritative/full).
        self.partial_task: asyncio.Task | None = None
        self.last_partial_audio_seconds = 0.0
        self.prev_window_text = ""

    def _buffer_seconds(self) -> float:
        if self.audio_buffer is None or self.audio_format is None:
            return 0.0
        rate, width, channels = self.audio_format
        per_second = rate * width * channels
        return len(self.audio_buffer) / per_second if per_second else 0.0

    def _maybe_schedule_partial(self) -> None:
        if self.partial_task is not None and not self.partial_task.done():
            return
        seconds = self._buffer_seconds()
        if seconds < self.args.partial_min_seconds:
            return
        if seconds - self.last_partial_audio_seconds < self.args.partial_interval_seconds:
            return
        if seconds > self.args.partial_window_seconds * 1.5:
            # Long utterance: partials stop (the window no longer covers
            # the start); the final decode still transcribes everything.
            return
        window = bytes(self.audio_buffer)
        window_seconds = seconds
        self.last_partial_audio_seconds = seconds
        self.partial_task = asyncio.create_task(self._emit_partial(window, window_seconds))

    async def _emit_partial(self, window: bytes, window_seconds: float) -> None:
        rate, width, channels = self.audio_format or (16000, 2, 1)
        wav_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                wav_path = tmp.name
            with wave.open(wav_path, "wb") as wav_file:
                wav_file.setnchannels(channels)
                wav_file.setsampwidth(width)
                wav_file.setframerate(rate)
                wav_file.writeframes(window)
            async with self.model_lock:
                text = await asyncio.to_thread(self.model.recognize, wav_path)
            # The latest window decode is the best guess so far for this
            # utterance: clients replace their partial with it (a delta
            # scheme duplicated words whenever the model corrected itself).
            if text and text != self.prev_window_text:
                self.prev_window_text = text
                await self.write_event(TranscriptChunk(text=text).event())
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.debug("Partial transcription failed", exc_info=True)
        finally:
            if wav_path:
                try:
                    os.unlink(wav_path)
                except FileNotFoundError:
                    pass

    async def handle_event(self, event: Event) -> bool:
        if AudioChunk.is_type(event.type):
            chunk = AudioChunk.from_event(event)
            chunk_format = (chunk.rate, chunk.width, chunk.channels)
            if self.audio_buffer is None:
                self.audio_buffer = bytearray()
                self.audio_format = chunk_format
            elif self.audio_format != chunk_format:
                raise ValueError(
                    f"Audio format changed within stream: {self.audio_format} -> {chunk_format}"
                )
            self.audio_buffer.extend(chunk.audio)
            self._maybe_schedule_partial()
            return True

        if AudioStop.is_type(event.type):
            if self.partial_task is not None and not self.partial_task.done():
                self.partial_task.cancel()
            if self.audio_buffer is None or self.audio_format is None:
                _LOGGER.warning("Received AudioStop without audio")
                await self.write_event(Transcript(text="").event())
                return False

            audio = self.audio_buffer
            rate, width, channels = self.audio_format
            self.audio_buffer = None
            self.audio_format = None

            bytes_per_second = rate * width * channels
            duration = len(audio) / bytes_per_second if bytes_per_second else 0.0

            wav_path = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                    wav_path = tmp.name
                with wave.open(wav_path, "wb") as wav_file:
                    wav_file.setnchannels(channels)
                    wav_file.setsampwidth(width)
                    wav_file.setframerate(rate)
                    wav_file.writeframes(audio)

                async with self.model_lock:
                    if duration >= self.args.longform_threshold_seconds:
                        _LOGGER.info(
                            "Longform transcription: %.2fs, batch_size=%d",
                            duration,
                            self.args.fr_batch_size,
                        )
                        segments = await asyncio.to_thread(
                            self.longform_model.recognize, wav_path, batch_size=self.args.fr_batch_size
                        )
                        text = " ".join(segment.text for segment in segments)
                    else:
                        text = await asyncio.to_thread(self.model.recognize, wav_path)

                if self.en_model is not None and latin_dominant(text):
                    # The Russian model does not answer English speech in
                    # English: rerun the same audio through the multilingual
                    # model, forced to English, and keep its text.
                    try:
                        en_text = await asyncio.to_thread(self.en_model.recognize, wav_path, language="en")
                    except Exception:
                        _LOGGER.debug("English reroute failed", exc_info=True)
                    else:
                        if en_text.strip():
                            _LOGGER.info("English reroute: %s", en_text)
                            text = en_text
                _LOGGER.info("Transcription: %s", text)
                await self.write_event(Transcript(text=text).event())
                # End the utterance explicitly: clients stop on
                # transcript-stop instead of waiting for the socket to close.
                await self.write_event(TranscriptStop().event())
            except Exception as err:
                _LOGGER.exception("Transcription failed")
                await self.write_event(Error(text=str(err), code="asr-error").event())
            finally:
                if wav_path:
                    try:
                        os.unlink(wav_path)
                    except FileNotFoundError:
                        pass
                _malloc_trim(0)
            return False

        if Transcribe.is_type(event.type):
            Transcribe.from_event(event)
            return True

        if Describe.is_type(event.type):
            await self.write_event(self.info_event)
            return True

        return True


async def async_main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=os.getenv("MODEL", "gigaam-multilingual-ctc"))
    parser.add_argument("--device", choices=("cpu", "cuda"), default=os.getenv("DEVICE", "cuda"))
    parser.add_argument("--model-cache-dir", default=os.getenv("MODEL_CACHE_DIR", "/models"))
    parser.add_argument("--model-cache-key", default=os.getenv("MODEL_CACHE_KEY", "default"))
    parser.add_argument("--model-revision", default=os.getenv("MODEL_REVISION"))
    parser.add_argument("--vad-dir", default=os.getenv("VAD_DIR", "/opt/models/vad"))
    parser.add_argument("--uri", default=os.getenv("URI", "tcp://0.0.0.0:10300"))
    parser.add_argument(
        "--fr-batch-size",
        type=int,
        default=int(os.getenv("FR_BATCH_SIZE", "1")),
    )
    parser.add_argument(
        "--longform-threshold-seconds",
        type=float,
        default=float(os.getenv("LONGFORM_THRESHOLD_SECONDS", "25")),
    )
    parser.add_argument(
        "--partial-interval-seconds",
        type=float,
        default=float(os.getenv("PARTIAL_INTERVAL_SECONDS", "2")),
        help="Audio seconds between windowed partial decodes while streaming",
    )
    parser.add_argument(
        "--partial-window-seconds",
        type=float,
        default=float(os.getenv("PARTIAL_WINDOW_SECONDS", "20")),
        help="Stop emitting partials once the buffered audio exceeds 1.5x this",
    )
    parser.add_argument(
        "--partial-min-seconds",
        type=float,
        default=float(os.getenv("PARTIAL_MIN_SECONDS", "3")),
        help="Minimum buffered audio before the first partial decode",
    )
    parser.add_argument(
        "--model-en",
        default=os.getenv("MODEL_EN", ""),
        help="Optional English-capable model (e.g. gigaam-v4-e2e-ctc) for English speech; empty disables the reroute",
    )
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    if args.model == "multilingual_ctc":
        args.model = "gigaam-multilingual-ctc"

    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO)

    providers = ["CUDAExecutionProvider", "CPUExecutionProvider"] if args.device == "cuda" else ["CPUExecutionProvider"]
    if args.device == "cuda" and "CUDAExecutionProvider" not in ort.get_available_providers():
        raise RuntimeError("ONNX Runtime CUDA provider is unavailable")
    _LOGGER.info("Loading ONNX ASR model=%s device=%s", args.model, args.device)
    model = load_cached_model(args.model, args.model_cache_dir, args.model_cache_key, args.model_revision, providers)
    if args.device == "cuda" and "CUDAExecutionProvider" not in model.asr._model.get_providers():
        raise RuntimeError("ONNX ASR model did not initialize on CUDA")
    en_model = None
    if args.model_en:
        _LOGGER.info("Loading English model=%s", args.model_en)
        en_model = load_cached_model(args.model_en, args.model_cache_dir, args.model_cache_key + "-en", args.model_revision, providers)
        _LOGGER.info("English model providers=%s", en_model.asr._model.get_providers())
    vad = onnx_asr.load_vad("pyannote", args.vad_dir, providers=["CPUExecutionProvider"])
    longform_model = model.with_vad(vad)
    _malloc_trim(0)

    is_multilingual_ctc = args.model == "gigaam-multilingual-ctc"
    is_e2e_ctc = args.model.startswith(("gigaam-v3-e2e", "gigaam-v4-e2e"))
    # HA hides an STT engine that advertises no language; v4 covers both.
    e2e_languages = ["ru", "en"] if args.model.startswith("gigaam-v4") else ["ru"]
    is_salute = is_multilingual_ctc or is_e2e_ctc
    attribution = Attribution(
        name="SaluteDevelopers" if is_salute else "onnx-asr",
        url="https://github.com/salute-developers/GigaAM" if is_salute else "https://github.com/istupakov/onnx-asr",
    )
    info = Info(
        asr=[
            AsrProgram(
                name="GigaAM" if is_multilingual_ctc else "ONNX ASR",
                description="Wyoming ONNX ASR server",
                attribution=attribution,
                installed=True,
                version="1",
                models=[
                    AsrModel(
                        name="GigaAM Multilingual CTC 220M" if is_multilingual_ctc else args.model,
                        description="GigaAM multilingual 220M CTC model" if is_multilingual_ctc else args.model,
                        attribution=attribution,
                        installed=True,
                        languages=["ru", "en", "kk", "ky", "uz"]
                        if is_multilingual_ctc
                        else (e2e_languages if is_e2e_ctc else []),
                        version="1",
                    )
                ],
            )
        ]
    )

    server = AsyncServer.from_uri(args.uri)
    model_lock = asyncio.Lock()
    _LOGGER.info(
        "Ready on %s (longform >= %.1fs, batch_size=%d)",
        args.uri,
        args.longform_threshold_seconds,
        args.fr_batch_size,
    )
    await server.run(partial(GigaAMEventHandler, info, args, model, longform_model, en_model, model_lock))


def main() -> None:
    asyncio.run(async_main())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
