#!/usr/bin/env python3
"""Benchmark a hosted model behind an OpenAI-compatible /chat/completions API (no llama.cpp, no download).

usage:  python api_run.py <model-id> [--probe]        (model ids come from manifests/api.json)
        --probe  makes 2 tiny requests, shows what the API supports and what the full benchmark will roughly cost, then exits

Settings come from environment variables so that no secret or personal value lives in a file:
  API_KEY        required. Your key (never written to results or logs).
  API_BASE_URL   default taken from the manifest entry ("api_base"), e.g. https://api.example.com/v1
  API_DELAY      seconds to wait between requests (default 1.5). Raise it if you hit rate limits.
  API_PRICE_IN / API_PRICE_OUT   optional. USD per 1 million input / output tokens; with them a spend guard is active.
                 Without them the run continues until the API reports the credit is used up, then saves and stops (resumable).
  API_BUDGET_USD stop cleanly when this much has been spent (default 15). Safe to resume with a higher value.
  API_ANSWER_TOKENS  max tokens allowed for a direct answer (default: "answer_tokens" of the manifest entry, else 8; models that think before answering need thousands)

Differences from the local runs (be honest about them when publishing):
  * the prompt is sent as a normal chat (system + user message); there is no "Best move:" prefill because chat APIs
    cannot pre-fill, so the first generated tokens are read instead (preamble such as "**" is stepped over)
  * moves are read from the API's token log-probabilities when it returns them (same rule as locally: most probable legal
    letter); if it returns none, the first U/D/L/R in the reply text is the move
  * reasoning tracks: the model is told to think briefly, may write up to the token budget, then is asked for its final letter
"""
import json, math, os, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner                                           # noqa: E402
from runner import (SYSTEM, THINK_SYSTEM, MOVES, WORDS, is_preamble, jdump, jload, log, status)   # noqa: E402
from prompts import user_prompt                         # noqa: E402
from game2048 import Game                               # noqa: E402

def _find_manifest():
    for p in (os.environ.get("G2048_MANIFEST"), os.path.join(HERE, "api.json"),
              os.path.join(getattr(runner, "ROOT", HERE), "manifests", "api.json")):
        if p and os.path.exists(p):
            return p
    sys.exit("api.json not found next to api_run.py (or in manifests/)")


MANIFEST = _find_manifest()
KEY = os.environ.get("API_KEY", "")
DELAY = float(os.environ.get("API_DELAY", 1.5))
PRICE_IN = os.environ.get("API_PRICE_IN")
PRICE_OUT = os.environ.get("API_PRICE_OUT")
BUDGET = float(os.environ.get("API_BUDGET_USD", 15))
ANSWER_TOKENS = int(os.environ.get("API_ANSWER_TOKENS", 0)) or 8     # per model: "answer_tokens" in the manifest entry


class BudgetExceeded(Exception):
    pass


class OutOfCredit(Exception):
    pass


CREDIT_WORDS = ("credit", "quota", "balance", "insufficient", "billing", "payment", "exceeded your")


