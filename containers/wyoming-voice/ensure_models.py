#!/usr/bin/env python3
"""Prepare model files on the persistent cache volume at container start.

The image intentionally carries no model weights: the GigaAM ONNX models were
already downloaded on first use to /models; this script does the same for the
Silero TTS model and the PyAnnote VAD model. Files are reused on the next start
and downloaded atomically (temporary file/directory + rename) so an interrupted
download never leaves a corrupt model behind.
"""

from __future__ import annotations

import os
import shutil
import sys
import time
import urllib.request
from pathlib import Path

VAD_REPO = "onnx-community/pyannote-segmentation-3.0"
VAD_REVISION = "733a93b6473d019a773298e08cefa686894b1854"
VAD_FILES = ["README.md", "config.json", "onnx/model.onnx"]


def _download_file(url: str, dest: Path, attempts: int = 3) -> None:
    if dest.is_file() and dest.stat().st_size > 0:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f"{dest.name}.part-{os.getpid()}")
    for attempt in range(1, attempts + 1):
        try:
            print(f"ensure_models: downloading {url} -> {dest}", flush=True)
            with urllib.request.urlopen(url, timeout=120) as response, open(tmp, "wb") as out:
                shutil.copyfileobj(response, out, 1 << 20)
            if tmp.stat().st_size == 0:
                raise RuntimeError("downloaded file is empty")
            os.replace(tmp, dest)
            print(f"ensure_models: ready {dest} ({dest.stat().st_size} bytes)", flush=True)
            return
        except Exception as err:  # noqa: BLE001
            tmp.unlink(missing_ok=True)
            if attempt == attempts:
                raise
            print(f"ensure_models: attempt {attempt} failed: {err}; retrying", flush=True)
            time.sleep(2 * attempt)


def ensure_silero() -> None:
    model = os.environ.get("SILERO_MODEL", "v5_6_ru")
    dest = Path(os.environ.get("MODEL_PATH", "/opt/models/silero.pt"))
    _download_file(f"https://models.silero.ai/models/tts/ru/{model}.pt", dest)


def ensure_vad() -> None:
    vad_dir = Path(os.environ.get("VAD_DIR", "/opt/models/vad"))
    marker = vad_dir / "onnx" / "model.onnx"
    if marker.is_file() and marker.stat().st_size > 0:
        return
    from huggingface_hub import snapshot_download

    vad_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp = vad_dir.with_name(f"{vad_dir.name}.tmp-{os.getpid()}")
    for attempt in range(1, 4):
        try:
            print(f"ensure_models: downloading {VAD_REPO}@{VAD_REVISION} -> {vad_dir}", flush=True)
            shutil.rmtree(tmp, ignore_errors=True)
            snapshot_download(
                VAD_REPO,
                revision=VAD_REVISION,
                local_dir=str(tmp),
                allow_patterns=VAD_FILES,
            )
            if not (tmp / "onnx" / "model.onnx").is_file():
                raise RuntimeError("VAD model file is missing after download")
            if vad_dir.exists():
                shutil.rmtree(vad_dir)
            os.replace(tmp, vad_dir)
            print(f"ensure_models: ready {vad_dir}", flush=True)
            return
        except Exception as err:  # noqa: BLE001
            shutil.rmtree(tmp, ignore_errors=True)
            if attempt == 3:
                raise
            print(f"ensure_models: VAD attempt {attempt} failed: {err}; retrying", flush=True)
            time.sleep(2 * attempt)


def main() -> int:
    ensure_silero()
    ensure_vad()
    return 0


if __name__ == "__main__":
    sys.exit(main())
