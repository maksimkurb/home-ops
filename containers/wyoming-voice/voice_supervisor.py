#!/usr/bin/env python3
"""Supervisor for the unified voice container.

Starts the GigaAM STT and Silero TTS Wyoming servers in one container, and the
optional LiveKit Agents worker when LIVEKIT_URL is set. Keeping the model
servers as child processes preserves GPU/CPU isolation while sharing one
image, pod, GPU allocation, and persistent model cache. If a child dies, the
others are stopped and the container exits non-zero so Kubernetes restarts it.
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


def spawn(argv: list[str], env: dict[str, str] | None = None) -> subprocess.Popen:
    return subprocess.Popen(argv, env=env, start_new_session=True)


def terminate(procs: list[tuple[str, subprocess.Popen]]) -> None:
    for _, proc in procs:
        if proc.poll() is not None:
            continue
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + 10.0
    for _, proc in procs:
        while proc.poll() is None and time.monotonic() < deadline:
            time.sleep(0.1)
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    for _, proc in procs:
        try:
            proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            pass


def main() -> int:
    prepared = subprocess.run([sys.executable, "/app/ensure_models.py"], check=False)
    if prepared.returncode != 0:
        print(
            f"voice_supervisor: model preparation failed with code {prepared.returncode}",
            flush=True,
        )
        return prepared.returncode or 1

    procs = [
        (
            "gigaam",
            spawn(
                [sys.executable, "/app/gigaam/wyoming_server.py"],
                child_env("STT_URI", "tcp://0.0.0.0:10300"),
            ),
        ),
        (
            "silero",
            spawn(
                [sys.executable, "/app/silero/wyoming_server.py"],
                child_env("TTS_URI", "tcp://0.0.0.0:10200"),
            ),
        ),
    ]
    if os.environ.get("LIVEKIT_URL", "").strip():
        mode = os.environ.get("LIVEKIT_WORKER_MODE", "start")
        procs.append(
            (
                "livekit",
                spawn([sys.executable, "/app/livekit_worker.py", mode]),
            )
        )
        print(f"voice_supervisor: livekit worker enabled ({mode})", flush=True)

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
                print(
                    f"voice_supervisor: {name} exited with code {code}; stopping the container",
                    flush=True,
                )
                terminate(procs)
            elif code != 0 and not requested_shutdown:
                exit_code = code
        if all(proc.poll() is not None for _, proc in procs):
            return 0 if requested_shutdown else exit_code
        time.sleep(0.2)


if __name__ == "__main__":
    sys.exit(main())
