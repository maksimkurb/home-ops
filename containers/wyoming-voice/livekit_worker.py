#!/usr/bin/env python3
"""LiveKit Agents worker for the unified voice container.

This process is started by voice_supervisor.py only when LIVEKIT_URL is set.
It joins LiveKit rooms and runs the standard LiveKit Agents pipeline:

    user audio -> Silero VAD -> StreamAdapter -> local GigaAM Wyoming STT
               -> OpenAI-compatible LLM (Hermes by default via env)
               -> local Silero Wyoming TTS -> room audio

The model servers run locally in the same pod (ports 10300/10200), so no extra
model container or network hop is needed. The worker speaks the standard
LiveKit WebRTC/data protocol and can be used by the official LiveKit clients.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import time
from typing import Any

from livekit import rtc
from livekit.agents import (
    NOT_GIVEN,
    Agent,
    AgentServer,
    AgentSession,
    cli,
    room_io,
    stt,
    tts,
    utils,
)
from livekit.agents.types import DEFAULT_API_CONNECT_OPTIONS
from livekit.plugins import openai, silero

DEFAULT_STT_URI = "tcp://127.0.0.1:10300"
DEFAULT_TTS_URI = "tcp://127.0.0.1:10200"
DEFAULT_LLM_MODEL = "hermes-agent"
SILERO_SAMPLE_RATE = 24000


# ── minimal blocking Wyoming client (local TCP only) ───────────────────────


class _Wyoming:
    def __init__(self, uri: str, timeout: float = 120.0) -> None:
        if uri.startswith("tcp://"):
            uri = uri[6:]
        host, _, port = uri.rpartition(":")
        self.sock = socket.create_connection((host, int(port)), timeout=10.0)
        self.sock.settimeout(timeout)
        self.buf = b""

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass

    def _read_exact(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("wyoming connection closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def read_event(self) -> dict[str, Any]:
        while b"\n" not in self.buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("wyoming connection closed")
            self.buf += chunk
        line, _, self.buf = self.buf.partition(b"\n")
        event = json.loads(line.decode())
        if event.get("data_length"):
            raw = self._read_exact(int(event["data_length"]))
            event["data"] = json.loads(raw.decode()) if raw else None
        if event.get("payload_length"):
            event["payload"] = self._read_exact(int(event["payload_length"]))
        return event

    def send_event(self, event: dict[str, Any], payload: bytes | None = None) -> None:
        data = None
        if event.get("data") is not None:
            data = json.dumps(event["data"]).encode()
            event["data_length"] = len(data)
        if payload:
            event["payload_length"] = len(payload)
        self.sock.sendall(json.dumps(event).encode() + b"\n")
        if data:
            self.sock.sendall(data)
        if payload:
            self.sock.sendall(payload)

    def synthesize(self, text: str, voice: str | None) -> tuple[bytes, int]:
        data: dict[str, Any] = {"text": text}
        if voice:
            data["voice"] = {"name": voice}
        self.send_event({"type": "synthesize", "data": data})
        pcms: list[bytes] = []
        rate = SILERO_SAMPLE_RATE
        while True:
            event = self.read_event()
            kind = event.get("type")
            if kind == "audio-start":
                rate = int((event.get("data") or {}).get("rate") or rate)
            elif kind == "audio-chunk":
                chunk = event.get("payload") or b""
                if chunk:
                    pcms.append(chunk)
            elif kind in ("audio-stop", "synthesis-stopped"):
                break
            elif kind == "error":
                raise RuntimeError(f"silero tts error: {event.get('data')}")
        pcm = b"".join(pcms)
        if not pcm:
            raise RuntimeError("silero tts returned no audio")
        return pcm, rate

    def transcribe(
        self, pcm: bytes, rate: int, width: int, channels: int, language: str | None
    ) -> str:
        request: dict[str, Any] = {"type": "transcribe"}
        if language:
            request["data"] = {"language": language}
        self.send_event(request)
        self.send_event(
            {
                "type": "audio-start",
                "data": {"rate": rate, "width": width, "channels": channels},
            }
        )
        step = max(1, rate * width * channels)
        for start in range(0, len(pcm), step):
            self.send_event(
                {
                    "type": "audio-chunk",
                    "data": {"rate": rate, "width": width, "channels": channels},
                },
                payload=pcm[start : start + step],
            )
        self.send_event(
            {
                "type": "audio-stop",
                "data": {"rate": rate, "width": width, "channels": channels},
            }
        )
        final = ""
        latest = ""
        while True:
            event = self.read_event()
            kind = event.get("type")
            if kind == "transcript-chunk":
                latest = str((event.get("data") or {}).get("text", "")).strip()
            elif kind == "transcript":
                text = str((event.get("data") or {}).get("text", "")).strip()
                if event.get("data", {}).get("partial"):
                    latest = text
                else:
                    final = text
                    break
            elif kind in ("transcript-stop", "transcription-stopped"):
                break
            elif kind == "error":
                raise RuntimeError(f"gigaam error: {event.get('data')}")
        return final or latest


def _synth(uri: str, text: str, voice: str | None) -> tuple[bytes, int]:
    client = _Wyoming(uri)
    try:
        return client.synthesize(text, voice)
    finally:
        client.close()


def _transcribe(uri: str, pcm: bytes, rate: int, channels: int, language: str | None) -> str:
    client = _Wyoming(uri)
    try:
        return client.transcribe(pcm, rate, 2, channels, language)
    finally:
        client.close()


# ── LiveKit STT / TTS adapters over local Wyoming servers ─────────────────


class WyomingSTT(stt.STT):
    def __init__(self, uri: str, language: str = "ru") -> None:
        super().__init__(
            capabilities=stt.STTCapabilities(
                streaming=False,
                interim_results=False,
                diarization=False,
            )
        )
        self._uri = uri
        self._language = language

    @property
    def model(self) -> str:
        return "gigaam"

    @property
    def provider(self) -> str:
        return "wyoming"

    async def _recognize_impl(
        self,
        buffer: stt.AudioBuffer,
        *,
        language: str | Any = NOT_GIVEN,
        conn_options: Any = DEFAULT_API_CONNECT_OPTIONS,
    ) -> stt.SpeechEvent:
        del conn_options
        frames = buffer if isinstance(buffer, list) else [buffer]
        if not frames:
            return self._event("")
        first = frames[0]
        pcm = b"".join(bytes(frame.data) for frame in frames)
        lang = language if isinstance(language, str) and language else self._language
        text = await asyncio.to_thread(
            _transcribe, self._uri, pcm, first.sample_rate, first.num_channels, lang
        )
        return self._event(text)

    def _event(self, text: str) -> stt.SpeechEvent:
        return stt.SpeechEvent(
            type=stt.SpeechEventType.FINAL_TRANSCRIPT,
            alternatives=[stt.SpeechData(language=self._language, text=text)],
        )


class _WyomingTTSStream(tts.ChunkedStream):
    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        pcm, rate = await asyncio.to_thread(
            _synth, self._tts._uri, self._input_text, self._tts._voice
        )
        output_emitter.initialize(
            request_id=utils.shortuuid(),
            sample_rate=rate,
            num_channels=1,
            mime_type="audio/pcm",
            frame_size_ms=200,
        )
        output_emitter.push(pcm)


class WyomingTTS(tts.TTS):
    def __init__(self, uri: str, voice: str | None = "aidar") -> None:
        super().__init__(
            capabilities=tts.TTSCapabilities(streaming=False),
            sample_rate=SILERO_SAMPLE_RATE,
            num_channels=1,
        )
        self._uri = uri
        self._voice = voice

    @property
    def model(self) -> str:
        return "silero"

    @property
    def provider(self) -> str:
        return "wyoming"

    def synthesize(
        self, text: str, *, conn_options: Any = DEFAULT_API_CONNECT_OPTIONS
    ) -> tts.ChunkedStream:
        return _WyomingTTSStream(
            tts=self, input_text=text, conn_options=conn_options
        )


# ── LiveKit agent ──────────────────────────────────────────────────────────

DEFAULT_INSTRUCTIONS = (
    "Ты — голосовой помощник семьи по еде «Покушать». Отвечай по-русски "
    "коротко и простым текстом, без списков, markdown и эмодзи."
)


class VoiceAssistant(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=os.environ.get("LIVEKIT_AGENT_INSTRUCTIONS", DEFAULT_INSTRUCTIONS)
        )


server = AgentServer()


@server.rtc_session(agent_name=os.environ.get("LIVEKIT_AGENT_NAME", "voice"))
async def voice_session(ctx: Any) -> None:
    stt_uri = os.environ.get("LIVEKIT_STT_URI", DEFAULT_STT_URI)
    tts_uri = os.environ.get("LIVEKIT_TTS_URI", DEFAULT_TTS_URI)
    vad = silero.VAD.load()
    session = AgentSession(
        stt=stt.StreamAdapter(
            stt=WyomingSTT(stt_uri, os.environ.get("LIVEKIT_STT_LANGUAGE", "ru")),
            vad=vad,
        ),
        vad=vad,
        llm=openai.LLM(
            model=os.environ.get("LIVEKIT_LLM_MODEL", DEFAULT_LLM_MODEL),
            api_key=os.environ.get("LIVEKIT_LLM_API_KEY", "not-configured"),
            base_url=os.environ.get("LIVEKIT_LLM_BASE_URL") or None,
        ),
        tts=WyomingTTS(tts_uri, os.environ.get("LIVEKIT_TTS_VOICE", "aidar")),
        turn_handling={"turn_detection": "vad"},
    )
    await session.start(
        room=ctx.room,
        agent=VoiceAssistant(),
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(sample_rate=16000, num_channels=1),
            audio_output=room_io.AudioOutputOptions(
                sample_rate=SILERO_SAMPLE_RATE, num_channels=1
            ),
        ),
    )
    # Pass an actual user turn: some OpenAI-compatible backends (Hermes food
    # profile) reject a request containing only system instructions.
    await session.generate_reply(
        user_input="Поприветствуй пользователя по-русски и коротко предложи помощь."
    )


if __name__ == "__main__":
    cli.run_app(server)
