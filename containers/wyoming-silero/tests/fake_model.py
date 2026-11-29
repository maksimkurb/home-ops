"""Duck-typed stand-in for the Silero model, so tests need no torch or model."""
import threading
import time

import numpy as np


class FakeAudio:
    """Minimal tensor stand-in: ``clamp`` + ``numpy``, like a torch tensor."""

    def __init__(self, data: np.ndarray) -> None:
        self._data = data

    def clamp(self, low: float, high: float) -> "FakeAudio":
        return FakeAudio(np.clip(self._data, low, high))

    def numpy(self) -> np.ndarray:
        return self._data


class FakeModel:
    """Records every ``apply_tts`` call and returns a short sine tone."""

    def __init__(self, speakers=("aidar", "baya"), delay: float = 0.0, sample_rate: int = 24000):
        self.speakers = list(speakers)
        self.delay = delay
        self.sample_rate = sample_rate
        self.calls: list[tuple[str, str]] = []
        self.fail_texts: set[str] = set()
        self._lock = threading.Lock()
        self._active = 0
        self.max_active = 0

    @property
    def texts(self) -> list[str]:
        with self._lock:
            return [text for text, _ in self.calls]

    def apply_tts(self, text: str, speaker: str, sample_rate: int) -> FakeAudio:
        with self._lock:
            self._active += 1
            self.max_active = max(self.max_active, self._active)
        try:
            if self.delay:
                time.sleep(self.delay)
            with self._lock:
                self.calls.append((text, speaker))
            if text in self.fail_texts:
                raise RuntimeError("fake model failure")

            # ~10 ms of tone per character, at least 20 ms.
            count = max(480, len(text) * sample_rate // 100)
            t = np.arange(count, dtype=np.float32) / sample_rate
            return FakeAudio((0.25 * np.sin(2 * np.pi * 440 * t)).astype(np.float32))
        finally:
            with self._lock:
                self._active -= 1
