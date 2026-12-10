#!/usr/bin/env bash
# Build llama-server (CPU only) for the Rock 5B, the same way the published results were made.
# usage: rock5b/build_llamacpp.sh            (run from anywhere; builds into <repo>/llama.cpp)
# The results in results/ used llama.cpp commit ee46715 (build string "b1-ee46715" in meta.json).
# Set LLAMA_CPP_REF=master to build the newest version instead; newer builds can change speed and sometimes output.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REF="${LLAMA_CPP_REF:-ee46715}"
cd "$ROOT"
sudo apt-get install -y git cmake build-essential curl >/dev/null 2>&1 || true
[ -d llama.cpp/.git ] || git clone https://github.com/ggml-org/llama.cpp llama.cpp
git -C llama.cpp fetch origin
git -C llama.cpp checkout "$REF"
cmake -S llama.cpp -B llama.cpp/build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DLLAMA_CURL=OFF
cmake --build llama.cpp/build --config Release --target llama-server -j"$(nproc)"
echo "built: $ROOT/llama.cpp/build/bin/llama-server  (commit $(git -C llama.cpp rev-parse --short HEAD))"
