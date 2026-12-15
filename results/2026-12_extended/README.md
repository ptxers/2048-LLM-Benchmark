# Run 2026-12 extended: 26 open models, extra seeds, and Digby Dart 1

This folder extends [`../2026-12_main/`](../2026-12_main/README.md). Nothing in the main run was edited.

What is new:

* **6 more open models** (marked `*` below): Qwen4 35B-A3B, Inkling 2 Mini, Muse Glimmer 30B, Nemotron Cascade 14B Thinking (i1), Nanbeige4.3 3B and LFM3 1.7B. That makes 26 open models in total.
* **30-seed re-runs of the four best direct-mode players** (Qwen4, Ternary-Bonsai, Spark-X2.6 uncensored, Dhir): seeds 101-130 in the preview format, to check that three games are not luck.
* **One hosted-API model, Digby Dart 1**, kept out of the open-model rankings because it is a paid API and is not confirmed to have open weights. It has its own tracks: 13 preview games, 8 raw games and 15/16 games with a 1,024-token thinking budget.
* **Charts and a video** built from the same data (`charts/`, code in [`analysis/extended/`](../../analysis/extended/README.md)).

Files: `results.csv` / `results.json` (one row per model, every track), `games.csv` (**every finished game**, 370 rows: model, track, seed, score, max tile, moves), `charts/` (the nine PNGs), `best_games/` (move logs of the five games used in the video).

Method is unchanged (see the [main README](../../README.md)): same engine, seeds, prompts, greedy decoding from the probability of the next token. Seeds 101-103 are the standard 3-game tracks; seeds 104-130 are the extra games. Digby's thinking tracks use a 1,024-token budget (the open models use 256 tokens), and Digby's moves are read from the API's token log-probabilities, as described in `bench/api_run.py`.

## Ranking of the 26 open models

Sorted by the **3-game preview average** (seeds 101-103), the same measure as the main run. The "30 games" column is the average over seeds 101-130 for the four models that were re-run. Digby is not in this table.

