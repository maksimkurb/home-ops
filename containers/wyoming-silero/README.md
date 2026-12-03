# Wyoming Silero

Wyoming text-to-speech server backed by Silero TTS (Russian, default `v5_6_ru`).
Runs on CPU. The model is baked into the image at build time.

Voices: `aidar`, `baya`, `kseniya`, `eugene`, `xenia`. Wyoming is exposed on TCP port `10200`.

## Runtime environment

- `SILERO_MODEL` (default: build arg `v5_6_ru`; used for display only)
- `MODEL_PATH` (default: `/opt/models/silero.pt`)
- `SAMPLE_RATE` (`8000`, `24000` or `48000`; default `24000`)
- `DEFAULT_SPEAKER` (default: `aidar`)
- `NUM_THREADS` (default: `4`)
- `URI` (default: `tcp://0.0.0.0:10200`)

## Build

```sh
docker build --build-arg SILERO_MODEL=v5_1_ru -t wyoming-silero containers/wyoming-silero
```

Available models are listed in `models.yml` of snakers4/silero-models.
Text is cleaned before synthesis, because Silero only understands Cyrillic and drops digits:

- markdown, links, code blocks, URLs and emoji are removed (`text_prep.py`);
- English words are transcribed to Cyrillic via the CMU dictionary;
- numbers are spelled out in Russian (`numbers_ru.py`): integers with gender and
  simple case agreement, decimals (`20.3` -> "двадцать целых три десятых"), times,
  dates, years, percents and degrees.

## Streaming synthesis

The server advertises `supports_synthesize_streaming`, which Home Assistant uses
for every request (`wyoming/tts.py` in HA 2026.11+), including one-shot messages
such as announcements and `/api/tts_get_url`: those arrive as a single
`synthesize-chunk` with the whole reply.

Protocol as sent by Home Assistant:

```text
synthesize-start(voice?) -> synthesize-chunk(text)*
  -> synthesize(full text) -> synthesize-stop
```

- `synthesize-chunk` carries arbitrary LLM token fragments and may split words,
  numbers (`32.0`), markdown links, URLs or fenced code blocks.
- `synthesize` is only sent for compatibility with old servers; while a stream is
  active it is **ignored**, so the reply is never spoken twice.
- The server answers with `audio-start`, `audio-chunk` events as soon as a
  sentence is ready (audio starts before `synthesize-stop` arrives), `audio-stop`
  and finally `synthesize-stopped` (required by HA's streaming reader).

Implementation notes:

- `stream_text.py` cuts the fragment stream into safe pieces: fenced code blocks
  (including a fence split across chunks or never closed) are dropped, markdown
  links are unwrapped and URLs dropped, and nothing is emitted until such a
  construct is complete. Sentences are cut at sentence punctuation or newlines,
  never inside decimals, list markers (`1.`), abbreviations (`т. е.`, `г.`,
  `стр.`), initials or numbers; a run without punctuation is force-flushed at a
  word boundary after 700 characters. `prepare_text` is then applied to each
  complete sentence, so the spoken text equals preparing the whole reply at once.
- Reading events is never blocked by synthesis: each connection has an ordered
  worker queue, so the socket is drained while the model works. Audio order is
  preserved; synthesis is serialized by one worker thread (a client's stream does
  not hold it between sentences). On disconnect the pending work is cancelled and
  the connection is closed.
- Limits: 1024 queued events per connection, 20000 characters of text per
  stream (further chunks are ignored, with a warning in the log).
- Logs at INFO contain only lengths and timings (chars, parts, time to first
  audio, total), never the reply text.
- A plain `synthesize` without `synthesize-start` behaves exactly as before.

The `wyoming==1.8.0` pin is kept: it already provides `SynthesizeStart/Chunk/
Stop/Stopped` and `TtsProgram.supports_synthesize_streaming`, and its wire format
is identical to `wyoming==1.10.2` (which Home Assistant pins); the 1.10.2 client
only adds an optional `text_format` field. Tested against a 1.10.2 client.

## Tests

The tests use a fake model (no torch, no model download) and drive a real
`AsyncServer` on localhost with the wyoming client, the same way Home Assistant
does. Run them from this directory:

```sh
python -m venv /tmp/wyoming-silero-test
/tmp/wyoming-silero-test/bin/pip install "wyoming==1.8.0" numpy cmudict \
  pymorphy3 pymorphy3-dicts-ru
/tmp/wyoming-silero-test/bin/python -m unittest discover -s tests -t .
```

`tests/test_stream_text.py` also checks, for a set of realistic Russian replies
and random chunk splits, that streaming preparation produces the same text as
preparing the whole reply once. `tests/` is not copied into the image.

## License

The bundled Silero model is CC BY-NC-SA 4.0: attribution required, **non-commercial use only**.
See `THIRD_PARTY_NOTICES.md` and `SILERO_LICENSE`.