class Api:
    def __init__(self, m, mdir):
        self.model = m["api_model"]
        self.url = (os.environ.get("API_BASE_URL") or m["api_base"]).rstrip("/") + "/chat/completions"
        self.logprobs = True                           # switched off automatically if the API refuses them
        self.drop = set()                              # sampling parameters the API refuses
        self.spend_path = os.path.join(mdir, "spend.json")
        self.spend = jload(self.spend_path, {"in": 0, "out": 0, "calls": 0, "usd": 0.0}) or {"in": 0, "out": 0, "calls": 0, "usd": 0.0}
        self.last = 0.0

    def cost(self):
        return self.spend["usd"] if PRICE_IN and PRICE_OUT else None

    def call(self, messages, max_tokens, temperature=0.0, top_p=None, want_logprobs=True):
        if PRICE_IN and PRICE_OUT and self.spend["usd"] >= BUDGET:
            raise BudgetExceeded(f"spent ${self.spend['usd']:.2f} of the ${BUDGET:.2f} budget")
        for attempt in range(40):
            wait = DELAY - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)                       # be gentle: the provider rate-limits
            body = {"model": self.model, "messages": messages, "max_tokens": max_tokens}
            if "temperature" not in self.drop:
                body["temperature"] = temperature
            if top_p is not None and "top_p" not in self.drop:
                body["top_p"] = top_p
            if want_logprobs and self.logprobs:
                body.update(logprobs=True, top_logprobs=20)
            req = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers={
                "Authorization": "Bearer " + KEY, "Content-Type": "application/json", "User-Agent": "g2048-bench"})
            self.last = time.time()
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
                    out = json.load(r)
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf-8", "replace")[:500]
                if e.code == 402 or (e.code in (403, 429) and any(w in text.lower() for w in CREDIT_WORDS)
                                     and not any(w in text.lower() for w in ("rate limit", "too many requests", "per minute", "per second"))):
                    raise OutOfCredit(f"HTTP {e.code}: {text[:200]}")
                if e.code in (429, 500, 502, 503, 504, 520, 521, 522, 523, 524, 529):       # 52x = gateway/origin hiccups
                    ra = e.headers.get("Retry-After")
                    pause = float(ra) if ra and ra.replace(".", "").isdigit() else min(5 * 2 ** attempt, 120)
                    log(f"  API {e.code}, waiting {pause:.0f} s (attempt {attempt + 1})")
                    time.sleep(pause)
                    continue
                if e.code == 400:
                    low = text.lower()
                    if "logprob" in low and self.logprobs:
                        log("  API refuses logprobs; reading the reply text instead"); self.logprobs = False; continue
                    for k in ("temperature", "top_p"):
                        if k in low and k not in self.drop:
                            log(f"  API refuses {k}; dropping it"); self.drop.add(k); break
                    else:
                        raise RuntimeError(f"HTTP 400: {text}")
                    continue
                if e.code in (401, 403):
                    raise SystemExit(f"HTTP {e.code}: the API rejected the key ({text[:120]})")
                raise RuntimeError(f"HTTP {e.code}: {text}")
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                log(f"  network problem ({e}); retrying in 20 s")
                time.sleep(20)
                continue
            u = out.get("usage") or {}
            pi, po = u.get("prompt_tokens", 0), u.get("completion_tokens", 0)
            self.spend["in"] += pi; self.spend["out"] += po; self.spend["calls"] += 1
            if PRICE_IN and PRICE_OUT:
                self.spend["usd"] += pi * float(PRICE_IN) / 1e6 + po * float(PRICE_OUT) / 1e6
            if self.spend["calls"] % 10 == 0:
                jdump(self.spend, self.spend_path)
            return out
        raise RuntimeError("API kept failing after 40 attempts")


API = None
EMPTY = [0]


def check(probs, out, where):
    """Stop instead of silently playing hash-picked moves when the model's answer cannot be read."""
    if sum(probs.values()) > 0:
        EMPTY[0] = 0
        return
    EMPTY[0] += 1
    if EMPTY[0] >= 6:
        ch = (out.get("choices") or [{}])[0]
        raise RuntimeError(f"no readable move in {EMPTY[0]} answers in a row ({where}). finish_reason={ch.get('finish_reason')}, "
                           f"tokens used={(out.get('usage') or {}).get('completion_tokens')}. If the model thinks before answering, "
                           "raise API_ANSWER_TOKENS (see the probe) and delete this model's results folder before running again.")


def letter_of(tok):
    t = tok.replace("▁", " ").replace("Ġ", " ").strip().strip("*`\"'.:").upper()
    return WORDS.get(t, t)


def read_answer(out):
    """-> probs, top token, prefix tokens, used_logprobs. Move = most probable legal letter at the first non-preamble token."""
    ch = (out.get("choices") or [{}])[0]
    text = (ch.get("message") or {}).get("content") or ""
    probs = {k: 0.0 for k in MOVES}
    content = ((ch.get("logprobs") or {}).get("content")) or []
    if content:
        prefix = []
        for i, pos in enumerate(content):
            if i < 4 and is_preamble(pos.get("token")):
                prefix.append(pos.get("token"))
                continue
            cands = list(pos.get("top_logprobs") or [])
            if not any(c.get("token") == pos.get("token") for c in cands):
                cands.append({"token": pos.get("token"), "logprob": pos.get("logprob", -99)})
            for c in cands:
                t = letter_of(c.get("token", ""))
                if t in probs:
                    probs[t] += math.exp(c["logprob"])
            return probs, pos.get("token"), prefix, True
    m = re.search(r"\b(UP|DOWN|LEFT|RIGHT|[UDLR])\b", text.upper())      # no logprobs: take the first letter written
    if m:
        probs[WORDS.get(m.group(1), m.group(1))] = 1.0
    return probs, (m.group(1) if m else text[:12] or None), [], False


