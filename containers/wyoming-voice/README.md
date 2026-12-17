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

The image also contains the LiveKit voice worker (`livekit_worker.py`). It is
the only voice transport of the Cublyverse WebApp: the browser joins a LiveKit
room, publishes its microphone and receives the agent audio; transcripts,
assistant text, reasoning, tool steps and proposal cards travel over LiveKit
data channels on the same room. The worker uses the local Wyoming servers over
localhost for streaming STT (with live partials) and TTS of the final answer
only (never chain-of-thought or proposal JSON). While TTS is synthesized and
played out (plus a one-second tail after `wait_for_playout`) the worker gates
the microphone/STT so room echo cannot turn the bot's own answer into a new
user turn; browser capture also requests echoCancellation/noiseSuppression/
autoGainControl. Dialog turns and proposal resolution go to the Cublyverse
backend internal bridge with the per-room dialog token from the LiveKit
dispatch metadata. It is enabled only when `LIVEKIT_URL` is set.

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
  `start`) — optional worker settings.
- `CUBLYVERSE_API_URL` (default
  `http://cublyverse.default.svc.cluster.local:8080`) — Cublyverse backend base
  URL for `/internal/food/voice/{turn,resolve,close}`; authenticated with the
  per-room `dialog_token` from the LiveKit dispatch metadata.
- `LIVEKIT_STT_URI` / `LIVEKIT_TTS_URI` default to
  `tcp://127.0.0.1:10300` / `tcp://127.0.0.1:10200`; `LIVEKIT_STT_LANGUAGE`
  (default `ru`), `LIVEKIT_TTS_VOICE` (default `aidar`),
  `LIVEKIT_TTS_SAMPLE_RATE` (default `24000`, must match Silero `SAMPLE_RATE`).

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
