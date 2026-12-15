#!/usr/bin/env python3
r"""Extra Digby games under a hard dollar cap (a follow-up to the main benchmark, never touches results\).

usage:  python api_many.py direct          extra direct-mode games (preview + raw), seeds 104-113, alternating so any stop is balanced
        python api_many.py think           expanded-reasoning games (1024 thinking tokens instead of 256), seeds 101-106, preview + raw
        python api_many.py <phase> --probe one tiny request + a cost projection, then exit
        python api_many.py report          summary table of everything finished (main results + these runs), also saved to results_many\digby_report.txt

Needs (set by run_api_many.bat, never stored in a file):
  API_KEY, API_PRICE_IN, API_PRICE_OUT   (USD per 1 million tokens)      API_BUDGET_USD  hard cap for THIS phase (cumulative across resumes)
Optional: API_DELAY (default 1.5 s between requests), THINK_TOKENS (default 1024), MANY_FIRST/MANY_LAST (direct seeds, default 104/113),
          THINK_FIRST/THINK_LAST (reasoning seeds, default 101/106)

Results: results_many\digby-dart-1\ (direct) and results_many\digby-dart-1-think<N>\ (reasoning). Safe to close and run again, it resumes.
Before each game it checks that the biggest game so far still fits in the cap; if not it stops cleanly instead of leaving a half-played game."""
import json, os, sys, time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import api_run as A                                       # noqa: E402  (reads API_KEY / API_DELAY / API_PRICE_* / API_BUDGET_USD at import)
import runner                                             # noqa: E402
from runner import jdump, jload, log                      # noqa: E402
from game2048 import Game                                 # noqa: E402
from prompts import user_prompt                           # noqa: E402

MODEL = "digby-dart-1"
THINK = int(os.environ.get("THINK_TOKENS", 1024))
MANY = os.path.join(HERE, "results_many")
MAIN = os.path.join(HERE, "results")


def spec(phase):
    if phase == "direct":
        return {"folder": MODEL, "label": "extra seeds, direct mode",
                "tracks": {"preview": {}, "raw": {}},
                "seeds": range(int(os.environ.get("MANY_FIRST", 104)), int(os.environ.get("MANY_LAST", 113)) + 1)}
    if phase == "think":
        return {"folder": f"{MODEL}-think{THINK}", "label": f"expanded reasoning ({THINK} thinking tokens)",
                "tracks": {f"think{THINK}": {"obs": "preview", "think_tokens": THINK},
                           f"think{THINK}_raw": {"obs": "raw", "think_tokens": THINK}},
                "seeds": range(int(os.environ.get("THINK_FIRST", 101)), int(os.environ.get("THINK_LAST", 106)) + 1)}
    sys.exit("phase must be direct, think or report")


def need_prices():
    pi, po = os.environ.get("API_PRICE_IN"), os.environ.get("API_PRICE_OUT")
    try:
        ok = pi and po and float(pi) + float(po) > 0
    except ValueError:
        ok = False
    if not ok:
        sys.exit("API_PRICE_IN and API_PRICE_OUT (USD per 1M tokens, above 0) are required: they are what the spend cap is computed from.")
    return float(pi), float(po)


def probe(m, sp):
    pi, po = need_prices()
    g = Game(101)
    t0 = time.time()
    out = A.answer_call([{"role": "system", "content": runner.SYSTEM}, {"role": "user", "content": user_prompt(g.board, "preview")}])
    dt = time.time() - t0
    ch = out["choices"][0]
    probs, top, prefix, lp = A.read_answer(out)
    u = out.get("usage") or {}
    if sum(probs.values()) == 0:
        sys.exit("PROBE FAILED: no readable move in the reply. Nothing was run.")
    move_cost = u.get("prompt_tokens", 450) * pi / 1e6 + u.get("completion_tokens", 1000) * po / 1e6
    game = move_cost * 430
    log(f"probe: reply {(ch.get('message') or {}).get('content')!r}, {u.get('prompt_tokens')} in / {u.get('completion_tokens')} out tokens, {dt:.1f} s")
    log(f"  one move costs about ${move_cost:.4f}; a typical 430-move direct game about ${game:.2f} (one sample, the first finished game gives the real figure)")
    log(f"  phase cap ${A.BUDGET:.2f} -> about {A.BUDGET / game:.0f} direct games, or about {A.BUDGET / (game * 2.2):.0f} reasoning games (a reasoning move is roughly 2x: it makes two requests)")
    log("  after the first finished game compare the figure printed here with your account balance; if the balance fell by more, re-enter higher prices.")
    jdump(A.API.spend, A.API.spend_path)


