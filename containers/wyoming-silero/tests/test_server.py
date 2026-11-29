"""End-to-end tests of the Wyoming server over a real TCP socket.

The client mimics homeassistant/components/wyoming/tts.py: streaming requests
send ``synthesize-start`` -> ``synthesize-chunk``* -> ``synthesize`` (full text,
for old servers) -> ``synthesize-stop``, and read audio until ``synthesize-stopped``.
Legacy requests send a single ``synthesize`` and read until ``audio-stop``.
"""
import argparse
import asyncio
import logging
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from unittest import mock

from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.error import Error
from wyoming.info import Attribution, Describe, Info, TtsProgram, TtsVoice
from wyoming.server import AsyncServer
from wyoming.tts import (
    Synthesize,
    SynthesizeChunk,
    SynthesizeStart,
    SynthesizeStop,
    SynthesizeVoice,
)

from tests.fake_model import FakeModel
import wyoming_server
from wyoming_server import SileroEventHandler


def setUpModule() -> None:
    # The failed-sentence test logs a traceback on purpose; keep the output clean.
    logging.getLogger("wyoming_server").setLevel(logging.CRITICAL)


def normalize(text: str) -> str:
    return " ".join(text.split())


class ServerFixture:
    def __init__(self, model: FakeModel) -> None:
        self.model = model
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.lock = asyncio.Lock()
        self.server = AsyncServer.from_uri("tcp://127.0.0.1:0")

    async def start(self) -> None:
        attribution = Attribution(name="test", url="https://example.com")
        info = Info(
            tts=[
                TtsProgram(
                    name="Silero",
                    description="test",
                    attribution=attribution,
                    installed=True,
                    version="test",
                    supports_synthesize_streaming=True,
                    voices=[
                        TtsVoice(
                            name=speaker,
                            description=speaker,
                            attribution=attribution,
                            installed=True,
                            languages=["ru"],
                            version="test",
                        )
                        for speaker in self.model.speakers
                    ],
                )
            ]
        )
        args = argparse.Namespace(sample_rate=24000, default_speaker="aidar")
        await self.server.start(
            partial(SileroEventHandler, info, args, self.model, self.lock, self.executor)
        )
        self.port = self.server._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        await self.server.stop()
        # handler.stop() closes the sockets; cancel the read loops so the tasks
        # finish inside this event loop instead of being garbage collected later.
        tasks = list(self.server._handlers)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await asyncio.sleep(0)
        self.executor.shutdown(wait=False)

    def client(self) -> AsyncTcpClient:
        return AsyncTcpClient("127.0.0.1", self.port)


async def _read_events(client: AsyncTcpClient, stop_type: str, marks: dict) -> list:
    events = []
    while True:
        event = await client.read_event()
        if event is None:
            marks["connection_lost"] = True
            break
        now = time.monotonic()
        events.append(event)
        if AudioStart.is_type(event.type):
            marks.setdefault("audio_start", now)
        elif AudioChunk.is_type(event.type):
            marks.setdefault("first_audio", now)
            marks["audio_bytes"] = marks.get("audio_bytes", 0) + len(AudioChunk.from_event(event).audio)
        elif AudioStop.is_type(event.type):
            marks.setdefault("audio_stop", now)
        if event.type == stop_type:
            marks.setdefault("stop_event", now)
            break
    return events


async def stream_request(
    fixture: ServerFixture,
    chunks: list[str],
    chunk_delay: float = 0.0,
    read_until: str = "synthesize-stopped",
    full_text: str | None = None,
    voice: str | None = "aidar",
) -> tuple[list, dict]:
    """Run one streaming request like HA does and return events + timing marks."""
    client = fixture.client()
    await client.connect()
    events: list = []
    marks: dict = {}
    reader = asyncio.create_task(_read_events(client, read_until, marks))
    try:
        await client.write_event(
            SynthesizeStart(voice=SynthesizeVoice(name=voice) if voice else None).event()
        )
        for chunk in chunks:
            await client.write_event(SynthesizeChunk(text=chunk).event())
            if chunk_delay:
                await asyncio.sleep(chunk_delay)
        marks["last_chunk_sent"] = time.monotonic()
        text = "".join(chunks) if full_text is None else full_text
        await client.write_event(Synthesize(text=text).event())
        marks["synthesize_sent"] = time.monotonic()
        await client.write_event(SynthesizeStop().event())
        marks["stop_sent"] = time.monotonic()
        events = await asyncio.wait_for(reader, timeout=30)
    finally:
        await client.disconnect()
    return events, marks


