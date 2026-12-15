# analysis/extended

Code that draws the charts and the video of the extended run ([results/2026-12_extended](../../results/2026-12_extended/README.md)).
Everything reads `results/2026-12_extended/games.csv`, `manifests/*.json` and `reference/baselines.json`, so no model has to be run again.

| File | What it does |
|---|---|
| `g2048lib.py` | shared data loading, colours, lab badges (loaded by the scripts below, not run on its own) |
| `charts_main.py` | leaderboard, brute-force (30 seeds) strip, tile counts, top games, preview vs raw |
| `charts89.py` | rules vs models, Digby 1024 tiles |
| `make_video.py`, `video_sections.py` | the 2.5 minute video (needs `ffmpeg` on the PATH) |
| `get_pfps.py` | downloads the Hugging Face lab avatars into `avatars/` (needs internet, no extra packages) |
| `avatars/` | the 18 lab avatars that were downloaded; a missing avatar falls back to a coloured monogram |

```bash
pip install matplotlib numpy pillow
python analysis/extended/charts_main.py      # writes PNGs to results/2026-12_extended/charts (or G2048_OUT)
python analysis/extended/charts89.py
python analysis/extended/make_video.py       # writes g2048_video.mp4 next to the charts
```
The video uses the move logs in `results/2026-12_extended/best_games/`. Optional background music is not included.