def one_phase(phase):
    sp = spec(phase)
    manifest = json.load(open(A.MANIFEST))
    m = next(x for x in manifest["models"] if x["id"] == MODEL)
    m = dict(m, id=sp["folder"], name=m["name"] + (" (extra seeds)" if phase == "direct" else f" (reasoning {THINK})"))
    cfg = dict(manifest["config"], tracks={t: dict(tc, games=1, first_seed=0) for t, tc in sp["tracks"].items()})
    mdir = os.path.join(MANY, sp["folder"])
    os.makedirs(mdir, exist_ok=True)
    A.ANSWER_TOKENS = int(os.environ.get("API_ANSWER_TOKENS") or m.get("answer_tokens") or 8)
    runner.RES = MANY
    runner.ask_letter, runner.ask_think, runner.render = A.ask_letter, A.ask_think, A.render
    runner.temps = lambda: None
    runner.status = lambda **kw: print("  " + " ".join(f"{k}={v}" for k, v in kw.items() if k in ("track", "seed", "move", "score", "max_tile")), flush=True)
    pi, po = need_prices()
    if "--probe" not in sys.argv:
        A.quarantine(mdir)
        A.audit(mdir, max_fallback=0.25)       # keep paid-for games that contain a few illegal answers; only junk is replayed
    A.API = A.Api(m, mdir)
    if "--probe" in sys.argv:
        return probe(m, sp)
    meta = jload(os.path.join(mdir, "meta.json"), {}) or {}
    meta.update(id=m["id"], name=m["name"], hf="", api={"provider": m.get("provider"), "model": m["api_model"]}, purpose=sp["label"],
                file_info={"repo": m.get("provider", "API"), "file": m["api_model"], "bytes": None, "quant": "hosted API"}, cpus=None, threads=None)
    meta.pop("error", None); meta.pop("complete", None)
    jdump(meta, os.path.join(mdir, "meta.json"))
    srv = A.NoServer()
    costs, finished = [], 0
    log(f"=== {phase}: {sp['label']}, folder results_many\\{sp['folder']}, cap ${A.BUDGET:.2f}, already spent ${A.API.spend['usd']:.2f} ===")
    try:
        for seed in sp["seeds"]:
            for track in sp["tracks"]:
                jl = os.path.join(mdir, f"{track}_s{seed}.jsonl")
                if os.path.exists(jl[:-6] + ".done.json"):
                    continue
                if costs and A.API.spend["usd"] + max(costs) > A.BUDGET:
                    raise A.BudgetExceeded(f"spent ${A.API.spend['usd']:.2f}; the next game (up to ${max(costs):.2f}) would not fit in the ${A.BUDGET:.2f} cap")
                fresh, before = not os.path.exists(jl), A.API.spend["usd"]
                runner.play_game(m, cfg, srv, mdir, track, seed, time.time() + 1e9)
                jdump(A.API.spend, A.API.spend_path)
                finished += 1
                c = A.API.spend["usd"] - before
                if fresh:
                    costs.append(c)
                log(f"  game cost ${c:.2f}; total ${A.API.spend['usd']:.2f} of ${A.BUDGET:.2f}; about {max(0, int((A.BUDGET - A.API.spend['usd']) / max(costs or [c])))} more games fit")
        meta["complete"] = True
        log(f"=== {phase} finished: every planned game is done ===")
    except A.OutOfCredit as e:
        meta["error"] = "out of credit: " + str(e)
        log("STOPPED: the API says the credit is used up (" + str(e)[:160] + "). Progress is saved.")
    except A.BudgetExceeded as e:
        meta["error"] = "stopped by the spend cap: " + str(e)
        log("STOPPED by the spend cap:", e, "- progress is saved; raise API_BUDGET_USD and run again to continue")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"[:2000]
        log("FAILED:", meta["error"])
    finally:
        meta["spend"] = A.API.spend
        jdump(A.API.spend, A.API.spend_path)
        jdump(meta, os.path.join(mdir, "meta.json"))
        log(f"  spent ${A.API.spend['usd']:.2f} ({A.API.spend['in']:,} in / {A.API.spend['out']:,} out tokens, {A.API.spend['calls']:,} requests)")


