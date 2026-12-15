# LLM 2048 benchmark - A benchmark to test the abilities of local LLMs at playing the puzzle game 2048.

How well does a small language model play **2048** when it gets nothing but the board in text and has to name a move?
This repository contains the exact benchmark and scripts, plus a
folder of published results. Everything is deterministic and resumable, it runs on a CPU-only single-board computer (Radxa Rock 5B)
or a Windows PC with an NVIDIA GPU, and a new model is added with a few lines of JSON.

* `bench/` - the benchmark itself (game engine, prompts, test positions, runner, PC wrapper)
* `manifests/` - the exact model lists and settings that were run (`rock5b.json`, `windows-gpu.json`)
* `rock5b/`, `windows-gpu/` - setup and launch scripts for each machine
* `analysis/summarize.py` - turns raw run output into the results table
* `results/` - one folder per benchmark run, each with its data and a README holding the results snapshot (see [results/README.md](results/README.md))
* `reference/baselines.json` - random / greedy / corner / expectimax players on the same seeds
* `analysis/extended/` - charts and video code for the extended run (reads `results/2026-12_extended/games.csv`)

## How the benchmark works

### The game
Standard 4x4 2048. A move slides every tile (U, D, L or R); equal neighbours merge and add to the score; then a new tile
appears in a random empty cell (2 with 90 percent, 4 with 10 percent). The game ends at a **2048 tile** (win) or when no
move is possible. The random spawns come from `random.Random(seed)` so **the same seed is the same game for every
model**, as long as the model makes the same moves. Seeds 101, 102 and 103 are the standard games. See `bench/game2048.py`.

### What the model sees
Two observation formats ("tracks"), always with the same system prompt (`bench/prompts.py`):

```
Board:
4 4 2 4
2 0 4 0
0 0 0 0
0 0 0 0
Result of each possible move (rows top to bottom, separated by /):
D (down): 0 0 0 0 / 0 0 0 0 / 4 0 2 0 / 2 4 4 4 | gain 0, empty 10
L (left): 8 2 4 0 / 2 4 0 0 / 0 0 0 0 / 0 0 0 0 | gain 8, empty 11
R (right): 0 8 2 4 / 0 0 2 4 / 0 0 0 0 / 0 0 0 0 | gain 8, empty 11
Best move? One letter.
```
**preview**: the board plus the board each legal move would produce (before the random spawn), its score gain and number of
empty cells. **raw**: only the board and the list of legal move letters (`Possible moves: D (down), L (left), R (right)`).

### How a move is read (no parsing, no retries)
The prompt is rendered with the model's own chat template (thinking off), and the assistant turn is pre-filled with
`Best move:`. The server then returns the **probability of the next token**; the benchmark adds up the probability mass on
U, D, L, R (and the words UP, DOWN, LEFT, RIGHT) and plays the **most probable legal move**. This is greedy decoding, so a
game is fully reproducible, and a model cannot lose a move to formatting. If a model first writes formatting or a filler word
(`**`, `The`, `Move`), up to four such tokens are stepped over. If a model puts zero probability on every legal move, a
deterministic hash of the seed and move number picks one, and the move is recorded with `"fallback": true`. Illegal moves
can never be played, because only legal letters are considered.

### What is measured, per model
| Track | Games | What it tests |
|---|---|---|
| `preview` | 3 (seeds 101-103), played to the end | direct play, move previews in the prompt |
| `raw` | 3 (seeds 101-103) | direct play from the bare board |
| `think` / `think_raw` (reported as *reasoning*) | 1 game each (seed 101), played to the end | the model may think up to **256 tokens** before answering, sampled at temperature 0.6, top-p 0.95 |
| position suite | 15 fixed boards (`bench/positions.json`, stages from 32 up to 512) x 2 formats x 3 modes = 90 answers | *direct* (no thinking), *low* (256 thinking tokens), *long* (4096 thinking tokens, context 5120) |
| speed test | once | prompt-processing and generation tokens per second on a fixed prompt, plus peak memory |

For reasoning the benchmark uses the model's own thinking mode when its chat template has one (lowest reasoning effort offered);
otherwise it adds a short "think about the options briefly" instruction and lets the model write. After the thinking budget
is used or the model stops, the final move is read with the same `Best move:` probability trick, so a model that runs out of
tokens still has to answer. Games always run until they end: the manifest has `budget_s` time caps per track, but they are set to a billion seconds, so in practice there is no move or time cap (set them lower for a quick smoke run).

### Scores
* **Average score / best score / average max tile / best tile / average moves / wins** over the games of a track.
* **Suite agreement**: the share of suite positions where the chosen move has a depth-2 expectimax value equal to the best
  legal move's (ties count). A depth-2 search is a noisy judge, so use it to compare models, not as ground truth.
