#!/usr/bin/env bash
# Run the whole benchmark on a Rock 5B (or any ARM / x86 Linux box) with the CPU-only llama.cpp build.
# usage: rock5b/run.sh [manifest]        default manifest: manifests/rock5b.json
# Safe to stop (Ctrl-C) and start again: it resumes from the last saved move. Results go to bench/results/.
# Tip: run it inside tmux or `nohup rock5b/run.sh > run.log 2>&1 &` so it survives a closed SSH session.
# The manifest's "cpus" and "threads" decide which cores llama-server is pinned to (taskset); edit them for your CPU.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MANIFEST="${1:-$ROOT/manifests/rock5b.json}"
[ -x "$ROOT/llama.cpp/build/bin/llama-server" ] || { echo "build llama.cpp first: rock5b/build_llamacpp.sh"; exit 1; }
cd "$ROOT/bench"
exec python3 runner.py "$MANIFEST"