| # | Model | Lab | Quant | Device | Preview avg (3 games) | Preview avg (30 games) | Best game | Raw avg (3 games) | Thinking game preview / raw (seed 101) | 1024 tiles |
|---:|---|---|---|---|---:|---|---:|---:|---|---|
| 1 | Qwen4 35B-A3B * | Qwen | UD-IQ2_XXS | Windows PC GPU | 8,144 | 5,317 (30 games) | 12,644 | 1,600 | 2,796 / 764 | 2 of 35 |
| 2 | Ternary-Bonsai 2.5 27B | prism-ml | Q2_0 | Windows PC GPU | 4,956 | 3,998 (30 games) | 11,372 | 2,908 | 1,576 / 1,508 | 1 of 35 |
| 3 | Qwen3.5 4B | Qwen | Q4_K_M | Rock 5B (CPU) | 3,287 | - | 3,800 | 661 | 3,092 / 620 | 0 of 8 |
| 4 | Spark-X2.6 4B uncensored | electroglyph | Q4_K_M | Windows PC GPU | 3,248 | 3,227 (30 games) | 6,004 | 680 | 1,848 / 812 | 0 of 35 |
| 5 | LFM2.5 2.6B | LiquidAI | Q4_K_M | Rock 5B (CPU) | 3,180 | - | 4,616 | 363 | 3,076 / 640 | 0 of 8 |
| 6 | Nanbeige4.3 3B * | Nanbeige | Q4_K_M | Rock 5B (CPU) | 3,025 | - | 3,828 | 716 | 3,104 / 768 | 0 of 8 |
| 7 | DR-Tulu2 4B | allenai | Q4_K_M | Rock 5B (CPU) | 2,937 | - | 4,156 | 523 | 2,748 / 3,128 | 0 of 8 |
| 8 | Inkling 2 Mini * | thinkingmachines | UD-IQ2_XXS | Windows PC GPU | 2,801 | - | 3,812 | 855 | 1,720 / 1,632 | 0 of 8 |
| 9 | AH-Mechanic-1 4B | ahtx | Q4_K_M | Windows PC GPU | 2,559 | - | 3,064 | 637 | 3,068 / 904 | 0 of 8 |
| 10 | LFM3 1.7B * | LiquidAI | Q4_K_M | Rock 5B (CPU) | 2,384 | - | 3,108 | 2,217 | 2,616 / 604 | 0 of 8 |
| 11 | Huginn-0125 3.5B | tomg-group-umd | NF4 (bnb) | Windows PC GPU | 2,215 | - | 3,036 | 2,755 | 828 / 620 | 0 of 8 |
| 12 | Nemotron Cascade 14B (i1) * | nvidia | i1-Q4_K_M | Windows PC GPU | 2,065 | - | 3,412 | 1,129 | 3,448 / 1,964 | 0 of 8 |
| 13 | Spark-X2.6 4B | XHToken | Q4_K_M | Windows PC GPU | 2,015 | - | 3,128 | 667 | 1,900 / 708 | 0 of 8 |
| 14 | Lumi 4B | ceia-research | Q4_K_M | Windows PC GPU | 1,909 | - | 2,776 | 935 | 2,964 / 248 | 0 of 8 |
| 15 | DeepSeek-V4-Pro Qwen3.5 4B heretic | mradermacher | Q4_K_M | Rock 5B (CPU) | 1,799 | - | 1,852 | 1,279 | 3,188 / 1,208 | 0 of 8 |
| 16 | Qwen3 4B Instruct 2507 | Qwen | Q4_K_M | Rock 5B (CPU) | 1,783 | - | 3,028 | 1,152 | 1,880 / 500 | 0 of 8 |
| 17 | Dhir 5B-A1.7B | zenteiq-ai | Q4_K_M | Windows PC GPU | 1,775 | 2,013 (30 games) | 2,056 | 1,137 | 3,508 / 512 | 0 of 35 |
| 18 | Muse Glimmer 30B * | meta-models | UD-IQ2_XXS | Windows PC GPU | 1,757 | - | 2,488 | 591 | 2,552 / 2,508 | 0 of 8 |
| 19 | Nemotron 3.5 Bolt E4B | nvidia | Q4_K_XL | Windows PC GPU | 1,496 | - | 2,416 | 1,383 | 1,632 / 620 | 0 of 8 |
| 20 | CellGemma E4B | google | Q6_K | Windows PC GPU | 1,436 | - | 1,532 | 1,436 | 1,328 / 1,328 | 0 of 8 |
| 21 | Qwen3.5 2B | Qwen | Q4_K_M | Rock 5B (CPU) | 1,321 | - | 1,608 | 2,764 | 2,904 / 2,308 | 0 of 8 |
| 22 | Nemotron-Labs Dory 1.0 4B | nvidia | Q5_K_M | Windows PC GPU | 1,196 | - | 1,496 | 2,532 | 1,288 / 1,172 | 0 of 8 |
| 23 | Loopie 6B-A0.6B preview | zitian-gao | NF4 (bnb) | Windows PC GPU | 1,159 | - | 1,336 | 856 | 564 / 788 | 0 of 8 |
| 24 | Phi-4-mini instruct 3.8B | microsoft | Q4_K_M | Rock 5B (CPU) | 1,067 | - | 1,656 | 1,052 | 1,296 / 640 | 0 of 8 |
| 25 | DeepSeek-R1-Distill-Qwen 1.5B | deepseek-ai | Q4_K_M | Rock 5B (CPU) | 956 | - | 1,348 | 1,343 | 1,352 / 716 | 0 of 8 |
| 26 | Matilda-Platypus 5B (base) | Maincode | NF4 (bnb) | Windows PC GPU | 895 | - | 1,384 | 780 | 2,292 / 748 | 0 of 8 |

*Reference players, seeds 101-130 (30 games each):* random 1,024, greedy 2,827, corner 2,961, depth-2 expectimax 19,782 (made a 2048 tile in 23 of 30 games).

