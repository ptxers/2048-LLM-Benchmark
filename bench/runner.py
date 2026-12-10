#!/usr/bin/env python3
"""Resumable on-board benchmark runner (stdlib only).

  python3 runner.py models.json        # run every model in the manifest, in order

For each model: resolve a GGUF on Hugging Face -> download -> start llama-server -> speed test ->
play seeded 2048 games on each track -> stop server -> delete the downloaded file.
Every move is appended to results/<id>/<track>_s<seed>.jsonl, so a reset loses at most one move.
Config is re-read before each model and each game, so budgets can be changed while running.
"""
import json, math, os, re, signal, subprocess, sys, threading, time, urllib.request, urllib.error, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                 # repository root: relative "server" paths in a manifest are resolved from here
sys.path.insert(0, HERE)
from game2048 import Game, legal_moves, MOVES
from prompts import SYSTEM, user_prompt

RES = os.path.join(HERE, "results")
MODELS = os.path.join(HERE, "models")
PORT = 8199
URL = f"http://127.0.0.1:{PORT}"
UA = {"User-Agent": "g2048-bench"}


def server_path(m, cfg):
    """Path of the llama-server binary for a model (manifest paths may be relative to the repository root)."""
    p = os.path.expanduser(m.get("server") or cfg["server"])
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(ROOT, p))


def log(*a):
    print(time.strftime("%F %T"), *a, flush=True)


def jdump(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)


