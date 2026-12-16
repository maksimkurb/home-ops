#!/usr/bin/env python3
"""Check that both Wyoming servers of the unified voice container accept TCP."""

from __future__ import annotations

import os
import socket
import sys


def check(uri: str) -> bool:
    raw = uri.removeprefix("tcp://")
    host, _, port_raw = raw.rpartition(":")
    if not host or not port_raw.isdigit():
        return False
    if host in ("0.0.0.0", ""):
        host = "127.0.0.1"
    elif host in ("::", "[::]"):
        host = "::1"
    try:
        with socket.create_connection((host, int(port_raw)), timeout=1.0):
            return True
    except OSError:
        return False


def main() -> int:
    stt = os.environ.get("STT_URI", "tcp://127.0.0.1:10300")
    tts = os.environ.get("TTS_URI", "tcp://127.0.0.1:10200")
    return 0 if check(stt) and check(tts) else 1


if __name__ == "__main__":
    sys.exit(main())
