r"""Extra-seed games in direct mode (no thinking), to see how high a model's best tile really goes.
usage: python many_seeds.py <model-id> [<model-id> ...] [--seeds 104-130] [--obs preview,raw]
Results go to results_many\<id>\<track>_s<seed>.jsonl, never into results\, so the main benchmark is untouched.
Safe to close and run again: finished games are skipped and a half-played game resumes.
Do not run while another benchmark window is open (they share port 8199)."""
import json, os, sys, threading, time
from collections import Counter

import desktop_run as D          # sets HF_HOME, imports runner and gpupick
import runner

HERE = D.HERE


def opt(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def main():
    ids = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and not sys.argv[i - 1].startswith("--")]
    lo, hi = (int(x) for x in opt("--seeds", "104-130").split("-"))
    tracks = opt("--obs", "preview").split(",")
    manifest = json.load(open(D.MANIFEST_PATH))      # set G2048_MANIFEST to pick manifests/rock5b.json etc.
    cfg = manifest["config"]
    models = {m["id"]: m for m in manifest["models"]}
    for i in ids:
        if i not in models:
            sys.exit("unknown model id " + i + "; choose from: " + ", ".join(models))
    main_res = runner.RES
    runner.RES = os.path.join(HERE, "results_many")
    os.makedirs(runner.RES, exist_ok=True)
    D.CARD = D.gpupick.apply()
    D.keep_awake()
    D.guard_heat()
    runner.temps = lambda: D.smi("temperature.gpu")
    threading.Thread(target=D.heartbeat, daemon=True).start()
    summary = {}
    for mid in ids:
        m = dict(models[mid])
        m["keep"] = True
        if m.get("backend"):
            print(mid, "needs the PyTorch backend, not supported by this script"); continue
        m["server"] = runner.server_path(m, cfg)
        if not os.path.exists(m["server"]):
            print(m["server"], "not found, skipping", mid); continue
        mdir = os.path.join(runner.RES, mid)
        os.makedirs(mdir, exist_ok=True)
        mpath = os.path.join(mdir, "meta.json")
        meta = runner.jload(mpath, {}) or {}
        main_meta = runner.jload(os.path.join(main_res, mid, "meta.json"), {}) or {}
        try:
            info = meta.get("file_info") or main_meta.get("file_info") or runner.resolve(m, cfg)
            meta.update(id=mid, name=m["name"], hf=m["hf"], file_info=info, purpose="extra seeds, direct mode",
                        hardware={"gpu": f"{D.CARD['name']}, {D.CARD['memory']}, {D.CARD['driver']}"})
            runner.jdump(meta, mpath)
            runner.log(mid, "->", info["repo"], info["file"], f"{info['bytes'] / 1e9:.2f} GB")
            path, _ = D.download(info)
            srv = D.Server(path, m, cfg, os.path.join(mdir, "server.log"))
        except Exception as e:
            runner.log(mid, "could not start:", e)
            continue
        try:
            from game2048 import Game
            from prompts import user_prompt
            mass = sum(runner.ask_letter(runner.render(m, user_prompt(Game(1).board, "preview")), cfg["n_probs"])[0].values())
            runner.log(f"  sanity check: probability on U/D/L/R = {mass:.2f}")
            if mass < 0.2:
                runner.log("  SUSPICIOUS, skipping", mid, "(see results_many\\" + mid + "\\server.log)")
                continue
            for track in tracks:
                for seed in range(lo, hi + 1):
                    runner.play_game(m, cfg, srv, mdir, track, seed, time.time() + 10 ** 9)
            meta["complete"] = True
            runner.jdump(meta, mpath)
        finally:
            srv.stop()
        for track in tracks:
            rows = [runner.jload(os.path.join(mdir, f"{track}_s{s}.done.json")) for s in range(lo, hi + 1)]
            rows = [r for r in rows if r]
            if rows:
                summary[f"{mid} {track}"] = (len(rows), sum(r["score"] for r in rows) / len(rows),
                                             sorted(Counter(r["max_tile"] for r in rows).items()))
    print("\n=== summary (games, average score, tile counts) ===")
    for k, (n, avg, c) in summary.items():
        print(f"{k:34} {n:3d} games  avg {avg:7.0f}  tiles {dict(c)}")


if __name__ == "__main__":
    main()