def jload(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def http_json(url, data=None, timeout=60):
    req = urllib.request.Request(url, headers=dict(UA, **({"Content-Type": "application/json"} if data is not None else {})),
                                 data=None if data is None else json.dumps(data).encode())
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def status(**kw):
    kw["time"] = time.time()
    jdump(kw, os.path.join(HERE, "status.json"))


def temps():
    out = []
    for i in range(8):
        try:
            out.append(int(open(f"/sys/class/thermal/thermal_zone{i}/temp").read()) / 1000)
        except OSError:
            pass
    return max(out) if out else None


# ---------------------------------------------------------------- model resolution / download
def repo_files(repo):
    return [f for f in http_json(f"https://huggingface.co/api/models/{repo}/tree/main?recursive=true") if f.get("type") == "file"]


def pick_file(files, quants, max_gb):
    cands = [f for f in files if f["path"].endswith(".gguf")
             and not re.search(r"mmproj|mtp|draft|dflash|imatrix|-of-\d", f["path"], re.I)]
    for q in quants:
        hit = [f for f in cands if re.search(r"(^|[-._])" + re.escape(q) + r"\.gguf$", f["path"], re.I)
               and f["size"] <= max_gb * 1e9]
        if hit:
            return min(hit, key=lambda f: f["size"]), q
    return None, None


def resolve(m, cfg):
    quants = m.get("quants") or cfg["quants"]
    max_gb = m.get("max_gb", cfg["max_gb"])
    repos = list(m.get("gguf_repos", []))
    searched = False
    tried = []
    while True:
        for repo in repos:
            if repo in tried:
                continue
            tried.append(repo)
            try:
                f, q = pick_file(repo_files(repo), quants, max_gb)
            except Exception as e:
                log("  repo", repo, "unavailable:", e)
                continue
            if f:
                return {"repo": repo, "file": f["path"], "bytes": f["size"], "quant": q,
                        "sha256": (f.get("lfs") or {}).get("oid")}
        if searched:
            raise RuntimeError(f"no GGUF within {max_gb} GB in {tried}")
        searched = True
        base = m["hf"]
        try:
            found = http_json(f"https://huggingface.co/api/models?filter=base_model:quantized:{base}&sort=downloads&limit=60")
        except Exception as e:
            log("  search failed", e)
            found = []
        ids = [x["id"] for x in found if "gguf" in x["id"].lower()]
        pref = ["unsloth", "bartowski", "lmstudio-community", "mradermacher"]
        ids.sort(key=lambda i: pref.index(i.split("/")[0]) if i.split("/")[0] in pref else len(pref))
        log("  community GGUF repos:", ids[:8])
        repos = ids[:8]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def download(info):
    os.makedirs(MODELS, exist_ok=True)
    dest = os.path.join(MODELS, info["repo"].replace("/", "__") + "__" + os.path.basename(info["file"]))
    if os.path.exists(dest) and os.path.getsize(dest) == info["bytes"]:
        return dest, 0.0
    st = os.statvfs(MODELS)
    free = st.f_bavail * st.f_frsize
    have = os.path.getsize(dest + ".part") if os.path.exists(dest + ".part") else 0
    if info["bytes"] - have > free - 1.5e9:
        raise RuntimeError(f"not enough disk: need {info['bytes']/1e9:.1f} GB, free {free/1e9:.1f} GB")
    url = f"https://huggingface.co/{info['repo']}/resolve/main/{info['file']}"
    t0 = time.time()
    for attempt in range(30):
        rc = subprocess.call(["taskset", "-c", "0-3", "curl", "-sS", "-L", "--fail", "-C", "-", "--retry", "5", "--speed-limit", "10000",
                              "--speed-time", "120", "-o", dest + ".part", url])
        if os.path.exists(dest + ".part") and os.path.getsize(dest + ".part") == info["bytes"]:
            break
        log("  download retry", attempt, "curl rc", rc)
        time.sleep(15)
    if os.path.getsize(dest + ".part") != info["bytes"]:
        raise RuntimeError("download incomplete")
    if info.get("sha256") and sha256(dest + ".part") != info["sha256"]:
        os.remove(dest + ".part")
        raise RuntimeError("sha256 mismatch")
    os.replace(dest + ".part", dest)
    return dest, time.time() - t0


_prefetch = None


def prefetch_next(current, manifest):
    """Fetch the following model in the background (curl runs on the little cores, away from llama-server)."""
    global _prefetch
    ids = [x["id"] for x in manifest["models"]]
    for m in manifest["models"][ids.index(current) + 1:]:
        meta = jload(os.path.join(RES, m["id"], "meta.json"), {}) or {}
        if m.get("skip") or meta.get("complete") or not os.path.exists(server_path(m, manifest["config"])):
            continue

        def work(m=m):
            try:
                info = meta.get("file_info") or resolve(m, manifest["config"])
                _, secs = download(info)
                log("  prefetched", m["id"], f"in {secs:.0f}s")
            except Exception as e:
                log("  prefetch failed", m["id"], e)

        _prefetch = threading.Thread(target=work, daemon=True)
        _prefetch.start()
        return


# ---------------------------------------------------------------- llama-server
class Server:
    def __init__(self, path, m, cfg, logpath):
        binary = server_path(m, cfg)
        cmd = ["taskset", "-c", cfg["cpus"], binary, "-m", path, "--host", "127.0.0.1", "--port", str(PORT),
               "-t", str(cfg["threads"]), "-tb", str(cfg["threads"]), "-c", str(m.get("ctx", cfg["ctx"])),
               "-np", "1", "--jinja", "--no-warmup"] + m.get("server_args", [])
        env = dict(os.environ, LD_LIBRARY_PATH=os.path.dirname(binary))
        # the server's host-memory prompt cache grows into swap on a 4 GB board over long runs; turn it down
        try:
            h = subprocess.run([binary, "--help"], capture_output=True, text=True, timeout=30, env=env)
            helptext = h.stdout + h.stderr
        except Exception:
            helptext = ""
        for flag, val in (("--cache-ram", "0"), ("--ctx-checkpoints", "2")):
            if flag in helptext and flag not in cmd:
                cmd += [flag, val]
        self.cmd = " ".join(cmd)
        log("  start:", self.cmd)
        self.log = open(logpath, "ab")
        t0 = time.time()
        self.p = subprocess.Popen(cmd, stdout=self.log, stderr=subprocess.STDOUT, env=env)
        while True:
            if self.p.poll() is not None:
                tail = open(logpath, "rb").read()[-1500:].decode("utf-8", "replace")
                raise RuntimeError(f"llama-server exited {self.p.returncode}: {tail}")
            try:
                if http_json(URL + "/health", timeout=5).get("status") == "ok":
                    break
            except Exception:
                pass
            if time.time() - t0 > 900:
                self.stop()
                raise RuntimeError("server load timed out")
            time.sleep(2)
        self.load_s = time.time() - t0

    def mem(self):
        d = {}
        try:
            for line in open(f"/proc/{self.p.pid}/status"):
                k, _, v = line.partition(":")
                if k in ("VmHWM", "VmRSS", "RssAnon", "RssFile", "VmSwap"):
                    d[k] = int(v.split()[0]) / 1024
        except OSError:
            pass
        return d

    def stop(self):
        if self.p.poll() is None:
            self.p.send_signal(signal.SIGINT)
            try:
                self.p.wait(30)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()
        self.log.close()


def render(m, user):
    """Chat-template the observation and leave the model one token from naming its move."""
    kwargs = {"enable_thinking": False}
    kwargs.update(m.get("template_kwargs", {}))
    if not m.get("no_template"):
        for msgs in ([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                     [{"role": "user", "content": SYSTEM + "\n\n" + user}]):
            try:
                p = http_json(URL + "/apply-template", {"messages": msgs, "chat_template_kwargs": kwargs})["prompt"]
            except urllib.error.HTTPError:
                continue
            if SYSTEM[:40] not in p:       # template silently dropped the system turn
                continue
            tail = p.rstrip()
            if tail.endswith("<think>"):
                p = tail + "\n\n</think>\n\n"
            return p + m.get("prefill", "Best move:")
    return SYSTEM + "\n\n" + user + "\nBest move:"


def ask(prompt, nprobs):
    r = http_json(URL + "/completion", {"prompt": prompt, "n_predict": 1, "temperature": 0, "n_probs": nprobs,
                                        "post_sampling_probs": False, "cache_prompt": True}, timeout=1800)
    first = (r.get("completion_probabilities") or [{}])[0]
    top = first.get("top_logprobs") or first.get("probs") or []
    probs = {k: 0.0 for k in MOVES}
    best_any = None
    for e in top:
        tok = e.get("token", e.get("tok_str", ""))
        p = math.exp(e["logprob"]) if "logprob" in e else e.get("prob", 0.0)
        if best_any is None:
            best_any = tok
        t = tok.replace("▁", " ").replace("Ġ", " ").strip().strip("*`\"'").upper()
        t = WORDS.get(t, t)
        if t in probs:
            probs[t] += p
    return probs, best_any, r.get("timings", {})


WORDS = {"UP": "U", "DOWN": "D", "LEFT": "L", "RIGHT": "R"}
FILLER = {"MOVE", "THE", "BEST", "ANSWER", "IS"}


def is_preamble(tok):
    """Formatting ("**", newline, ":") or a filler word that comes before the model names its move."""
    core = "".join(c for c in (tok or "").replace("▁", " ").replace("Ġ", " ") if c.isalnum()).upper()
    return bool(tok) and (not core or core in FILLER)


def ask_letter(prompt, nprobs):
    """Read the move where the model actually writes it: step past any preamble first (up to 4 tokens)."""
    probs, top, tm = ask(prompt, nprobs)
    prefix = []
    while len(prefix) < 4 and is_preamble(top):
        prefix.append(top)
        probs, top, _ = ask(prompt + "".join(prefix), nprobs)
    return probs, top, tm, prefix


def choose(probs, legal, rng_key):
    scored = [(probs[m], m) for m in legal]
    best = max(scored)
    if best[0] > 0:
        return best[1], False
    h = int(hashlib.md5(rng_key.encode()).hexdigest(), 16)       # reproducible fallback
    return legal[h % len(legal)], True


THINK_SYSTEM = SYSTEM.replace("Reply with one letter only.", "Think about the options briefly, then give your move as one letter.")


def think_render(m, user):
    """Prompt with reasoning switched on. Returns (prompt, closing tag or None, style)."""
    user = user.replace("Best move? One letter.", "Which move is best? Think, then answer with one letter.")
    t = m.get("think", {})
    try:
        template = http_json(URL + "/props").get("chat_template", "")
    except Exception:
        template = ""
    effort = "minimal" if ("'minimal'" in template or '"minimal"' in template) else "low"   # lowest on offer
    kwargs = {"enable_thinking": True, "reasoning_effort": effort}
    kwargs.update(t.get("kwargs", {}))
    p = None
    if not m.get("no_template"):
        for msgs in ([{"role": "system", "content": THINK_SYSTEM}, {"role": "user", "content": user}],
                     [{"role": "user", "content": THINK_SYSTEM + "\n\n" + user}]):
            try:
                q = http_json(URL + "/apply-template", {"messages": msgs, "chat_template_kwargs": kwargs})["prompt"]
            except urllib.error.HTTPError:
                continue
            if THINK_SYSTEM[:40] in q:
                p = q
                break
    if p is None:
        p = THINK_SYSTEM + "\n\n" + user + "\n"
    tail = p.rstrip()
    if t.get("open"):
        if not tail.endswith(t["open"].strip()):
            p += t["open"]
        return p, t.get("close", "</think>"), "native"
    if tail.endswith("<think>"):
        return p, "</think>", "native"
    if "<|think|>" in p or "<|channel>" in template:
        return p, "<channel|>", "native"
    if "<think>" in template and not tail.endswith("</think>"):
        return p, "</think>", "native"
    return p + "Let me compare the moves.\n", None, "prompted"


def ask_think(m, cfg, board, obs, budget, seed):
    prompt, close, style = think_render(m, user_prompt(board, obs))
    t0 = time.time()
    r = http_json(URL + "/completion", {"prompt": prompt, "n_predict": budget, "temperature": 0.6, "top_p": 0.95,
                                        "seed": seed, "cache_prompt": True, "stop": [close] if close else []}, timeout=4 * 3600)
    gen_s = time.time() - t0
    text = r.get("content", "")
    finished = r.get("stop_type") in ("eos", "word") or bool(r.get("stopped_eos") or r.get("stopped_word"))
    final = prompt + text + ("\n" + close if close else "") + "\n\nBest move:"
    probs, top, tm, prefix = ask_letter(final, cfg["n_probs"])
    tg = r.get("timings", {})
    info = {"think_style": style, "think_budget": budget, "think_tokens": r.get("tokens_predicted", tg.get("predicted_n")),
            "think_finished": finished, "think_s": round(gen_s, 2), "think_tps": tg.get("predicted_per_second"),
            "think_text": text if budget > 1024 or len(text) < 3000 else text[:1500] + " [...] " + text[-1500:]}
    if prefix:
        info["answer_prefix"] = prefix
    return probs, top, tm, info


def run_suite(m, cfg, mdir, deadline):
    """Fixed positions, each answered directly and with each thinking budget (paired, resumable)."""
    positions = jload(os.path.join(HERE, "positions.json"))
    path = os.path.join(mdir, "suite.jsonl")
    done = set()
    if os.path.exists(path):
        for line in open(path):
            try:
                r = json.loads(line)
                done.add((r["pos"], r["obs"], r["mode"]))
            except (ValueError, KeyError):
                pass
    with open(path, "a") as f:
        for pos in positions:
            if time.time() > deadline:
                break
            for obs, (mode, budget) in [(o, mb) for o in cfg["suite"]["obs"] for mb in cfg["suite"]["budgets"].items()]:
                if (pos["id"], obs, mode) in done:
                    continue
                board, legal = pos["board"], legal_moves(pos["board"])
                t0 = time.time()
                if budget:
                    probs, top, tm, info = ask_think(m, cfg, board, obs, budget, 1000 + pos["id"])
                else:
                    probs, top, tm, prefix = ask_letter(render(m, user_prompt(board, obs)), cfg["n_probs"])
                    info = {"answer_prefix": prefix} if prefix else {}
                move, fallback = choose(probs, legal, f"suite:{pos['id']}")
                rec = dict(info, pos=pos["id"], stage=pos["stage"], obs=obs, mode=mode, board=board, move=move, legal="".join(legal),
                           probs={k: round(v, 6) for k, v in probs.items()}, top_token=top, fallback=fallback,
                           wall_s=round(time.time() - t0, 2))
                f.write(json.dumps(rec) + "\n")
                f.flush()
                status(model=m["id"], track="suite", position=pos["id"], obs=obs, mode=mode, wall_s=rec["wall_s"], temp=temps())


# ---------------------------------------------------------------- play
def play_game(m, cfg, srv, mdir, track, seed, deadline):
    tc = cfg["tracks"][track]
    obs, budget = tc.get("obs", track), tc.get("think_tokens", 0)
    path = os.path.join(mdir, f"{track}_s{seed}.jsonl")
    donepath = path[:-6] + ".done.json"
    if os.path.exists(donepath):
        return jload(donepath)
    g = Game(seed)
    history = []
    if os.path.exists(path):                        # resume by replaying recorded moves
        good = []
        for line in open(path):
            try:
                rec = json.loads(line)
                assert rec["board"] == g.board
                g.step(rec["move"])
            except (ValueError, AssertionError, KeyError):
                break
            good.append(line)
            history.append(rec)
        with open(path, "w") as f:
            f.writelines(good)
        log(f"  resume {track} seed {seed} at move {g.moves}")
    reason = None
    with open(path, "a") as f:
        while not g.over:
            if g.moves >= cfg["max_moves"]:
                reason = "move_cap"
                break
            if time.time() > deadline and g.moves >= cfg.get("min_moves", 0):
                reason = "time_cap"
                break
            legal = legal_moves(g.board)
            board = g.board[:]
            t0 = time.time()
            if len(legal) == 1 and cfg.get("skip_forced", False):
                probs, top, tm = {k: 0.0 for k in MOVES}, None, {}
                move, fallback, info = legal[0], False, {}
            else:
                if budget:
                    probs, top, tm, info = ask_think(m, cfg, board, obs, budget, seed * 10000 + g.moves)
                else:
                    probs, top, tm, prefix = ask_letter(render(m, user_prompt(board, obs)), cfg["n_probs"])
                    info = {"answer_prefix": prefix} if prefix else {}
                move, fallback = choose(probs, legal, f"{seed}:{g.moves}")
            wall = time.time() - t0
            pts = g.step(move)
            rec = {"n": g.moves, "board": board, "move": move, "legal": "".join(legal), "pts": pts, "score": g.score,
                   "probs": {k: round(v, 6) for k, v in probs.items()}, "top_token": top, "fallback": fallback,
                   "wall_s": round(wall, 3), "prompt_n": tm.get("prompt_n"), "prompt_ms": tm.get("prompt_ms"),
                   "cache_n": tm.get("cache_n")}
            rec.update(info)
            if g.moves % 10 == 0:
                rec["temp_c"] = temps()
            f.write(json.dumps(rec) + "\n")
            f.flush()
            history.append(rec)
            if g.moves % 5 == 0 or budget:
                status(model=m["id"], track=track, seed=seed, move=g.moves, score=g.score, max_tile=g.max_tile,
                       s_per_move=round(sum(h["wall_s"] for h in history[-20:]) / len(history[-20:]), 2), temp=temps(),
                       mem=srv.mem())
    summary = {"model": m["id"], "track": track, "seed": seed, "moves": g.moves, "score": g.score,
               "max_tile": g.max_tile, "won": g.won, "truncated": reason, "final_board": g.board,
               "think_s": round(sum(h["wall_s"] for h in history), 1)}
    jdump(summary, donepath)
    log(f"  {m['id']} {track} seed {seed}: {g.moves} moves, score {g.score}, max {g.max_tile}"
        + (f" ({reason})" if reason else ""))
    return summary


def speed_test(m):
    """Fixed prompt: uncached prompt-processing speed and 48-token generation speed."""
    text = ("The quick brown fox jumps over the lazy dog. " * 24).strip()
    r = http_json(URL + "/completion", {"prompt": text, "n_predict": 48, "temperature": 0, "ignore_eos": True,
                                        "cache_prompt": False}, timeout=1800)
    t = r.get("timings", {})
    return {"prompt_tps": t.get("prompt_per_second"), "gen_tps": t.get("predicted_per_second"),
            "prompt_n": t.get("prompt_n"), "gen_n": t.get("predicted_n")}


def run_model(m, manifest):
    cfg = manifest["config"]
    mdir = os.path.join(RES, m["id"])
    os.makedirs(mdir, exist_ok=True)
    meta = jload(os.path.join(mdir, "meta.json"), {}) or {}
    if meta.get("complete"):
        return
    meta.update(id=m["id"], hf=m["hf"], name=m["name"])
    if m.get("skip"):
        meta.update(error=m["skip"], complete=True)
        jdump(meta, os.path.join(mdir, "meta.json"))
        return
    srv = path = None
    try:
        binary = server_path(m, cfg)
        if not os.path.exists(binary):
            raise RuntimeError("llama.cpp build not ready: " + binary)
        if _prefetch and _prefetch.is_alive():
            status(model=m["id"], stage="waiting for prefetch")
            _prefetch.join()
        status(model=m["id"], stage="resolve")
        info = meta.get("file_info") or resolve(m, cfg)
        meta["file_info"] = info
        jdump(meta, os.path.join(mdir, "meta.json"))
        log(m["id"], "->", info["repo"], info["file"], f"{info['bytes']/1e9:.2f} GB")
        status(model=m["id"], stage="download", bytes=info["bytes"])
        path, secs = download(info)
        if secs:
            meta["download_s"] = round(secs)
        status(model=m["id"], stage="load")
        srv = Server(path, m, cfg, os.path.join(mdir, "server.log"))
        meta.update(load_s=round(srv.load_s, 1), server_cmd=srv.cmd, threads=cfg["threads"], cpus=cfg["cpus"])
        meta["speed"] = speed_test(m)
        meta["sample_prompt"] = render(m, user_prompt(Game(1).board, "preview"))
        try:
            meta["props"] = {k: v for k, v in http_json(URL + "/props").items() if k in ("build_info", "model_path")}
        except Exception:
            pass
        jdump(meta, os.path.join(mdir, "meta.json"))
        log("  speed", meta["speed"])
        prefetch_next(m["id"], manifest)
        tracks = list(cfg["tracks"].items())
        direct = [t for t in tracks if not t[1].get("think_tokens")]
        thinking = [t for t in tracks if t[1].get("think_tokens")]
        for track, tc in direct + [("suite", None)] + thinking:
            if track == "suite":
                cfg = jload(sys.argv[1])["config"]
                if "suite" in cfg:
                    spent = meta.get("spent_suite", 0)
                    t_track = time.time()
                    meta["think_prompt"], meta["think_close"], meta["think_style"] = think_render(m, user_prompt(Game(1).board, "preview"))
                    try:
                        template = http_json(URL + "/props").get("chat_template", "")
                    except Exception:
                        template = ""
                    meta["effort_param"] = ("reasoning_effort" in template)
                    jdump(meta, os.path.join(mdir, "meta.json"))
                    run_suite(m, cfg, mdir, t_track + cfg["suite"]["budget_s"] - spent)
                    meta["spent_suite"] = spent + time.time() - t_track
                    meta["mem_mb"] = srv.mem()
                    jdump(meta, os.path.join(mdir, "meta.json"))
                continue
            spent_before = meta.get("spent_" + track, 0)
            t_track = time.time()
            for i in range(tc["games"]):
                cfg = jload(sys.argv[1])["config"]
                tc = cfg["tracks"][track]
                seed = tc["first_seed"] + i
                used = spent_before + time.time() - t_track
                left = tc["budget_s"] - used
                if left <= 0 and i >= tc["min_games"]:
                    break
                # share what is left between the games still required, so early games cannot starve later ones
                share = max(left / max(1, tc["min_games"] - i), tc["min_game_s"])
                play_game(m, cfg, srv, mdir, track, seed, time.time() + share)
                meta["spent_" + track] = spent_before + time.time() - t_track
                meta["mem_mb"] = srv.mem()
                jdump(meta, os.path.join(mdir, "meta.json"))
        # last: the position suite again with a far larger thinking budget, on a server with a longer context
        long = jload(sys.argv[1])["config"].get("long")
        if long and meta.get("attempts", 0) < 3:
            srv.stop()
            srv = None
            srv = Server(path, dict(m, ctx=long["ctx"]), cfg, os.path.join(mdir, "server.log"))
            run_suite(m, dict(cfg, suite=long), mdir, time.time() + long["budget_s"])
            meta["mem_mb_long"] = srv.mem()
            srv.stop()
            srv = None
        elif long:
            meta["long_skipped"] = meta.get("error")
        meta["complete"] = True
        meta.pop("error", None)
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"[:2000]
        meta["attempts"] = meta.get("attempts", 0) + 1
        log(m["id"], "FAILED:", meta["error"])
    finally:
        if srv:
            meta["mem_mb"] = srv.mem() or meta.get("mem_mb")
            srv.stop()
        jdump(meta, os.path.join(mdir, "meta.json"))
        # only files this runner downloaded live in models/; drop them once the model is finished
        if path and meta.get("complete") and not m.get("keep"):
            os.remove(path)
            log("  deleted", os.path.basename(path))


def main():
    os.makedirs(RES, exist_ok=True)
    open(os.path.join(HERE, "runner.pid"), "w").write(str(os.getpid()))
    flag = os.path.join(HERE, "ALL_DONE")
    if os.path.exists(flag):
        os.remove(flag)
    done = set()
    while True:
        manifest = jload(sys.argv[1])
        todo = [m for m in manifest["models"] if m["id"] not in done]
        if not todo:
            break
        m = todo[0]
        run_model(m, manifest)
        meta = jload(os.path.join(RES, m["id"], "meta.json"), {}) or {}
        if meta.get("complete") or meta.get("attempts", 0) >= 5:
            done.add(m["id"])               # otherwise reload the server and resume where it stopped
        else:
            log("  retrying", m["id"], "in 60 s")
            time.sleep(float(manifest["config"].get("retry_s", 60)))
    status(stage="finished")
    open(flag, "w").write(time.strftime("%F %T"))
    log("all done")


if __name__ == "__main__":
    main()