async def legacy_request(fixture: ServerFixture, text: str) -> tuple[list, dict]:
    """Run one legacy (non-streaming) request like older HA does."""
    client = fixture.client()
    await client.connect()
    marks: dict = {}
    try:
        await client.write_event(Synthesize(text=text).event())
        events = await asyncio.wait_for(_read_events(client, "audio-stop", marks), timeout=30)
    finally:
        await client.disconnect()
    return events, marks


class StreamingServerTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.model = FakeModel(delay=0.05)
        self.fixture = ServerFixture(self.model)
        await self.fixture.start()

    async def asyncTearDown(self) -> None:
        await self.fixture.stop()

    async def test_info_advertises_streaming(self) -> None:
        client = self.fixture.client()
        await client.connect()
        try:
            await client.write_event(Describe().event())
            event = await asyncio.wait_for(client.read_event(), timeout=5)
        finally:
            await client.disconnect()
        self.assertIsNotNone(event)
        info = Info.from_event(event)
        self.assertTrue(info.tts[0].supports_synthesize_streaming)

    async def test_first_audio_arrives_before_synthesize_stop(self) -> None:
        chunks = ["Привет! ", "Это ", "второе предложение. ", "А это ", "третье."]
        events, marks = await stream_request(self.fixture, chunks, chunk_delay=0.15)

        self.assertIn("first_audio", marks)
        self.assertIn("stop_sent", marks)
        self.assertLess(marks["first_audio"], marks["stop_sent"])
        self.assertEqual(events[0].type, "audio-start")
        self.assertIn("audio-stop", [event.type for event in events])
        self.assertEqual(events[-1].type, "synthesize-stopped")
        self.assertFalse(any(Error.is_type(event.type) for event in events))

    async def test_full_text_is_not_spoken_twice(self) -> None:
        sentences = ["Первое предложение.", "Второе предложение.", "Третье предложение."]
        events, _ = await stream_request(
            self.fixture, [text + " " for text in sentences], full_text=" ".join(sentences)
        )

        spoken = normalize(" ".join(self.model.texts))
        self.assertEqual(spoken, normalize(" ".join(sentences)))
        for sentence in sentences:
            self.assertEqual(spoken.count(sentence), 1, sentence)
        # The compatibility `synthesize` event must not restart the audio.
        self.assertEqual([e.type for e in events].count("audio-start"), 1)

    async def test_short_sentences_may_be_grouped(self) -> None:
        # One-shot requests (announcements) arrive as a single chunk, so all
        # sentences are ready at once and short ones can be merged.
        await stream_request(self.fixture, ["Да. Нет. Может быть. Конечно."])
        spoken = normalize(" ".join(self.model.texts))
        self.assertEqual(spoken, "Да. Нет. Может быть. Конечно.")
        self.assertLess(len(self.model.texts), 4)

    async def test_code_fence_split_across_chunks_is_silent(self) -> None:
        chunks = ["Вот код:\n``", "`python\nprint('boom')\n``", "`\nГотово."]
        await stream_request(self.fixture, chunks)
        spoken = " ".join(self.model.texts)
        self.assertNotIn("print", spoken)
        self.assertNotIn("boom", spoken)
        self.assertIn("Готово", spoken)

    async def test_empty_and_emoji_only_stream(self) -> None:
        events, _ = await stream_request(self.fixture, ["", "😊🙂", ""])
        self.assertEqual(
            [event.type for event in events],
            ["audio-start", "audio-stop", "synthesize-stopped"],
        )
        self.assertEqual(self.model.texts, [])

    async def test_reader_is_not_blocked_by_synthesis(self) -> None:
        # Eight sentences at 0.15 s per synthesis: 1.2 s of model work.
        self.model.delay = 0.15
        sentences = [
            "Первое предложение.",
            "Второе предложение.",
            "Третье предложение.",
            "Четвёртое предложение.",
            "Пятое предложение.",
            "Шестое предложение.",
            "Седьмое предложение.",
            "Восьмое предложение.",
        ]
        started = time.monotonic()
        events, marks = await stream_request(self.fixture, [text + " " for text in sentences])
        write_time = marks["stop_sent"] - started
        self.assertLess(write_time, 0.8, f"writing waited for synthesis ({write_time:.2f} s)")
        self.assertEqual(events[-1].type, "synthesize-stopped")
        self.assertEqual(normalize(" ".join(self.model.texts)), normalize(" ".join(sentences)))

    async def test_abrupt_disconnect_does_not_break_the_server(self) -> None:
        self.model.delay = 0.2
        client = self.fixture.client()
        await client.connect()
        await client.write_event(SynthesizeStart().event())
        await client.write_event(
            SynthesizeChunk(text="Первое. Второе. Третье. Четвёртое. Пятое.").event()
        )
        await asyncio.sleep(0.05)  # let the worker grab the model
        await client.disconnect()

        await asyncio.sleep(0.3)
        self.model.delay = 0.0
        events, marks = await asyncio.wait_for(
            legacy_request(self.fixture, "Проверка после обрыва."), timeout=10
        )
        self.assertIn("audio_stop", marks)
        self.assertFalse(any(Error.is_type(event.type) for event in events))
        self.assertGreater(marks.get("audio_bytes", 0), 0)

    async def test_two_concurrent_clients(self) -> None:
        first = ["Клиент один говорит. ", "Второе предложение."]
        second = ["Клиент два отвечает. ", "Четвёртое предложение."]
        results = await asyncio.gather(
            stream_request(self.fixture, first),
            stream_request(self.fixture, second),
        )
        for events, marks in results:
            self.assertEqual(events[0].type, "audio-start")
            self.assertEqual(events[-1].type, "synthesize-stopped")
            self.assertGreater(marks.get("audio_bytes", 0), 0)
            self.assertFalse(any(Error.is_type(event.type) for event in events))

        spoken = normalize(" ".join(self.model.texts))
        for sentence in ("Клиент один говорит.", "Клиент два отвечает."):
            self.assertEqual(spoken.count(sentence), 1)
        # The single worker thread serializes model access.
        self.assertEqual(self.model.max_active, 1)

    async def test_stream_text_is_capped(self) -> None:
        with mock.patch.object(wyoming_server, "_MAX_STREAM_CHARS", 20):
            events, _ = await stream_request(self.fixture, ["слово " * 10])
        self.assertLessEqual(len("".join(self.model.texts)), 20)
        self.assertEqual(events[-1].type, "synthesize-stopped")

    async def test_failed_sentence_is_skipped(self) -> None:
        self.model.fail_texts.add("Плохое предложение.")
        events, _ = await stream_request(
            self.fixture, ["Хорошее предложение. ", "Плохое предложение. ", "Ещё хорошее."]
        )
        spoken = normalize(" ".join(self.model.texts))
        self.assertIn("Хорошее предложение.", spoken)
        self.assertIn("Ещё хорошее.", spoken)
        self.assertEqual(events[-1].type, "synthesize-stopped")


class LegacyServerTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.model = FakeModel()
        self.fixture = ServerFixture(self.model)
        await self.fixture.start()

    async def asyncTearDown(self) -> None:
        await self.fixture.stop()

    async def test_legacy_request_is_unchanged(self) -> None:
        events, marks = await legacy_request(self.fixture, "Раз. Два. Три.")
        types = [event.type for event in events]
        self.assertEqual(types[0], "audio-start")
        self.assertEqual(types[-1], "audio-stop")
        self.assertNotIn("synthesize-stopped", types)
        self.assertFalse(any(Error.is_type(event.type) for event in events))
        self.assertEqual(self.model.texts, ["Раз.", "Два.", "Три."])
        self.assertGreater(marks.get("audio_bytes", 0), 0)

    async def test_legacy_unknown_voice_falls_back(self) -> None:
        client = self.fixture.client()
        await client.connect()
        try:
            await client.write_event(
                Synthesize(text="Проверка.", voice=SynthesizeVoice(name="nobody")).event()
            )
            await asyncio.wait_for(_read_events(client, "audio-stop", {}), timeout=10)
        finally:
            await client.disconnect()
        self.assertEqual(self.model.texts, ["Проверка."])
        self.assertEqual(self.model.calls[0][1], "aidar")


if __name__ == "__main__":
    unittest.main()