def games(folder, track):
    import glob
    out = {}
    for f in glob.glob(os.path.join(folder, f"{track}_s*.done.json")):
        d = jload(f, None)
        if d and not d.get("truncated"):
            out[d["seed"]] = d
    return out


def report():
    conds = [("preview, direct", "preview", [(MAIN, MODEL), (MANY, MODEL)]),
             ("raw, direct", "raw", [(MAIN, MODEL), (MANY, MODEL)]),
             ("preview, 256-token reasoning", "think", [(MAIN, MODEL)]),
             ("raw, 256-token reasoning", "think_raw", [(MAIN, MODEL)]),
             (f"preview, {THINK}-token reasoning", f"think{THINK}", [(MANY, f"{MODEL}-think{THINK}")]),
             (f"raw, {THINK}-token reasoning", f"think{THINK}_raw", [(MANY, f"{MODEL}-think{THINK}")])]
    lines, data = [], {}
    lines.append(f"{'condition':34}{'games':>6}{'mean':>8}{'median':>8}{'+-sem':>7}{'best':>7}  tiles")
    for label, track, srcs in conds:
        gs = {}
        for root, fid in srcs:
            gs.update(games(os.path.join(root, fid), track))
        data[label] = gs
        if not gs:
            lines.append(f"{label:34}{0:>6}"); continue
        sc = sorted(g["score"] for g in gs.values())
        n, mean = len(sc), sum(sc) / len(sc)
        sem = (sum((x - mean) ** 2 for x in sc) / (n - 1)) ** .5 / n ** .5 if n > 1 else 0
        tiles = dict(sorted(Counter(g["max_tile"] for g in gs.values()).items()))
        lines.append(f"{label:34}{n:>6}{mean:>8.0f}{sc[n // 2]:>8}{sem:>7.0f}{sc[-1]:>7}  {tiles}")
    lines.append("")
    lines.append("paired by seed (same starting board and tile sequence), mean score difference:")
    for a, b in ((f"preview, {THINK}-token reasoning", "preview, direct"), (f"raw, {THINK}-token reasoning", "raw, direct"),
                 ("preview, direct", "raw, direct"), (f"preview, {THINK}-token reasoning", "preview, 256-token reasoning")):
        common = sorted(set(data.get(a, {})) & set(data.get(b, {})))
        if common:
            d = [data[a][s]["score"] - data[b][s]["score"] for s in common]
            lines.append(f"  {a} minus {b}: {sum(d) / len(d):+.0f} over {len(common)} seeds ({sum(1 for x in d if x > 0)} higher, {sum(1 for x in d if x < 0)} lower)")
    lines.append("")
    lines.append("Small samples: treat a difference smaller than about 2 x sem as noise.")
    txt = "\n".join(lines)
    print(txt)
    os.makedirs(MANY, exist_ok=True)
    open(os.path.join(MANY, "digby_report.txt"), "w", encoding="utf-8").write(txt + "\n")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    if args[0] == "report":
        return report()
    if not A.KEY:
        sys.exit("set API_KEY first")
    one_phase(args[0])


if __name__ == "__main__":
    main()
