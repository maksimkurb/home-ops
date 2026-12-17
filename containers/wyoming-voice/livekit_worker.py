#!/usr/bin/env python3
"""LiveKit voice dialog worker for the unified voice container.

The browser joins a LiveKit room and publishes its microphone. This worker:

- streams the microphone audio through the local GigaAM Wyoming STT (partials
  and the final transcript are published immediately over LiveKit data);
- keeps the chat dialog on the Cublyverse backend (`Cublyverse /internal/food/
  voice/turn`) and forwards the AG-UI-subset events over LiveKit data:
  streamed answer text, reasoning text, tool steps and proposal cards;
- streams the final assistant answer only (never the chain-of-thought or the
  proposal JSON) through the local Silero Wyoming TTS into the room;
- routes browser controls from LiveKit data to the backend: text turns,
  cancel/interrupt, and accept/reject/edit of proposal cards.

The legacy voice WebSocket and the standalone LLM pipeline are not used.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import struct
import time
from dataclasses import dataclass
from typing import Any

from livekit import rtc
from livekit.agents import AgentServer, cli

logger = logging.getLogger("cublyverse.voice.worker")

DEFAULT_STT_URI = "tcp://127.0.0.1:10300"
DEFAULT_TTS_URI = "tcp://127.0.0.1:10200"
DEFAULT_TTS_VOICE = "aidar"
DEFAULT_TTS_SAMPLE_RATE = 24000
DEFAULT_BACKEND_URL = "http://cublyverse.default.svc.cluster.local:8080"

SERVER_TOPIC = "cublyverse.food.voice"
CLIENT_TOPIC = "cublyverse.food.voice.client"

STT_SAMPLE_RATE = 16000
STT_FRAME_BYTES = 3200  # 100 ms of PCM16 mono 16 kHz
STT_SPEECH_RMS = 0.02
STT_HANGOVER_FRAMES = 5  # 500 ms
STT_MIN_SPEECH_FRAMES = 3  # 300 ms
STT_MAX_SPEECH_FRAMES = 80  # 8 s, same cap as the Go segmenter

# Keep the microphone gated while the assistant speaks and for a short tail
# after the audio has left the SFU: browser/network buffers plus room reverb
# otherwise feed the TTS answer back into STT as a new user turn.
TTS_ECHO_TAIL_SECONDS = 1.0
TTS_CANCEL_TAIL_SECONDS = 0.6
TTS_PLAYOUT_TIMEOUT = 60.0

VOICE_ERROR_TEXTS = {
    "voice_disabled": "Голос не настроен на сервере.",
    "stt_failed": "Не удалось распознать речь. Попробуйте ещё раз.",
    "agent_failed": "Ассистент недоступен. Попробуйте позже.",
    "agent_invalid": "Ассистент ответил непонятно. Попробуйте переформулировать.",
    "too_long": "Слишком длинная запись. Говорите короче.",
    "rate_limited": "Слишком много голосовых запросов. Подождите немного.",
    "canceled": "Отменено.",
    "not_found": "Голосовая сессия не найдена.",
}


# ── Wyoming protocol (local TCP only) ───────────────────────────────────────


def _wyo_address(uri: str) -> tuple[str, int]:
    if uri.startswith("tcp://"):
        uri = uri[6:]
    host, _, port = uri.rpartition(":")
    if not host or not port:
        raise ValueError(f"bad wyoming uri: {uri!r}")
    return host, int(port)


async def _wyo_send(
    writer: asyncio.StreamWriter,
    event: dict[str, Any],
    payload: bytes | None = None,
) -> None:
    event = dict(event)
    data: bytes | None = None
    if event.get("data") is not None:
        data = json.dumps(event["data"], ensure_ascii=False).encode("utf-8")
        event["data_length"] = len(data)
    if payload:
        event["payload_length"] = len(payload)
    writer.write(json.dumps(event, ensure_ascii=False).encode("utf-8") + b"\n")
    if data:
        writer.write(data)
    if payload:
        writer.write(payload)
    await writer.drain()


async def _wyo_read(reader: asyncio.StreamReader) -> dict[str, Any]:
    line = await reader.readline()
    if not line:
        raise EOFError("wyoming connection closed")
    event = json.loads(line.decode("utf-8"))
    data_length = int(event.get("data_length") or 0)
    if data_length:
        raw = await reader.readexactly(data_length)
        event["data"] = json.loads(raw.decode("utf-8")) if raw else None
    payload_length = int(event.get("payload_length") or 0)
    if payload_length:
        event["payload"] = await reader.readexactly(payload_length)
    return event


async def wyoming_transcribe_stream(
    uri: str,
    language: str,
    frames: asyncio.Queue[bytes | None],
    on_partial: Any,
) -> str:
    """Recognises one ongoing utterance; returns the final transcript.

    Frames are forwarded as they arrive so GigaAM can emit live partial
    transcripts; `None` in the queue ends the utterance (audio-stop).
    """
    reader, writer = await asyncio.open_connection(*_wyo_address(uri))
    writer_task: asyncio.Task[None] | None = None
    try:
        request: dict[str, Any] = {"type": "transcribe"}
        if language:
            request["data"] = {"language": language}
        await _wyo_send(writer, request)
        await _wyo_send(
            writer,
            {
                "type": "audio-start",
                "data": {"rate": STT_SAMPLE_RATE, "width": 2, "channels": 1, "timestamp": 0},
            },
        )

        async def pump_audio() -> None:
            timestamp = 0
            while True:
                frame = await frames.get()
                if frame is None:
                    await _wyo_send(writer, {"type": "audio-stop"})
                    try:
                        if writer.can_write_eof():
                            writer.write_eof()
                    except (OSError, RuntimeError):
                        pass
                    return
                await _wyo_send(
                    writer,
                    {
                        "type": "audio-chunk",
                        "data": {
                            "rate": STT_SAMPLE_RATE,
                            "width": 2,
                            "channels": 1,
                            "timestamp": timestamp,
                        },
                    },
                    payload=frame,
                )
                timestamp += int(len(frame) * 1000 / (STT_SAMPLE_RATE * 2))

        writer_task = asyncio.create_task(pump_audio())
        final = ""
        latest = ""
        while True:
            event = await asyncio.wait_for(_wyo_read(reader), timeout=90.0)
            if writer_task.done() and writer_task.exception() is not None:
                raise writer_task.exception()  # type: ignore[misc]
            kind = event.get("type")
            data = event.get("data") or {}
            if kind == "transcript-chunk":
                text = str(data.get("text") or "").strip()
                if text:
                    latest = text
                    await on_partial(text)
            elif kind == "transcript":
                text = str(data.get("text") or "").strip()
                if data.get("partial"):
                    if text:
                        latest = text
                        await on_partial(text)
                else:
                    final = text
                    break
            elif kind in ("transcript-stop", "transcription-stopped"):
                break
            elif kind == "error":
                raise RuntimeError(f"gigaam error: {data}")
        return final or latest
    finally:
        if writer_task is not None and not writer_task.done():
            writer_task.cancel()
            try:
                await writer_task
            except (asyncio.CancelledError, Exception):
                pass
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


async def wyoming_synthesize_stream(
    uri: str,
    text: str,
    voice: str | None,
    source: rtc.AudioSource,
    sample_rate: int,
    generation: int,
    is_current: Any,
) -> bool:
    """Streams Silero TTS audio into the room audio source.

    Returns True when completed, False when interrupted by a newer generation.
    """
    reader, writer = await asyncio.open_connection(*_wyo_address(uri))
    try:
        data: dict[str, Any] = {"text": text}
        if voice:
            data["voice"] = {"name": voice}
        await _wyo_send(writer, {"type": "synthesize", "data": data})
        pending = bytearray()
        frame_bytes = sample_rate // 10 * 2  # 100 ms of PCM16 mono

        async def push_ready() -> bool:
            while len(pending) >= frame_bytes:
                if not is_current(generation):
                    return False
                chunk = bytes(pending[:frame_bytes])
                del pending[:frame_bytes]
                await source.capture_frame(
                    rtc.AudioFrame(
                        data=chunk,
                        sample_rate=sample_rate,
                        num_channels=1,
                        samples_per_channel=len(chunk) // 2,
                    )
                )
            return True

        while True:
            event = await asyncio.wait_for(_wyo_read(reader), timeout=90.0)
            if not is_current(generation):
                return False
            kind = event.get("type")
            data = event.get("data") or {}
            if kind == "audio-start":
                rate = int(data.get("rate") or sample_rate)
                if rate != sample_rate:
                    logger.warning("tts sample rate mismatch: got %d, source %d", rate, sample_rate)
            elif kind == "audio-chunk":
                chunk = event.get("payload") or b""
                if chunk:
                    pending.extend(chunk)
                    if not await push_ready():
                        return False
            elif kind in ("audio-stop", "synthesis-stopped"):
                break
            elif kind == "error":
                raise RuntimeError(f"silero tts error: {data}")
        if not is_current(generation):
            return False
        if len(pending) >= 2:
            take = (len(pending) // 2) * 2
            chunk = bytes(pending[:take])
            pending.clear()
            await source.capture_frame(
                rtc.AudioFrame(
                    data=chunk,
                    sample_rate=sample_rate,
                    num_channels=1,
                    samples_per_channel=len(chunk) // 2,
                )
            )
        return is_current(generation)
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


# ── voice session ───────────────────────────────────────────────────────────


@dataclass
class VoiceConfig:
    stt_uri: str
    tts_uri: str
    tts_voice: str
    tts_sample_rate: int
    backend_url: str
    stt_language: str


def load_voice_config() -> VoiceConfig:
    return VoiceConfig(
        stt_uri=os.environ.get("LIVEKIT_STT_URI", DEFAULT_STT_URI),
        tts_uri=os.environ.get("LIVEKIT_TTS_URI", DEFAULT_TTS_URI),
        tts_voice=os.environ.get("LIVEKIT_TTS_VOICE", DEFAULT_TTS_VOICE),
        tts_sample_rate=int(
            os.environ.get("LIVEKIT_TTS_SAMPLE_RATE", str(DEFAULT_TTS_SAMPLE_RATE))
        ),
        backend_url=os.environ.get("CUBLYVERSE_API_URL", DEFAULT_BACKEND_URL).rstrip("/"),
        stt_language=os.environ.get("LIVEKIT_STT_LANGUAGE", "ru"),
    )


def frame_rms(pcm: bytes) -> float:
    n = len(pcm) // 2
    if n <= 0:
        return 0.0
    total = 0.0
    for (sample,) in struct.iter_unpack("<h", pcm[: n * 2]):
        v = sample / 32768.0
        total += v * v
    return math.sqrt(total / n)


class VoiceRoomSession:
    """One LiveKit room: audio STT/TTS bridge and the chat/proposal protocol."""

    def __init__(self, ctx: Any, config: VoiceConfig, metadata: dict[str, Any]) -> None:
        self.ctx = ctx
        self.room: rtc.Room = ctx.room
        self.config = config
        self.dialog_token = str(metadata.get("dialog_token") or "")
        self.workspace_id = str(metadata.get("workspace_id") or "")
        self.screen = str(metadata.get("screen") or "home")
        self.week = str(metadata.get("week") or "")
        self.http: Any = None
        self.audio_source: rtc.AudioSource | None = None
        self.stop_event = asyncio.Event()
        self.participant_tasks: dict[str, asyncio.Task[None]] = {}
        self.participant_seen = False
        self.disconnect_timer: asyncio.TimerHandle | None = None

        self.send_lock = asyncio.Lock()
        self.state_lock = asyncio.Lock()

        # Utterance segmentation / STT.
        self.carry = bytearray()
        self.seg_active = False
        self.seg_speech = 0
        self.seg_silence = 0
        self.seg_frames: list[bytes] = []
        self.seg_queue: asyncio.Queue[bytes | None] | None = None
        self.seg_task: asyncio.Task[str] | None = None
        self.seg_partial = ""
        self.seg_last_partial = ""
        self.seg_id = 0
        self.utterance_seq = 0
        self.active_utterance = 0

        # Dialog turn (one at a time) and TTS.
        self.turn_seq = 0
        self.turn_task: asyncio.Task[None] | None = None
        self.turn_active = False
        self.tts_gen = 0
        self.tts_task: asyncio.Task[Any] | None = None
        self.tts_active = False
        self.echo_gate_until = 0.0
        self.http_tasks: set[asyncio.Task[Any]] = set()

    def register_events(self) -> None:
        """Registers room handlers before ctx.connect().

        Existing remote tracks subscribe asynchronously right after the room
        connects; attaching handlers afterwards misses their track_subscribed
        event and leaves the browser microphone silent.
        """
        room = self.room
        room.on("track_subscribed", self._on_track_subscribed)
        room.on("track_unsubscribed", self._on_track_unsubscribed)
        room.on("data_received", self._on_data_received)
        room.on("participant_connected", self._on_participant_connected)
        room.on("participant_disconnected", self._on_participant_disconnected)
        room.on("disconnected", self._on_disconnected)

    async def start(self) -> None:
        import aiohttp

        self.http = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=180, sock_connect=10)
        )
        room = self.room

        # Publish the agent's audio track now so clients attach it when they
        # subscribe; the source stays silent until TTS is queued.
        self.audio_source = rtc.AudioSource(self.config.tts_sample_rate, 1)
        track = rtc.LocalAudioTrack.create_audio_track("voice", self.audio_source)
        options = rtc.TrackPublishOptions()
        options.source = rtc.TrackSource.SOURCE_MICROPHONE
        await room.local_participant.publish_track(track, options)

        for participant in room.remote_participants.values():
            self.participant_seen = True
            self._subscribe_participant_tracks(participant)

        logger.info(
            "voice room session started room=%s workspace=%s screen=%s week=%s",
            room.name,
            self.workspace_id,
            self.screen,
            self.week,
        )

    def _subscribe_participant_tracks(self, participant: Any) -> None:
        try:
            publications = participant.track_publications.values()
        except Exception:
            return
        for publication in publications:
            track = getattr(publication, "track", None)
            if track is not None and getattr(track, "kind", None) == rtc.TrackKind.KIND_AUDIO:
                self._start_track_pump(track)

    def _on_participant_connected(self, participant: Any) -> None:
        self.participant_seen = True
        if self.disconnect_timer is not None:
            self.disconnect_timer.cancel()
            self.disconnect_timer = None
        self._subscribe_participant_tracks(participant)

    def _on_participant_disconnected(self, participant: Any) -> None:
        del participant
        if self.room.remote_participants:
            return
        if self.disconnect_timer is None:
            loop = asyncio.get_running_loop()
            self.disconnect_timer = loop.call_later(3.0, self._maybe_stop_empty_room)

    def _maybe_stop_empty_room(self) -> None:
        self.disconnect_timer = None
        if not self.room.remote_participants:
            self.stop_event.set()

    def _on_disconnected(self, reason: Any = None) -> None:
        logger.info("voice room disconnected reason=%s", reason)
        self.stop_event.set()

    def _on_track_subscribed(self, track: Any, publication: Any, participant: Any) -> None:
        del publication
        if getattr(participant, "identity", "") == self.room.local_participant.identity:
            return
        if getattr(track, "kind", None) == rtc.TrackKind.KIND_AUDIO:
            logger.info(
                "audio track subscribed participant=%s track=%s",
                getattr(participant, "identity", ""),
                self._track_key(track),
            )
            self._start_track_pump(track)

    def _on_track_unsubscribed(self, track: Any, publication: Any, participant: Any) -> None:
        del publication, participant
        key = self._track_key(track)
        task = self.participant_tasks.pop(key, None)
        if task is not None and not task.done():
            task.cancel()

    @staticmethod
    def _track_key(track: Any) -> str:
        return str(getattr(track, "sid", id(track)))

    def _start_track_pump(self, track: Any) -> None:
        key = self._track_key(track)
        existing = self.participant_tasks.get(key)
        if existing is not None and not existing.done():
            return
        self.participant_tasks[key] = asyncio.create_task(
            self._audio_pump(track), name=f"audio-pump-{key}"
        )

    def _on_data_received(self, packet: Any) -> None:
        topic = getattr(packet, "topic", None)
        if topic and topic != CLIENT_TOPIC:
            return
        try:
            payload = json.loads(bytes(packet.data).decode("utf-8"))
        except Exception:
            return
        if not isinstance(payload, dict):
            return
        task = asyncio.create_task(self._handle_client_message(payload))
        self.http_tasks.add(task)
        task.add_done_callback(self.http_tasks.discard)

    async def publish_event(self, event: dict[str, Any]) -> None:
        try:
            payload = json.dumps(event, ensure_ascii=False)
            async with self.send_lock:
                await self.room.local_participant.publish_data(
                    payload, reliable=True, topic=SERVER_TOPIC
                )
        except Exception as exc:
            logger.debug("publish event failed: %s", exc)

    async def publish_error(self, code: str, message: str | None = None) -> None:
        await self.publish_event(
            {
                "type": "RUN_ERROR",
                "code": code,
                "message": message or VOICE_ERROR_TEXTS.get(code, "Голос не сработал."),
            }
        )

    # ── audio input / segmentation / streaming STT ────────────────────────

    def _mic_gated(self) -> bool:
        return self.tts_active or time.monotonic() < self.echo_gate_until

    def _discard_capture(self) -> None:
        """Drops the current partial utterance and its in-flight STT task."""
        task = self.seg_task
        if task is not None and not task.done():
            task.cancel()
        self.seg_active = False
        self.seg_speech = 0
        self.seg_silence = 0
        self.seg_frames = []
        self.seg_queue = None
        self.seg_task = None
        self.seg_partial = ""
        self.seg_last_partial = ""
        self.utterance_seq += 1
        self.active_utterance = self.utterance_seq

    async def _audio_pump(self, track: Any) -> None:
        stream = None
        try:
            stream = rtc.AudioStream(
                track,
                sample_rate=STT_SAMPLE_RATE,
                num_channels=1,
                frame_size_ms=100,
            )
            async for frame_event in stream:
                frame = frame_event.frame
                data = bytes(frame.data)
                if not data:
                    continue
                self.carry.extend(data)
                while len(self.carry) >= STT_FRAME_BYTES:
                    pcm = bytes(self.carry[:STT_FRAME_BYTES])
                    del self.carry[:STT_FRAME_BYTES]
                    await self._handle_pcm_frame(pcm)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("audio pump stopped: %s", exc)
        finally:
            if stream is not None:
                try:
                    await stream.aclose()
                except Exception:
                    pass

    async def _handle_pcm_frame(self, pcm: bytes) -> None:
        if self._mic_gated():
            if self.seg_active or self.seg_task is not None or self.seg_queue is not None:
                self._discard_capture()
            return
        is_speech = frame_rms(pcm) >= STT_SPEECH_RMS
        if is_speech:
            if not self.seg_active:
                self.seg_active = True
                self.seg_speech = 0
                self.seg_silence = 0
                self.seg_frames = []
                self.seg_partial = ""
                self.seg_last_partial = ""
                self.seg_queue = None
                self.seg_task = None
            self.seg_speech += 1
            self.seg_silence = 0
            if self.seg_speech == STT_MIN_SPEECH_FRAMES:
                await self.barge_in()
                self.seg_id += 1
                self.utterance_seq += 1
                self.active_utterance = self.utterance_seq
                await self._open_stt_segment()
            if self.seg_queue is not None:
                for buffered in self.seg_frames:
                    await self.seg_queue.put(buffered)
                self.seg_frames = []
                await self.seg_queue.put(pcm)
            else:
                self.seg_frames.append(pcm)
            if self.seg_speech >= STT_MAX_SPEECH_FRAMES:
                await self._finish_segment()
            return

        if not self.seg_active:
            return
        self.seg_silence += 1
        if self.seg_queue is not None:
            await self.seg_queue.put(pcm)
        else:
            self.seg_frames.append(pcm)
        if self.seg_silence >= STT_HANGOVER_FRAMES:
            await self._finish_segment()

    async def _open_stt_segment(self) -> None:
        self.seg_queue = asyncio.Queue()
        utterance = self.active_utterance

        async def on_partial(text: str) -> None:
            if utterance < self.active_utterance or text == self.seg_last_partial:
                return
            self.seg_last_partial = text
            self.seg_partial = text
            await self.publish_event(
                {"type": "CUSTOM", "name": "transcript_partial", "value": {"text": text}}
            )

        async def run_stt() -> str:
            assert self.seg_queue is not None
            return await wyoming_transcribe_stream(
                self.config.stt_uri, self.config.stt_language, self.seg_queue, on_partial
            )

        self.seg_task = asyncio.create_task(run_stt(), name=f"stt-{utterance}")

    async def _finish_segment(self) -> None:
        queue = self.seg_queue
        task = self.seg_task
        partial = self.seg_partial
        utterance = self.active_utterance
        self.seg_active = False
        self.seg_speech = 0
        self.seg_silence = 0
        self.seg_frames = []
        self.seg_queue = None
        self.seg_task = None
        self.seg_partial = ""
        self.seg_last_partial = ""
        if queue is None or task is None:
            return
        await queue.put(None)
        asyncio.create_task(
            self._finish_utterance(task, utterance, partial),
            name=f"stt-final-{utterance}",
        )

    async def _finish_utterance(
        self, stt_task: asyncio.Task[str], utterance: int, partial: str
    ) -> None:
        try:
            final = await stt_task
        except asyncio.CancelledError:
            return
        except Exception as exc:
            logger.warning("stt utterance failed: %s", exc)
            if utterance == self.active_utterance or not self.seg_active:
                await self.publish_error("stt_failed")
            return
        text = (final or partial).strip()
        if not text:
            return
        # A newer utterance already qualified: the old final is stale.
        if utterance < self.active_utterance:
            return
        logger.info("voice utterance recognized chars=%d", len(text))
        await self.publish_event(
            {"type": "CUSTOM", "name": "transcript_final", "value": {"text": text}}
        )
        await self.start_turn(text)

    # ── dialog turn over the internal backend HTTP API ────────────────────

    async def _internal_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.dialog_token}"}

    async def start_turn(self, text: str) -> None:
        text = text.strip()
        if not text:
            return
        async with self.state_lock:
            previous = await self._barge_in_locked(notify=True)
            self.turn_seq += 1
            gen = self.turn_seq
            self.turn_active = True
            self.turn_task = asyncio.create_task(
                self._run_turn(text, gen, previous), name=f"dialog-turn-{gen}"
            )

    async def _run_turn(
        self, text: str, gen: int, previous: asyncio.Task[None] | None = None
    ) -> None:
        url = f"{self.config.backend_url}/internal/food/voice/turn"
        message_texts: dict[str, str] = {}
        completed_texts: list[str] = []
        terminal = False
        try:
            if previous is not None and not previous.done():
                # Let the canceled HTTP turn release the backend voice lock
                # before the next request grabs it.
                await asyncio.gather(previous, return_exceptions=True)
            if gen != self.turn_seq:
                return
            assert self.http is not None
            async with self.http.post(
                url,
                json={"text": text},
                headers=await self._internal_headers(),
            ) as response:
                if response.status != 200:
                    raw = await response.text()
                    code = "agent_failed"
                    message = "Ассистент недоступен. Попробуйте позже."
                    try:
                        body = json.loads(raw)
                        if isinstance(body, dict):
                            code = str(body.get("code") or code)
                            message = str(body.get("message") or message)
                    except Exception:
                        pass
                    if gen == self.turn_seq:
                        await self.publish_error(code, message)
                    return
                async for raw_line in response.content:
                    if gen != self.turn_seq:
                        return
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        event = json.loads(line.decode("utf-8"))
                    except Exception:
                        continue
                    if not isinstance(event, dict):
                        continue
                    await self.publish_event(event)
                    etype = event.get("type")
                    if etype == "TEXT_MESSAGE_START":
                        mid = str(event.get("messageId") or "")
                        message_texts[mid] = ""
                    elif etype == "TEXT_MESSAGE_CONTENT":
                        mid = str(event.get("messageId") or "")
                        delta = str(event.get("delta") or "")
                        message_texts[mid] = message_texts.get(mid, "") + delta
                    elif etype == "TEXT_MESSAGE_END":
                        mid = str(event.get("messageId") or "")
                        text_value = message_texts.get(mid, "").strip()
                        if text_value:
                            completed_texts.append(text_value)
                    elif etype == "RUN_FINISHED":
                        terminal = True
                        speak_text = (
                            completed_texts[-1]
                            if completed_texts
                            else (
                                next(
                                    (
                                        message_texts[m].strip()
                                        for m in reversed(list(message_texts))
                                        if message_texts[m].strip()
                                    ),
                                    "",
                                )
                            )
                        )
                        if gen == self.turn_seq and speak_text:
                            await self.start_speaking(speak_text)
                    elif etype == "RUN_ERROR":
                        terminal = True
            if not terminal and gen == self.turn_seq:
                await self.publish_error("agent_failed")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("dialog turn failed: %s", exc)
            if gen == self.turn_seq:
                await self.publish_error("agent_failed")
        finally:
            async with self.state_lock:
                if gen == self.turn_seq:
                    self.turn_active = False
                    self.turn_task = None

    async def _handle_client_message(self, payload: dict[str, Any]) -> None:
        kind = payload.get("type")
        if kind == "text":
            text = str(payload.get("text") or "").strip()
            if text:
                await self.start_turn(text)
            return
        if kind == "cancel":
            async with self.state_lock:
                await self._barge_in_locked(notify=True)
            return
        if kind in ("accept", "reject"):
            proposal_id = str(payload.get("proposal_id") or "").strip()
            if not proposal_id:
                return
            await self._resolve_proposal(payload, proposal_id, kind)
            return

    async def _resolve_proposal(
        self, payload: dict[str, Any], proposal_id: str, kind: str
    ) -> None:
        body: dict[str, Any] = {
            "proposal_id": proposal_id,
            "action": "reject" if kind == "reject" else "accept",
        }
        if kind != "reject":
            if "ops" in payload:
                body["ops"] = payload.get("ops")
            if "memories" in payload:
                body["memories"] = payload.get("memories")
        url = f"{self.config.backend_url}/internal/food/voice/resolve"
        try:
            assert self.http is not None
            async with self.http.post(
                url, json=body, headers=await self._internal_headers()
            ) as response:
                raw = await response.text()
                if response.status != 200:
                    code = "invalid"
                    message = "Не удалось обработать предложение."
                    try:
                        err = json.loads(raw)
                        if isinstance(err, dict):
                            code = str(err.get("code") or code)
                            message = str(err.get("message") or message)
                    except Exception:
                        pass
                    await self.publish_event(
                        {
                            "type": "CUSTOM",
                            "name": "proposal_error",
                            "value": {
                                "proposal_id": proposal_id,
                                "code": code,
                                "message": message,
                            },
                        }
                    )
                    return
                result = json.loads(raw) if raw else {}
                await self.publish_event(
                    {
                        "type": "CUSTOM",
                        "name": "proposal_resolved",
                        "value": {
                            "proposal_id": proposal_id,
                            "status": str(result.get("status") or "applied"),
                        },
                    }
                )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("proposal resolve failed: %s", exc)
            await self.publish_event(
                {
                    "type": "CUSTOM",
                    "name": "proposal_error",
                    "value": {
                        "proposal_id": proposal_id,
                        "code": "internal",
                        "message": "Не удалось обработать предложение.",
                    },
                }
            )

    # ── TTS playback ──────────────────────────────────────────────────────

    async def start_speaking(self, text: str) -> None:
        if not text.strip() or self.audio_source is None:
            return
        async with self.state_lock:
            self._stop_tts_locked()
            self.tts_gen += 1
            gen = self.tts_gen
            self.tts_active = True
            self.echo_gate_until = 0.0
            self._discard_capture()
            self.tts_task = asyncio.create_task(
                self._speak_task(text, gen), name=f"tts-{gen}"
            )

    async def _speak_task(self, text: str, gen: int) -> None:
        source = self.audio_source
        if source is None:
            return
        try:
            completed = await wyoming_synthesize_stream(
                self.config.tts_uri,
                text,
                self.config.tts_voice,
                source,
                self.config.tts_sample_rate,
                gen,
                lambda g: g == self.tts_gen and not self.stop_event.is_set(),
            )
            if completed:
                try:
                    await asyncio.wait_for(
                        source.wait_for_playout(), timeout=TTS_PLAYOUT_TIMEOUT
                    )
                except asyncio.TimeoutError:
                    pass
            logger.info("tts finished chars=%d", len(text))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("tts failed: %s", exc)
        finally:
            async with self.state_lock:
                if gen == self.tts_gen and self.tts_active:
                    self.tts_active = False
                    self.echo_gate_until = max(
                        self.echo_gate_until, time.monotonic() + TTS_ECHO_TAIL_SECONDS
                    )

    def _stop_tts_locked(self) -> None:
        was_speaking = self.tts_active
        self.tts_active = False
        if was_speaking:
            self.echo_gate_until = max(
                self.echo_gate_until, time.monotonic() + TTS_CANCEL_TAIL_SECONDS
            )
        self.tts_gen += 1
        task = self.tts_task
        self.tts_task = None
        if task is not None and not task.done():
            task.cancel()
        if self.audio_source is not None:
            try:
                self.audio_source.clear_queue()
            except Exception:
                pass

    async def _barge_in_locked(self, notify: bool) -> asyncio.Task[None] | None:
        self._stop_tts_locked()
        task = self.turn_task
        was_active = self.turn_active and task is not None and not task.done()
        self.turn_seq += 1
        self.turn_active = False
        self.turn_task = None
        if task is not None and not task.done():
            task.cancel()
        if notify and was_active:
            await self.publish_event(
                {"type": "RUN_ERROR", "code": "canceled", "message": "Отменено."}
            )
        return task

    async def barge_in(self) -> None:
        async with self.state_lock:
            await self._barge_in_locked(notify=True)

    # ── shutdown ──────────────────────────────────────────────────────────

    async def close(self) -> None:
        async with self.state_lock:
            await self._barge_in_locked(notify=False)
            for task in list(self.participant_tasks.values()):
                task.cancel()
            self.participant_tasks.clear()
            for task in list(self.http_tasks):
                task.cancel()
            self.http_tasks.clear()
            if self.audio_source is not None:
                try:
                    self.audio_source.clear_queue()
                except Exception:
                    pass
        try:
            if self.dialog_token and self.http is not None:
                await asyncio.wait_for(
                    self.http.post(
                        f"{self.config.backend_url}/internal/food/voice/close",
                        headers=await self._internal_headers(),
                    ),
                    timeout=3.0,
                )
        except Exception:
            pass
        if self.http is not None:
            await self.http.close()
            self.http = None
        logger.info("voice room session closed")


server = AgentServer()


@server.rtc_session(agent_name=os.environ.get("LIVEKIT_AGENT_NAME", "voice"))
async def voice_session(ctx: Any) -> None:
    try:
        metadata = json.loads(ctx.job.metadata or "{}")
    except Exception:
        metadata = {}
    if not isinstance(metadata, dict) or not metadata.get("dialog_token"):
        logger.error("voice session started without dialog_token in dispatch metadata")
        ctx.shutdown("missing dialog metadata")
        return
    config = load_voice_config()
    session = VoiceRoomSession(ctx, config, metadata)
    session.register_events()
    await ctx.connect()
    await session.start()
    try:
        await session.stop_event.wait()
    finally:
        await session.close()
        try:
            await ctx.room.disconnect()
        except Exception:
            pass
        try:
            ctx.shutdown("voice session ended")
        except Exception:
            pass


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    cli.run_app(server)