def render(m, user):
    return json.dumps({"system": SYSTEM, "user": user})


def answer_call(messages):
    """Ask for one letter. A model that thinks first may run out of tokens: retry with 4x then 16x the limit before giving up."""
    limit = ANSWER_TOKENS
    for _ in range(3):
        out = API.call(messages, limit)
        ch = (out.get("choices") or [{}])[0]
        if (ch.get("message") or {}).get("content") or ch.get("finish_reason") != "length" or limit >= 32768:
            return out
        limit *= 4
    return out


def ask_letter(prompt, nprobs):
    p = json.loads(prompt)
    out = answer_call([{"role": "system", "content": p["system"]}, {"role": "user", "content": p["user"]}])
    probs, top, prefix, lp = read_answer(out)
    check(probs, out, "direct answer")
    u = out.get("usage") or {}
    return probs, top, {"prompt_n": u.get("prompt_tokens"), "prompt_ms": None, "cache_n": None}, prefix


def ask_think(m, cfg, board, obs, budget, seed):
    user = user_prompt(board, obs).replace("Best move? One letter.", "Which move is best? Think, then answer with one letter.")
    msgs = [{"role": "system", "content": THINK_SYSTEM}, {"role": "user", "content": user}]
    t0 = time.time()
    out = API.call(msgs, budget, temperature=0.6, top_p=0.95, want_logprobs=False)
    ch = (out.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    text = msg.get("content") or msg.get("reasoning_content") or msg.get("reasoning") or ""    # some APIs return the thinking separately
    finished = ch.get("finish_reason") != "length" and bool(msg.get("content"))
    think_s = time.time() - t0
    msgs2 = msgs + [{"role": "assistant", "content": text},
                    {"role": "user", "content": "Now give your final move. One letter only: U, D, L or R."}]
    out2 = answer_call(msgs2)
    probs, top, prefix, lp = read_answer(out2)
    check(probs, out2, "final answer after thinking")
    u = out.get("usage") or {}
    info = {"think_style": "prompted-api", "think_budget": budget, "think_tokens": u.get("completion_tokens"),
            "think_finished": finished, "think_s": round(think_s, 2), "think_tps": None,
            "think_text": text if budget > 1024 or len(text) < 3000 else text[:1500] + " [...] " + text[-1500:]}
    if prefix:
        info["answer_prefix"] = prefix
    return probs, top, {"prompt_n": u.get("prompt_tokens")}, info


class NoServer:
    def mem(self):
        return None


def probe(m, mdir):
    global ANSWER_TOKENS
    ANSWER_TOKENS = int(os.environ.get("API_ANSWER_TOKENS") or m.get("answer_tokens") or 8)
    g = Game(101)
    u = user_prompt(g.board, "preview")
    t0 = time.time()
    out = API.call([{"role": "system", "content": SYSTEM}, {"role": "user", "content": u}], ANSWER_TOKENS)
    dt = time.time() - t0
    ch = out["choices"][0]
    jdump(out, os.path.join(mdir, "probe_response.json"))          # the raw reply (no key in it), to see what the API really returns
    probs, top, prefix, lp = read_answer(out)
    us = out.get("usage", {})
    print(f"reply text      : {(ch.get('message') or {}).get('content')!r}  (finish: {ch.get('finish_reason')})")
    print(f"logprobs        : {'yes, moves are read from probabilities' if lp else 'NO, moves are read from the reply text'}")
    print(f"move probs      : { {k: round(v, 3) for k, v in probs.items()} }")
    print(f"tokens          : {us.get('prompt_tokens')} in, {us.get('completion_tokens')} out, {dt:.1f} s  (answer limit {ANSWER_TOKENS})")
    extra = [k for k in (ch.get("message") or {}) if k not in ("role", "content")]
    if extra:
        print(f"extra reply fields: {extra} (the API may be returning its thinking separately)")
    details = us.get("completion_tokens_details")
    if details:
        print(f"token details   : {details}")
    if sum(probs.values()) == 0:
        print(f"\nPROBE FAILED: no readable move in the reply. The model probably thinks before answering and ran out of the {ANSWER_TOKENS}-token limit.")
        print("Try:  set API_ANSWER_TOKENS=8192   and run again. The raw reply was saved to results\\" + m["id"] + "\\probe_response.json")
        sys.exit(2)
    pi, po = us.get("prompt_tokens") or 400, us.get("completion_tokens") or 4
    games = 6 * 500                                         # 6 direct games, ~500 moves each (a rough guess)
    think = 2 * 500
    suite = 15 * 2 * 2 + 15 * 2
    ti = (games + suite) * pi + think * (pi + pi + 60) + 30 * (pi + 20)
    to = games * po + think * (po + 256) + 15 * 2 * 256 + 30 * 4096
    print(f"\nrough size of the full benchmark (assumes ~500 moves per game, so treat as +/-2x):")
    print(f"  about {ti/1e6:.1f} M input tokens, {to/1e6:.1f} M output tokens, about {games + think + 3*suite:,} requests,")
    print(f"  at {DELAY:.1f} s between requests that is at least {(games + think + 3*suite) * DELAY / 3600:.1f} h of waiting")
    if PRICE_IN and PRICE_OUT:
        print(f"  estimated cost: ${ti * float(PRICE_IN) / 1e6 + to * float(PRICE_OUT) / 1e6:.2f}   (spend guard stops at ${BUDGET:.2f})")
    else:
        print("  no prices set: running without a spend guard (it keeps going until the provider says the credit is gone, then saves and stops).")
    jdump(API.spend, API.spend_path)


def quarantine(mdir):
    """Earlier results where (nearly) every move was a fallback mean the answers were never readable: set them aside."""
    recs = []
    for f in sorted(os.listdir(mdir)) if os.path.isdir(mdir) else []:
        if f.endswith(".jsonl"):
            for line in open(os.path.join(mdir, f)):
                try:
                    recs.append(json.loads(line).get("fallback"))
                except ValueError:
                    pass
            if len(recs) >= 20:
                break
    if len(recs) >= 20 and sum(1 for r in recs if r) >= 0.95 * len(recs):
        new = mdir + "_invalid_" + time.strftime("%Y%m%d_%H%M%S")
        os.rename(mdir, new)
        os.makedirs(mdir)
        log(f"  earlier results had no readable answers; moved them to {os.path.basename(new)} and starting fresh")


def audit(mdir, max_fallback=0.01):
    """Check every finished game against its move log. The log is replayed on the seeded game:
    * summary wrong but log valid and (almost) all moves came from the model -> summary rewritten from the log
    * log invalid, or more than 1 percent of its moves were fallback (unreadable answers) -> set aside, the game is played again"""
    import glob
    from game2048 import Game
    aside = 0
    for dp in sorted(glob.glob(os.path.join(mdir, "*_s*.done.json"))):
        jp = dp[:-len(".done.json")] + ".jsonl"
        try:
            seed = int(os.path.basename(jp).rsplit("_s", 1)[1].split(".")[0])
            recs = [json.loads(l) for l in open(jp)]
            g = Game(seed)
            for r in recs:
                if r["board"] != g.board:
                    raise ValueError("log does not replay")
                g.step(r["move"])
            if not g.over and not (jload(dp, {}) or {}).get("truncated"):
                raise ValueError("log ends before the game does")
        except (OSError, ValueError, KeyError, IndexError) as e:
            recs, g, why = None, None, str(e)
        else:
            why = None
        fb = (sum(1 for r in (recs or []) if r.get("fallback")) / max(1, len(recs or [])))
        if recs is None or fb > max_fallback:
            stamp = time.strftime("%Y%m%d_%H%M%S")
            for f in (jp, dp):
                if os.path.exists(f):
                    os.rename(f, f + ".invalid_" + stamp)
            log(f"  {os.path.basename(jp)}: set aside ({why or f'{fb:.0%} of the moves were fallbacks'}); it will be played again")
            aside += 1
            continue
        old = jload(dp, {}) or {}
        new = dict(old, moves=g.moves, score=g.score, max_tile=g.max_tile, won=g.won, final_board=g.board,
                   think_s=round(sum(r.get("wall_s", 0) for r in recs), 1))
        if any(old.get(k) != new[k] for k in ("moves", "score", "max_tile", "final_board")):
            jdump(new, dp)
            log(f"  {os.path.basename(dp)}: summary did not match its log, rewritten from the log ({g.moves} moves, score {g.score})")
    return aside


def run(m, manifest):
    global API, ANSWER_TOKENS
    aside = 0
    ANSWER_TOKENS = int(os.environ.get("API_ANSWER_TOKENS") or m.get("answer_tokens") or 8)
    cfg = manifest["config"]
    mdir = os.path.join(runner.RES, m["id"])
    os.makedirs(mdir, exist_ok=True)
    if "--probe" not in sys.argv:
        quarantine(mdir)
        aside = audit(mdir)
    API = Api(m, mdir)
    if "--probe" in sys.argv:
        return probe(m, mdir)
    meta = jload(os.path.join(mdir, "meta.json"), {}) or {}
    if aside:
        meta.pop("complete", None)                    # games were set aside, so the model is no longer complete
    if meta.get("complete"):
        log(m["id"], "already complete"); return
    meta.update(id=m["id"], hf=m.get("hf", ""), name=m["name"], api={"provider": m.get("provider"), "model": m["api_model"]},
                file_info={"repo": m.get("provider", "API"), "file": m["api_model"], "bytes": None, "quant": "hosted API"},
                cpus=None, threads=None)
    srv = NoServer()
    try:
        t0 = time.time()
        o = API.call([{"role": "user", "content": "Count from 1 to 40 separated by spaces."}], 64, want_logprobs=False)
        dt = time.time() - t0
        u = o.get("usage") or {}
        meta["speed"] = {"prompt_tps": None, "gen_tps": (u.get("completion_tokens") or 0) / dt if dt else None,
                         "latency_s": round(dt, 2), "note": "end to end, includes network and queueing"}
        meta["sample_prompt"] = render(m, user_prompt(Game(1).board, "preview"))
        jdump(meta, os.path.join(mdir, "meta.json"))
        tracks = list(cfg["tracks"].items())
        direct = [t for t in tracks if not t[1].get("think_tokens")]
        thinking = [t for t in tracks if t[1].get("think_tokens")]
        for track, tc in direct + [("suite", None)] + thinking:
            if track == "suite":
                runner.run_suite(m, cfg, mdir, time.time() + 1e9)
                continue
            for i in range(tc["games"]):
                runner.play_game(m, cfg, srv, mdir, track, tc["first_seed"] + i, time.time() + 1e9)
                jdump(API.spend, API.spend_path)
        if cfg.get("long"):
            runner.run_suite(m, dict(cfg, suite=cfg["long"]), mdir, time.time() + 1e9)
        meta["complete"] = True
        meta.pop("error", None)
    except OutOfCredit as e:
        meta["error"] = "out of credit: " + str(e)
        log("STOPPED: the API says the credit is used up (" + str(e)[:160] + "). Progress is saved; run again after topping up to resume.")
    except BudgetExceeded as e:
        meta["error"] = "stopped by the spend guard: " + str(e)
        log("STOPPED:", meta["error"], "- raise API_BUDGET_USD and run again to resume")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"[:2000]
        log("FAILED:", meta["error"])
    finally:
        meta["spend"] = API.spend
        jdump(API.spend, API.spend_path)
        jdump(meta, os.path.join(mdir, "meta.json"))
        if API.cost() is not None:
            log(f"  spent ${API.cost():.2f} ({API.spend['in']:,} in / {API.spend['out']:,} out tokens, {API.spend['calls']:,} requests)")


def main():
    if not KEY:
        sys.exit("set API_KEY first (see api/README.md)")
    ids = [a for a in sys.argv[1:] if not a.startswith("--")]
    manifest = json.load(open(MANIFEST))
    models = [m for m in manifest["models"] if m["id"] in ids]
    if not models:
        sys.exit("choose a model id from: " + ", ".join(m["id"] for m in manifest["models"]))
    runner.ask_letter, runner.ask_think, runner.render = ask_letter, ask_think, render
    runner.temps = lambda: None
    runner.status = lambda **kw: print("  " + " ".join(f"{k}={v}" for k, v in kw.items() if k in ("track", "seed", "move", "score", "max_tile", "position", "obs", "mode")), flush=True)
    os.makedirs(runner.RES, exist_ok=True)
    for m in models:
        run(m, manifest)


if __name__ == "__main__":
    main()
