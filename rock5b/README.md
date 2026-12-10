# Running on a Radxa Rock 5B (CPU only)

The Rock 5B results were produced on a **Radxa Rock 5B, 4 GB RAM, Rockchip RK3588**, using only the three
Cortex-A76 cores 4-6 (`taskset -c 4-6`, 3 threads), plain CPU llama.cpp, no NPU, no GPU.
The little cores (0-3) download the next model while the current one plays.

```bash
git clone <this repo> && cd llm-2048-benchmark
rock5b/build_llamacpp.sh          # ~15 minutes, builds llama-server
rock5b/run.sh                     # runs every model in manifests/rock5b.json, one after the other
```

* Needs Python 3.8+ (standard library only), `git`, `cmake`, a C++ compiler, `curl`, and about 15 GB of free disk
  for one model download at a time (each file is deleted after its model finishes).
* A 4 GB board is tight. The runs used 1.5-2 GB of swap and stopped other CPU-hungry services while a model was
  running, so the timings (not the scores) were not disturbed. Anything that uses CPU or memory during a run
  changes tokens per second but not the moves a model picks at temperature 0.
* Expect **about a day per 4B model** on this board (a full game is hundreds of model calls and the reasoning
  games are much slower). The scripts are resumable, so it is fine to stop and continue.
* To change what runs, edit `manifests/rock5b.json` (see the main README, "Adding a model").