## What the data says

* **No open model has made a 2048 tile.** A 1024 tile happened 3 times in 316 open-model games (Qwen4 2, Ternary-Bonsai 1).
* **Rule-based players:** random is beaten by 24 of 26 models, the greedy rule by 7, the one-line corner rule by 6, and depth-2 expectimax by 0. (Compared on the 3-game averages; the four re-run models use their 30-game averages in the video.)
* **Three games are noisy.** With 30 seeds the averages move: Qwen4 from 8,144 to 5,317, Ternary-Bonsai from 4,956 to 3,998, Spark-X2.6 uncensored from 3,248 to 3,227, Dhir from 1,775 to 2,013. The order of the top two held.
* **Preview vs raw:** showing the result of each move beat the bare board for 21 of 26 models (average 2,360 vs 1,267). Raw did better for 4 models and tied for 1.
* **Thinking (256 tokens) vs none, open models, one game each (seed 101):** better on the preview prompt for 15 of 26 models (mean change +232), better on the raw prompt for 10 of 26 (mean change -85). With one game per model this is anecdote, not ranking.

## Digby Dart 1 (hosted API)

| Track | Games | Average | Best | 1024 tiles |
|---|---:|---:|---:|---:|
| preview | 13 | 6,410 | 10,592 | 2 |
| raw | 8 | 6,280 | 11,628 | 1 |
| think | 1 | 6,956 | 6,956 | 0 |
| think_raw | 1 | 3,824 | 3,824 | 0 |
| think1024 | 15 | 5,441 | 12,312 | 2 |
| think1024_raw | 16 | 4,058 | 7,340 | 0 |

* 1024 tiles: Digby 5 of 54 games (9.3%), Qwen4 2 of 35, Ternary-Bonsai 1 of 35, every other open model 0 of 246. Digby played a different mix of tracks, so compare the rates, not only the counts.
* Paired seeds, 1,024-token thinking vs no thinking: preview 13 games 6,410 vs 5,595 (thinking better in 4); raw 8 games 6,280 vs 4,660 (thinking better in 2). Thinking made Digby worse.
* API runs cost money per token and the key must never be stored in a file: `bench/api_run.py` and `bench/api_many.py` read it from the `API_KEY` environment variable only.

## Caveats

* Seeds differ by model: 3 games for most, 30 for the four re-run models, 13/8/15/16 for Digby. Averages of different sample sizes are not directly comparable; use the 3-game column to rank.
* The 6 new models were run on the same two machines as the main run (the two Liquid/Nanbeige small ones on the Rock 5B, the rest on the Windows PC GPU); speed and memory columns of the main run were not collected again.
* The position suite (agreement with depth-2 expectimax) was **not** re-run for the 6 new models, so there are no suite columns here.
* Huginn's long-budget suite results are missing in the main run too. Sapiens was never run, and Embla was dropped (its unofficial reconstruction could not be run fairly).
* Lab avatars in the charts were fetched from Hugging Face; two labs (`zitian-gao`, `mradermacher`) had none, so those show a coloured monogram.

## Reproduce

```bash
# extra seeds (direct mode), any model in the manifest, resumable
python bench/many_seeds.py qwen4-35b-a3b ternary-bonsai-2.5-27b spark-x2.6-4b-unc dhir-5b-a1.7b --seeds 104-130 --obs preview
# hosted API model (key from the environment, never from a file)
set API_KEY=...            (Windows)     export API_KEY=...   (Linux)
python bench/api_run.py digby-dart-1 --probe      # 2 tiny requests, shows the cost
python bench/api_run.py digby-dart-1
python bench/api_many.py direct                   # or: think, report   (set API_PRICE_IN, API_PRICE_OUT, API_BUDGET_USD first)
# charts and video from games.csv
python analysis/extended/charts_main.py
python analysis/extended/charts89.py
python analysis/extended/make_video.py
```