* **Reference players** play the identical seeds: random, greedy (largest immediate score), the corner heuristic, and
  depth-2 expectimax (`bench/oracle.py`).

## Reproduce it

You need about 15 GB free disk per model download (files are deleted after each model), Python 3.8+ and a machine
that can run llama.cpp. Each machine builds its own `llama-server`.

### Rock 5B (or any Linux SBC/Machine, CPU)
```bash
git clone <this repository> && cd llm-2048-benchmark
rock5b/build_llamacpp.sh        # builds llama-server into ./llama.cpp
rock5b/run.sh                   # runs manifests/rock5b.json, resumable, results in bench/results/
```
Details and timings: [rock5b/README.md](rock5b/README.md).

### Windows PC with an NVIDIA GPU
```bat
windows-gpu\build_llamacpp.bat                 :: needs Git, CMake, Visual Studio Build Tools, CUDA 12.x
windows-gpu\run_gguf.bat ah-mechanic-4b lumi-4b
```
Details, PyTorch models and GPU selection: [windows-gpu/README.md](windows-gpu/README.md).

### Turn a run into a results file
```bash
python analysis/summarize.py --run "bench/results|My machine name" --out results/2027-01_my-run/results
```
This reads every finished model in `bench/results/`, adds the accelerator and llama.cpp build recorded by the run, grades
the position suite, appends the reference players and writes `results/2027-01_my-run/results.csv` and `.json`. Put a README next to them for the run (copy [results/2026-12_main/README.md](results/2026-12_main/README.md) as a model).

### Check that your setup matches
Run a model that already has published numbers in `results/` (for example `qwen3.5-4b` on the Rock 5B with the llama.cpp commit listed there):
its game moves should reproduce exactly because play is greedy and seeded. Small differences can appear on other
hardware or llama.cpp builds (floating point), and once one move differs the rest of that game diverges, so compare
averages across seeds, not single games.

## Reproducibility notes
* Play is greedy and seeded, but a different llama.cpp build, GPU or precision can change floating-point results and therefore some moves; once one move differs the rest of that game diverges. Compare averages over several seeds, not single games.
* Three games per direct track and one per reasoning track is a small sample: treat differences of a few hundred points as noise. Raise `games` in the manifest for tighter numbers.
* Speed and memory depend entirely on the device, so only compare them within one machine.

## Adding a model
Add an entry to `manifests/rock5b.json` or `manifests/windows-gpu.json`:

```json
{"id": "my-model-4b", "hf": "owner/My-Model-4B", "name": "My Model 4B",
  "gguf_repos": ["bartowski/owner_My-Model-4B-GGUF"], "quants": ["Q4_K_M"], "max_gb": 3.5}
```
* `id` - folder name in the results; `hf` - original model repo; `name` - display name.
* `gguf_repos` - Hugging Face repos to look for a GGUF in. If empty or no match, the runner searches for community
  quantizations of `hf`, preferring unsloth, bartowski, lmstudio-community and mradermacher.
* `quants` - quant names to try in order (default list is in `config`); `max_gb` - largest file allowed.
* Optional: `server` (a different llama-server build, path relative to the repository), `server_args`, `ctx`,
  `template_kwargs`, `think` (`{"open": "<think>\n", "close": "</think>"}` for models whose template does not open a
  thinking block), `prefill`, `sharded: true` (two-file GGUFs, Windows wrapper only) and `variants` for alternate files.

Settings shared by all models (games per track, first seed, thinking budgets, context, thread count, time caps) live under `config` in the manifest; the track names there are `preview`, `raw`, `think`, `think_raw`, plus a `suite` and a `long` block.
A manifest is re-read between games, so you can change the budgets of a running benchmark.

## Layout
```
bench/            game2048.py  prompts.py  positions.json  runner.py  oracle.py  baselines.py
                  desktop_run.py desktop_big.py gpupick.py hf_server.py hubfix.py   (Windows/GPU wrapper and PyTorch server)
manifests/        rock5b.json  windows-gpu.json
rock5b/           build_llamacpp.sh  run.sh
windows-gpu/      build_llamacpp.bat setup_python.bat run_gguf.bat run_pytorch.bat
analysis/         summarize.py
reference/        baselines.json
results/          README.md  _template.csv  2026-12_main/ (results.csv, results.json, README.md)  + one folder per future run
```
`bench/runner.py` is the single runner used on both machines; `desktop_run.py` only swaps in a GPU-aware server launcher
(and downloader) for Windows. Standard library only on the Rock 5B; the Windows wrapper also needs `huggingface_hub` for the
PyTorch models only.

## License
MIT (see `LICENSE`). Model weights are downloaded from their authors and keep their own licenses.
