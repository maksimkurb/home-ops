#!/usr/bin/env python3
"""Supervisor for the unified voice container.

Runs the existing GigaAM STT and Silero TTS Wyoming servers as two child
processes in one container. Keeping them as separate processes preserves the
independence of the GPU ASR and CPU TTS workers while sharing the image, pod,
GPU allocation, and persistent model cache. If either child dies, the other is
stopped and the container exits non-zero so Kubernetes restarts the pod.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time


def child_env(uri_env: str, default_uri: str) -> dict[str, str]:
    env = os.environ.copy()
    # Both upstream servers read URI; give each child its own socket.
    env["URI"] = os.environ.get(uri_env, default_uri)
    return env


def terminate(procs: list[tuple[str, subprocess.Popen]]) -> None:
    for _, proc in procs:
        if proc.poll() is None:
            proc.terminate()
    deadline = time.monotonic() + 10.0
    for _, proc in procs:
        while proc.poll() is None and time.monotonic() < deadline:
            time.sleep(0.1)
        if proc.poll() is None:
            proc.kill()
    for _, proc in procs:
        try:
            proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            pass


def main() -> int:
    procs = [
        (
            "gigaam",
            subprocess.Popen(
                [sys.executable, "/app/gigaam/wyoming_server.py"],
                env=child_env("STT_URI", "tcp://0.0.0.0:10300"),
            ),
        ),
        (
            "silero",
            subprocess.Popen(
                [sys.executable, "/app/silero/wyoming_server.py"],
                env=child_env("TTS_URI", "tcp://0.0.0.0:10200"),
            ),
        ),
    ]

    requested_shutdown = False

    def handle_signal(signum: int, _frame: object) -> None:
        nonlocal requested_shutdown
        requested_shutdown = True
        print(f"voice_supervisor: received signal {signum}, stopping children", flush=True)

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    stopping = False
    exit_code = 0
    while True:
        if requested_shutdown and not stopping:
            stopping = True
            terminate(procs)
        for name, proc in procs:
            code = proc.poll()
            if code is None:
                continue
            if not stopping:
                stopping = True
                exit_code = code if code != 0 else 1
                print(f"voice_supervisor: {name} exited with code {code}; stopping the container", flush=True)
                terminate(procs)
            elif code != 0 and not requested_shutdown:
                exit_code = code
        if all(proc.poll() is not None for _, proc in procs):
            return 0 if requested_shutdown else exit_code
        time.sleep(0.2)


if __name__ == "__main__":
    sys.exit(main())
