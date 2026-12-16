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

The image is also the home for the LiveKit worker process; it will use the
same loaded models locally instead of adding another model container.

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

The GigaAM ASR cache is expected on the `/models` volume (the existing
`faster-whisper` PVC can be kept). The Silero model is baked into the image at
build time.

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
