# Run 2026-12: main run

Twenty small models (1.5B to 27B parameters, 2-bit to 6-bit quantizations) plus four reference players, tested on:

* a **Radxa Rock 5B** (RK3588, 4 GB RAM), CPU only, cores 4-6 with 3 threads, llama.cpp `b1-ee46715`
* a **Windows PC** with a **Tesla M40 24 GB** (and a **GTX 1080 Ti** for a few early models), CUDA llama.cpp (mainline `a105b19`, model authors' forks for Dhir and Dory) and, for three models, PyTorch with bitsandbytes NF4 weights

Settings: `manifests/rock5b.json` and `manifests/windows-gpu.json` at the repository root. Method: see the [main README](../../README.md).

Files here: `results.csv` and `results.json` (same rows, every column; column meanings in [../README.md](../README.md)).

## Results snapshot

Scores are the **average over the games played** (3 games for preview and raw, 1 game for each reasoning mode), so one lucky or
unlucky game moves a number a lot. Full data with every column, the exact device and the llama.cpp build is in
[`results.csv`](results.csv) (or `results.json`).

| Model | Quant | Device | Preview avg | Raw avg | Reasoning (preview / raw) | Best tile | Suite agreement |
|---|---|---|---:|---:|---:|---:|---:|
| Ternary-Bonsai 2.5 27B | Q2_0 | Tesla M40 24GB | 4,956 | 2,908 | 1,576 / 1,508 | 1024 | 31% |
| Qwen3.5 4B | Q4_K_M | Rock 5B (CPU) | 3,287 | 661 | 3,092 / 620 | 256 | 28% |
| Spark-X2.6 4B uncensored | Q4_K_M | Tesla M40 24GB | 3,248 | 680 | 1,848 / 812 | 512 | 30% |
| LFM2.5 2.6B | Q4_K_M | Rock 5B (CPU) | 3,180 | 363 | 3,076 / 640 | 512 | 31% |
| DR-Tulu2 4B | Q4_K_M | Rock 5B (CPU) | 2,937 | 523 | 2,748 / 3,128 | 256 | 21% |
| AH-Mechanic-1 4B | Q4_K_M | Tesla M40 24GB | 2,559 | 637 | 3,068 / 904 | 256 | 19% |
| Huginn-0125 3.5B | NF4 (bnb) | Tesla M40 24GB | 2,215 | 2,755 | 828 / 620 | 256 | 27% |
| Spark-X2.6 4B | Q4_K_M | Tesla M40 24GB | 2,015 | 667 | 1,900 / 708 | 256 | 30% |
| Lumi 4B | Q4_K_M | Tesla M40 24GB | 1,909 | 935 | 2,964 / 248 | 256 | 27% |
| DeepSeek-V4-Pro Qwen3.5 4B heretic | Q4_K_M | Rock 5B (CPU) | 1,799 | 1,279 | 3,188 / 1,208 | 256 | 33% |
| Qwen3 4B Instruct 2507 | Q4_K_M | Rock 5B (CPU) | 1,783 | 1,152 | 1,880 / 500 | 256 | 34% |
| Dhir 5B-A1.7B | Q4_K_M | GTX 1080 Ti | 1,775 | 1,137 | 3,508 / 512 | 256 | 32% |
| Nemotron 3.5 Bolt E4B | Q4_K_XL | Tesla M40 24GB | 1,496 | 1,383 | 1,632 / 620 | 256 | 29% |
| CellGemma E4B | Q6_K | Tesla M40 24GB | 1,436 | 1,436 | 1,328 / 1,328 | 128 | 33% |
| Qwen3.5 2B | Q4_K_M | Rock 5B (CPU) | 1,321 | 2,764 | 2,904 / 2,308 | 256 | 30% |
| Nemotron-Labs Dory 1.0 4B | q5_k_m | GTX 1080 Ti | 1,196 | 2,532 | 1,288 / 1,172 | 256 | 26% |
| Loopie 6B-A0.6B preview | NF4 (bnb) | Tesla M40 24GB | 1,159 | 856 | 564 / 788 | 128 | 30% |
| Phi-4-mini instruct 3.8B | Q4_K_M | Rock 5B (CPU) | 1,067 | 1,052 | 1,296 / 640 | 128 | 31% |
| DeepSeek-R1-Distill-Qwen 1.5B | Q4_K_M | Rock 5B (CPU) | 956 | 1,343 | 1,352 / 716 | 128 | 33% |
| Matilda-Platypus 5B (base) | NF4 (bnb) | Tesla M40 24GB | 895 | 780 | 2,292 / 748 | 256 | 22% |
| *Random legal move* | - | any CPU | 1,024 | - | - | 256 | 28% |
| *Greedy (best immediate score)* | - | any CPU | 2,827 | - | - | 512 | - |
| *Corner heuristic (D>L>R>U)* | - | any CPU | 2,961 | - | - | 512 | - |
| *Depth-2 expectimax (search)* | - | any CPU | 19,782 | - | - | 2048 | 100% |

*Suite agreement* is the share of the 90 position-suite answers (15 positions x 2 formats x 3 thinking budgets) that picked
a move tied for best by depth-2 expectimax; a player choosing uniformly at random among legal moves would score 28%.
Reading the table:

* A **corner heuristic** (always press Down, then Left, Right, Up) averages about 2,960 points. Only a handful of models
  beat it in the preview format, most are at or below it, and none beats depth-2 expectimax (about 19,800, wins 23 of 30 games).
* Models do much better when the prompt shows the result of each move (**preview**) than when they only see the board (**raw**),
  with a few exceptions (Huginn, Qwen3.5 2B, Dory).
* Agreement with the search reference is **close to chance for nearly every model**: these small models do not "see" the best move.
* Only one model, Ternary-Bonsai 27B, has made a 1024 tile, in a single game. No model has won (2048).

**Read these numbers carefully.** Each cell comes from only 3 games (1 for reasoning), the machines and llama.cpp builds differ,
and some quants differ (see Caveats below). Speed and memory are not comparable between the Rock 5B and the PC.


## Caveats for this run
* **Small samples.** Three games per direct track, one per reasoning track. Treat differences of a few hundred points as noise.
* **Two machines, different build, different precision.** Board models ran CPU llama.cpp commit `ee46715`; PC models ran
  CUDA builds (mainline `a105b19`, or the model authors' forks for Dhir and Dory). The Huginn, Matilda-Platypus and
  Loopie results use PyTorch with 4-bit bitsandbytes (NF4) weights because llama.cpp cannot load them. Quants are the
  `Q4_K_M` of whichever repo came first, except CellGemma (Q6_K), Nemotron Bolt (Q4_K_XL), Dory (Q5_K_M) and Bonsai (Q2_0).
* **Huginn's 4096-token suite is incomplete** (its server returned errors), so its `suite_long_*` columns are empty.
* Dory runs with `--override-kv dory.num_loops=int:2` (its authors' recommended loop count).
* Several PC models started on the GTX 1080 Ti and the rest of the run moved to the M40; the table lists the card recorded in
  each model's `meta.json` and the raw `gpu_history` stays in `bench/results/<model>/meta.json` if you keep it.
* The `embla` backend name inside `bench/hf_server.py` is a leftover: that model's loader is not part of this repository, so it is not reproducible from here and has no row in the results.
* Models are listed as published, including a few community fine-tunes and uncensored variants. A model's name in the
  table is not a statement about the original lab's base model.

