#!/usr/bin/env python3
"""Turn raw benchmark output into one clean results table (CSV + JSON).

usage:
  python analysis/summarize.py --run "bench/results|Radxa Rock 5B" --out results/my-run
  python analysis/summarize.py --run "board_results|Radxa Rock 5B" --run "pc_results|Windows PC" --out results/2026-12_main

Each --run is  <results folder>|<host label>.  A results folder is what runner.py writes: one sub-folder per model
holding meta.json, <track>_s<seed>.done.json files and suite.jsonl.  The accelerator (GPU name, or the CPU cores that
were used) is read from each model's meta.json, so a model that was moved from one card to another is labelled correctly.
Only finished models (meta.json says "complete") are listed unless --include-incomplete is given.

Reference players (random / greedy / corner heuristic / depth-2 expectimax) are added from reference/baselines.json
when that file exists (made by bench/baselines.py); pass --no-reference to leave them out.
"""
import argparse, csv, glob, json, os, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bench"))
import oracle                                     # noqa: E402


TRACKS = {"preview": "preview", "raw": "raw", "think": "reasoning_preview", "think_raw": "reasoning_raw"}
MODES = ("direct", "low", "long")
_cache = {}


def jload(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def games(mdir, track):
    out = []
    for p in sorted(glob.glob(os.path.join(mdir, f"{track}_s*.done.json"))):
        d = jload(p)
        if d:
            out.append(d)
    return out


def game_stats(gs):
    if not gs:
        return {}
    return {"games": len(gs), "avg_score": round(st.mean(g["score"] for g in gs)), "best_score": max(g["score"] for g in gs),
            "avg_max_tile": round(st.mean(g["max_tile"] for g in gs)), "best_tile": max(g["max_tile"] for g in gs),
            "avg_moves": round(st.mean(g["moves"] for g in gs)), "wins": sum(bool(g["won"]) for g in gs)}


def agrees(board, move):
    key = tuple(board)
    if key not in _cache:
        _cache[key] = oracle.values(list(board), 2)
    v = _cache[key]
    return move in v and v[move] >= max(v.values()) - 1e-9


def suite_stats(path):
    """Share of fixed positions where the chosen move is the best one according to depth-2 expectimax."""
    cells = {}
    if not os.path.exists(path):
        return cells
    for line in open(path):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        cells.setdefault((r["mode"], r["obs"]), []).append(agrees(r["board"], r["move"]))
    return cells


def accelerator(meta, host):
    gpu = (meta.get("hardware") or {}).get("gpu")
    if gpu:
        return gpu
    return f"CPU only (cores {meta.get('cpus', '?')}, {meta.get('threads', '?')} threads)"


def runtime(meta):
    fi = meta.get("file_info") or {}
    if fi.get("backend"):
        return "PyTorch + transformers (" + fi.get("quant", "").replace(" (PyTorch)", "") + ")"
    return "llama.cpp " + ((meta.get("props") or {}).get("build_info") or "")


def model_row(mdir, host):
    meta = jload(os.path.join(mdir, "meta.json"), {}) or {}
    fi = meta.get("file_info") or {}
    row = {"kind": "model", "model_id": meta.get("id", os.path.basename(mdir)), "model": meta.get("name"), "hf_model": meta.get("hf"),
           "gguf_repo": None if fi.get("backend") else fi.get("repo"), "file": None if fi.get("backend") else fi.get("file"),
           "quant": fi.get("quant"), "file_gb": round(fi["bytes"] / 1e9, 2) if fi.get("bytes") else None,
           "host": host, "accelerator": accelerator(meta, host), "runtime": runtime(meta),
           "speed_prompt_tps": round(meta["speed"]["prompt_tps"], 1) if meta.get("speed", {}).get("prompt_tps") else None,
           "speed_gen_tps": round(meta["speed"]["gen_tps"], 2) if meta.get("speed", {}).get("gen_tps") else None,
           "load_s": meta.get("load_s")}
    mem = meta.get("mem_mb") or {}
    row["peak_mem_mb"] = round(mem.get("VmHWM") or mem.get("VRAM_MB") or 0) or None
    row["peak_mem_kind"] = "RAM (process peak)" if mem.get("VmHWM") else ("VRAM (nvidia-smi)" if mem.get("VRAM_MB") else None)
    for track, name in TRACKS.items():
        for k, v in game_stats(games(mdir, track)).items():
            row[f"{name}_{k}"] = v
    cells = suite_stats(os.path.join(mdir, "suite.jsonl"))
    for mode in MODES:
        for obs in ("preview", "raw"):
            c = cells.get((mode, obs))
            row[f"suite_{mode}_{obs}_agree"] = round(sum(c) / len(c), 3) if c else None
            row[f"suite_{mode}_{obs}_n"] = len(c) if c else 0
    row["notes"] = meta.get("long_skipped") and "4096-token suite not completed" or ""
    return row


def chance_level():
    """Expected suite agreement of a player that picks uniformly among the legal moves."""
    from game2048 import legal_moves
    positions = jload(os.path.join(HERE, "..", "bench", "positions.json"))
    shares = []
    for p in positions:
        v = oracle.values(p["board"], 2)
        best = [m for m in legal_moves(p["board"]) if v[m] >= max(v.values()) - 1e-9]
        shares.append(len(best) / len(v))
    return round(sum(shares) / len(shares), 3), len(positions)


def reference_rows(path):
    data = jload(path)
    if not data:
        return []
    labels = {"random": "Random legal move", "greedy": "Greedy (best immediate score)", "corner": "Corner heuristic (D>L>R>U)",
              "expectimax": "Depth-2 expectimax (search, not an LLM)"}
    rows = []
    for key, label in labels.items():
        g = [x for x in data["games"] if x["model"] == key and 101 <= x["seed"] <= 130]
        if not g:
            continue
        row = {"kind": "reference", "model_id": key, "model": label, "host": "any CPU", "accelerator": "none (algorithm)", "runtime": "python"}
        for k, v in game_stats(g).items():
            row[f"preview_{k}"] = v
            row[f"raw_{k}"] = v
        row["notes"] = "30 games, seeds 101-130 (same seeds, no prompt); one set of numbers for both observation formats"
        if key == "random":                           # expected suite agreement of a uniformly random legal move
            c, n = chance_level()
            for mode in MODES:
                for obs in ("preview", "raw"):
                    row[f"suite_{mode}_{obs}_agree"], row[f"suite_{mode}_{obs}_n"] = c, n
            row["notes"] += "; suite columns hold the expected agreement of random play (chance level)"
        rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="append", required=True, help="<results folder>|<host label>, repeatable")
    ap.add_argument("--out", required=True, help="output path without extension; writes .csv and .json")
    ap.add_argument("--reference", default=os.path.join(HERE, "..", "reference", "baselines.json"))
    ap.add_argument("--no-reference", action="store_true")
    ap.add_argument("--include-incomplete", action="store_true")
    a = ap.parse_args()
    rows = []
    for spec in a.run:
        folder, _, host = spec.partition("|")
        for mdir in sorted(glob.glob(os.path.join(folder, "*"))):
            meta = jload(os.path.join(mdir, "meta.json"))
            if not meta or not (meta.get("complete") or a.include_incomplete) or not meta.get("file_info"):
                continue
            rows.append(model_row(mdir, host or "unspecified"))
    if not a.no_reference:
        rows += reference_rows(a.reference)
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)
    with open(a.out + ".json", "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1)
    print(f"{len(rows)} rows -> {a.out}.csv / .json")


if __name__ == "__main__":
    main()
