# Results

One folder per benchmark run, so results from different dates, machines or llama.cpp builds never overwrite each other.
Each folder holds `results.csv`, `results.json` (same rows) and a `README.md` with the run's results snapshot and caveats.

* [`2026-12_main/`](2026-12_main/README.md) - the original run: 20 models on a Radxa Rock 5B (CPU) and a Windows PC, plus 4 reference players.
* [`2026-12_extended/`](2026-12_extended/README.md) - adds 6 more open models (26 in total), 30-seed re-runs of the top models, the hosted-API model Digby Dart 1, every finished game (`games.csv`), charts and the best-game logs.
* `_template.csv` - an empty file with the exact column header, for people who fill in a file by hand.

## Adding your own results
```bash
python analysis/summarize.py --run "bench/results|My Machine Name" --out results/2027-02_my-run/results
```
`--run` can be repeated to merge several machines into one file (`--run "dirA|Host A" --run "dirB|Host B"`). Add
`--no-reference` to leave out the four reference-player rows, and `--include-incomplete` to also list models that have not
finished every track (they are skipped by default so the table never mixes partial and full runs).
Name new folders `YYYY-MM_description` and never edit an old one: add a new folder when you test new models or re-test old ones, and write its README (results table, devices, caveats) from the `2026-12_main` one.

## Columns
| Column | Meaning |
|---|---|
| `kind` | `model` or `reference` (a non-LLM player) |
| `model_id`, `model`, `hf_model` | manifest id, display name, original Hugging Face repo |
| `gguf_repo`, `file`, `quant`, `file_gb` | the exact file tested (empty for PyTorch models and reference players) |
| `host` | the machine label you passed to `--run` |
| `accelerator` | the device that ran inference (GPU name and memory, or the CPU cores and threads used) |
| `runtime` | the inference engine and build (for example `llama.cpp b1-ee46715`, or PyTorch with NF4 weights) |
| `speed_prompt_tps`, `speed_gen_tps` | prompt processing and generation tokens per second on a fixed prompt (not comparable across devices) |
| `load_s`, `peak_mem_mb`, `peak_mem_kind` | model load time; peak memory and whether it is RAM or GPU memory |
| `preview_*`, `raw_*` | direct play, 3 games (seeds 101-103) in each prompt format |
| `reasoning_preview_*`, `reasoning_raw_*` | one game (seed 101) with a 256-token thinking budget |
| `*_games`, `*_avg_score`, `*_best_score`, `*_avg_max_tile`, `*_best_tile`, `*_avg_moves`, `*_wins` | the usual per-track statistics (`wins` = reached 2048) |
| `suite_<mode>_<format>_agree` | fraction of the 15 suite positions where the move was tied-best under depth-2 expectimax; `<mode>` is `direct`, `low` (256 thinking tokens) or `long` (4096) |
| `suite_<mode>_<format>_n` | number of suite answers graded for that cell (15 when complete; empty or lower means a gap) |
| `notes` | substitutions, gaps and anything else to know before comparing |

Always compare scores from the same row group (same device and runtime) with care: the model's moves are deterministic, but
a different llama.cpp build or precision can change them.
