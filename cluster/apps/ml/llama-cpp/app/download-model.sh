#!/bin/sh
set -eu

BONSAI_MODEL="/models/Ternary-Bonsai-1.7B-Q2_0_g64.gguf"
EMBEDDING_MODEL="/models/Qwen3-Embedding-0.6B-Q8_0.gguf"

download_if_missing() {
  path="$1"
  url="$2"

  if [ -s "$path" ]; then
    echo "File already exists: $path"
    return
  fi

  wget -O "$path.tmp" "$url"
  mv "$path.tmp" "$path"
}

if [ ! -s "$BONSAI_MODEL" ]; then
  echo "Downloading Ternary Bonsai 1.7B"
  wget -O "$BONSAI_MODEL.tmp" \
    "https://huggingface.co/prism-ml/Ternary-Bonsai-1.7B-gguf/resolve/main/Ternary-Bonsai-1.7B-Q2_0_g64.gguf"

  echo "6d0ecb3d9055969b5cde332b6fdb60e67ed3599e9f73e56b977731e1467e5c91  $BONSAI_MODEL.tmp" | sha256sum -c -

  mv "$BONSAI_MODEL.tmp" "$BONSAI_MODEL"
fi

download_if_missing "$EMBEDDING_MODEL" \
  "https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/main/Qwen3-Embedding-0.6B-Q8_0.gguf"

# HOME of the server container
mkdir -p /models/home
