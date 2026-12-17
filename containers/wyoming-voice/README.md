# Wyoming Voice (unified)

One container image with the existing GigaAM speech-to-text and Silero
text-to-speech servers. Both are still exposed with the old Wyoming protocol
so Home Assistant, Hermes, and other existing clients keep working without
configuration changes:

- `10300/tcp` — GigaAM ASR (Wyoming, Russian + English reroute, streaming
  partials, longform support, persistent cache in `/models`)
- `10200/tcp` — Silero TTS (Wyoming, streaming synthesis, Russian text prep)

The two servers remain separate child processes (GPU ASR and CPU TTS), but
share one image, one pod, one GPU request, and one persistent model volume.
They are supervised by `voice_supervisor.py`: if either process exits, the
other is stopped and Kubernetes restarts the pod.

The image also contains the optional LiveKit Agents worker
(`livekit_worker.py`). It uses the local Wyoming servers over localhost as its
STT/TTS, so no model is loaded twice and no extra model container is needed.
It is enabled only when `LIVEKIT_URL` is set and joins rooms using the standard
LiveKit WebRTC/data protocol through the official LiveKit servers/clients.

## Runtime environment

- `STT_URI` (default `tcp://0.0.0.0:10300`) — GigaAM listen address
- `TTS_URI` (default `tcp://0.0.0.0:10200`) — Silero listen address
- all existing GigaAM variables (`MODEL`, `MODEL_EN`, `DEVICE`,
  `MODEL_DIR`, `MODEL_CACHE_DIR`, `MODEL_CACHE_KEY`, `MODEL_REVISION`,
  `VAD_DIR`, `FR_BATCH_SIZE`, `FR_NUM_WORKERS`,
  `LONGFORM_THRESHOLD_SECONDS`, `PARTIAL_MIN_SECONDS`,
  `PARTIAL_INTERVAL_SECONDS`, `OMP_NUM_THREADS`)
- all existing Silero variables (`SILERO_MODEL`, `MODEL_PATH`,
  `SAMPLE_RATE`, `DEFAULT_SPEAKER`, `NUM_THREADS`)

Model weights are not baked into the image. `ensure_models.py` runs at
container start and downloads missing files atomically into the persistent
`/models` volume (the existing `faster-whisper` PVC can be kept):
GigaAM ONNX models and PyAnnote VAD (`VAD_DIR=/models/vad`) plus the Silero
model (`MODEL_PATH=/models/silero.pt`). Subsequent restarts and image updates
reuse those files from disk.

LiveKit worker environment (optional):

- `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` — LiveKit server
  connection; when `LIVEKIT_URL` is empty the worker is not started.
- `LIVEKIT_AGENT_NAME` (default `voice`), `LIVEKIT_WORKER_MODE` (default
  `start`), `LIVEKIT_AGENT_INSTRUCTIONS` — optional worker settings.
- `LIVEKIT_LLM_BASE_URL`, `LIVEKIT_LLM_API_KEY`, `LIVEKIT_LLM_MODEL` (default
  `hermes-agent`) — OpenAI-compatible API base URL including `/v1` (for the
  Hermes food profile: `http://hermes.ml.svc.cluster.local:8080/p/food/v1`).
- `LIVEKIT_STT_URI` / `LIVEKIT_TTS_URI` default to
  `tcp://127.0.0.1:10300` / `tcp://127.0.0.1:10200`; `LIVEKIT_STT_LANGUAGE`
  (default `ru`), `LIVEKIT_TTS_VOICE` (default `aidar`).

## Build

The workflow `.github/workflows/build-wyoming-voice.yaml` builds
`ghcr.io/maksimkurb/wyoming-voice` from the repository `containers/` build
context:

```sh
docker build -f containers/wyoming-voice/Containerfile \
  -t wyoming-voice containers
```

## Licence notes

GigaAM/onnx-asr and Silero third-party notices are copied into
`/usr/share/doc/wyoming-voice/`; the Silero model is CC BY-NC-SA 4.0
(non-commercial use only), same as the existing `wyoming-silero` image.
