"""Run the board's benchmark (runner.py, unchanged) on a Windows PC with an NVIDIA GPU.
usage: python desktop_run.py <model-id> [<model-id> ...] [--smoke]"""
import glob, json, os, subprocess, sys, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
# Keep every Hugging Face download beside this script, never in the user profile on C:.
# Set here (before huggingface_hub is imported) so it holds however the script is launched.
os.environ["HF_HOME"] = os.path.join(HERE, "hf_cache")
os.environ.pop("HF_HUB_CACHE", None)
os.environ.pop("HUGGINGFACE_HUB_CACHE", None)
sys.path.insert(0, HERE)
import runner
import gpupick

CARD = None                                                   # the card chosen by gpupick

MANIFEST = jm = None
# Manifest to use: set G2048_MANIFEST, otherwise manifests/windows-gpu.json at the repository root.
MANIFEST_PATH = os.environ.get("G2048_MANIFEST") or os.path.join(runner.ROOT, "manifests", "windows-gpu.json")


def smi(field):
    try:
        only = ["-i", CARD["uuid"]] if CARD else []
        out = subprocess.check_output(["nvidia-smi", *only, f"--query-gpu={field}", "--format=csv,noheader,nounits"],
                                      timeout=15)
        return float(out.decode().split()[0])
    except Exception:
        return None


class Server:
    def __init__(self, path, m, cfg, logpath):
        ctx = min(m.get("ctx", cfg["ctx"]), m.get("max_ctx", 10 ** 9))
        if m.get("backend"):
            cmd = [sys.executable, "-u", os.path.join(HERE, "hf_server.py"), "--backend", m["backend"],
                   "--port", str(runner.PORT), "--ctx", str(ctx)]
        else:
            binary = runner.server_path(m, cfg)
            cmd = [binary, "-m", path, "--host", "127.0.0.1", "--port", str(runner.PORT), "-c", str(ctx),
                   "-np", "1", "--jinja", "--no-warmup"] + m.get("server_args", [])
            h = subprocess.run([binary, "--help"], capture_output=True, text=True, timeout=60)
            helptext = h.stdout + h.stderr
            # --fit-target 1024 puts as many layers on the GPU as fit while leaving 1 GiB free; the rest use RAM
            for flag, val in (("--fit", "on"), ("--fit-target", "1024"), ("--cache-ram", "0"), ("--ctx-checkpoints", "2")):
                if flag in helptext and flag not in cmd:
                    cmd += [flag, val]
        self.cmd = subprocess.list2cmdline(cmd)
        runner.log("  start:", self.cmd)
        self.log = open(logpath, "ab")
        t0 = time.time()
        self.p = subprocess.Popen(cmd, stdout=self.log, stderr=subprocess.STDOUT)
        while True:
            if self.p.poll() is not None:
                tail = open(logpath, "rb").read()[-3000:].decode("utf-8", "replace")
                raise RuntimeError(f"model server exited {self.p.returncode}: {tail}")
            try:
                if runner.http_json(runner.URL + "/health", timeout=5).get("status") == "ok":
                    break
            except Exception:
                pass
            if time.time() - t0 > 3600:
                self.stop()
                raise RuntimeError("model load timed out")
            time.sleep(2)
        self.load_s = time.time() - t0

    def mem(self):
        v = smi("memory.used")
        return {"VRAM_MB": v} if v is not None else {}

    def stop(self):
        if self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(60)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()
        self.log.close()


def download(info):
    if info.get("backend"):                                   # PyTorch models live in the Hugging Face cache
        from huggingface_hub import snapshot_download
        import hubfix
        hubfix.apply()
        t0 = time.time()
        for repo, rev in info["repos"]:
            runner.log("  downloading", repo, "(skips files already present)")
            snapshot_download(repo, revision=rev, ignore_patterns=info.get("ignore") or ["*.gif", "*.jpeg", "*.pdf"])
        return info["repo"], time.time() - t0
    os.makedirs(runner.MODELS, exist_ok=True)
    dest = os.path.join(runner.MODELS, os.path.basename(info["file"]))
    if os.path.exists(dest) and os.path.getsize(dest) == info["bytes"]:
        return dest, 0.0
    url = f"https://huggingface.co/{info['repo']}/resolve/main/{info['file']}"
    t0, part = time.time(), dest + ".part"
    for attempt in range(30):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have >= info["bytes"]:
            break
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "g2048-bench", "Range": f"bytes={have}-"})
            with urllib.request.urlopen(req, timeout=120) as r, open(part, "ab" if r.status == 206 else "wb") as f:
                for chunk in iter(lambda: r.read(1 << 22), b""):
                    f.write(chunk)
                    print(f"\r  {f.tell() / 1e9:.2f} / {info['bytes'] / 1e9:.2f} GB", end="", flush=True)
            print()
        except Exception as e:
            runner.log("  download retry", attempt, e)
            time.sleep(10)
    if os.path.getsize(part) != info["bytes"] or (info.get("sha256") and runner.sha256(part) != info["sha256"]):
        raise RuntimeError("download incomplete or corrupt - delete the .part file and retry")
    os.replace(part, dest)
    return dest, time.time() - t0


def prepare_meta(m, cfg):
    mdir = os.path.join(runner.RES, m["id"])
    os.makedirs(mdir, exist_ok=True)
    meta = runner.jload(os.path.join(mdir, "meta.json"), {}) or {}
    if m.get("backend"):
        meta["file_info"] = {"backend": m["backend"], "repo": m["hf"], "file": "pytorch", "bytes": 0,
                             "quant": m.get("quant_label", "bnb NF4 (PyTorch)"), "repos": m["repos"],
                             "ignore": m.get("ignore")}
    if not meta.get("complete"):                              # a finished model keeps the card it really ran on
        record_card(meta, mdir)
    choice = os.path.join(mdir, "variant.json")
    if os.path.exists(choice):
        meta["reconstruction"] = runner.jload(choice, {})
    runner.jdump(meta, os.path.join(mdir, "meta.json"))


def record_card(meta, mdir):
    """Note which card produced which lines, so resuming on another card is never mislabelled."""
    now = f"{CARD['name']}, {CARD['memory']}, {CARD['driver']}"
    done = {}
    for path in glob.glob(os.path.join(mdir, "*.jsonl")):
        with open(path, "rb") as f:
            done[os.path.basename(path)] = sum(1 for _ in f)
    before = (meta.get("hardware") or {}).get("gpu")
    history = meta.get("gpu_history") or ([{"gpu": before, "lines_before": {}}] if before else [])
    if not done:                                              # no moves saved yet, so earlier cards do not matter
        history = []
    if not history or history[-1]["gpu"] != now:
        history.append({"gpu": now, "time": time.strftime("%F %T"), "lines_before": done})
    meta["gpu_history"] = history
    meta["hardware"] = {"gpu": " then ".join(h["gpu"] for h in history)}


def keep_awake():
    """Stop Windows from sleeping while this window is running. Changes no power settings."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def heartbeat(every=300):
    """A line every few minutes, because a single thinking move can take that long and prints nothing."""
    while True:
        time.sleep(every)
        try:
            st = runner.jload(os.path.join(runner.HERE, "status.json"), {}) or {}
            files = glob.glob(os.path.join(runner.RES, str(st.get("model")), "*"))
            idle = (time.time() - max(os.path.getmtime(f) for f in files)) / 60 if files else 0
            temp, util, used = smi("temperature.gpu"), smi("utilization.gpu"), smi("memory.used")
            where = " ".join(f"{k} {st[k]}" for k in ("track", "obs", "mode", "move", "position", "stage") if k in st)
            runner.log(f"  still running: {st.get('model')} {where} | GPU {temp} C, {util}% busy, {used} MB"
                       f" | last file write {idle:.0f} min ago")
            if idle > 30 and (util or 0) < 5:
                runner.log("  WARNING: no output for 30 minutes and the GPU is idle. It may be stuck:"
                           " close this window and run the same .bat again, it resumes.")
            if temp and temp >= 85:
                runner.log("  WARNING: GPU is very hot. A Tesla M40 has no fan of its own, check its airflow.")
        except Exception as e:                                # the heartbeat must never stop the benchmark
            print("  (heartbeat skipped:", e, ")", flush=True)


def forget_failures(m):
    """Failures from earlier launches must not count: after three, runner.py skips the long 4096-token test."""
    path = os.path.join(runner.RES, m["id"], "meta.json")
    meta = runner.jload(path, {}) or {}
    if not meta.get("complete") and (meta.get("attempts") or meta.get("error")):
        meta.pop("error", None)
        meta["attempts"] = 0
        runner.jdump(meta, path)


def smoke(m, cfg):
    """Load the model and make a handful of moves, to catch problems before a long run."""
    if not meta_file(m).get("file_info"):
        info = runner.resolve(m, cfg)
        mp = os.path.join(runner.RES, m["id"], "meta.json")
        meta = runner.jload(mp, {}) or {}
        meta["file_info"] = info
        runner.jdump(meta, mp)
    path, _ = download(meta_file(m)["file_info"])
    srv = Server(path, m, cfg, os.path.join(runner.RES, m["id"], "smoke.log"))
    try:
        print("speed:", runner.speed_test(m), flush=True)
        board = json.load(open(os.path.join(HERE, "positions.json")))[0]["board"]
        prompt = runner.render(m, runner.user_prompt(board, "preview"))
        print("--- prompt tail:", repr(prompt[-200:]))
        probs, top, _, prefix = runner.ask_letter(prompt, cfg["n_probs"])
        mass = sum(probs.values())
        print("direct:", {k: round(v, 3) for k, v in probs.items()}, "top token", repr(top), "prefix", prefix)
        probs2, top2, _, info = runner.ask_think(m, cfg, board, "preview", 64, 1)
        print("think :", {k: round(v, 3) for k, v in probs2.items()}, "style", info["think_style"], "tok/s", info["think_tps"])
        print("thought:", info["think_text"][:400].replace("\n", " | "))
        print("VRAM in use (MB):", smi("memory.used"))
        ok = mass > 0.2 and info["think_tokens"] > 0
        print("\nSMOKE TEST", "PASSED" if ok else "SUSPICIOUS (little probability on U/D/L/R) - check smoke.log before running the full benchmark")
    finally:
        srv.stop()


def meta_file(m):
    return runner.jload(os.path.join(runner.RES, m["id"], "meta.json"), {}) or {}


def guard_heat():
    """Pause between moves whenever the card is too hot, and note the time lost in heat.log."""
    send = runner.http_json

    def guarded(url, *args, **kwargs):
        if url.endswith("/completion"):
            waited = gpupick.cool_down(CARD)
            if waited:
                with open(os.path.join(runner.HERE, "heat.log"), "a") as f:
                    f.write(f"{time.strftime('%F %T')} waited {waited:.0f} s\n")
        return send(url, *args, **kwargs)

    runner.http_json = guarded


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith("--")]
    manifest = json.load(open(MANIFEST_PATH))
    models = [m for m in manifest["models"] if m["id"] in ids]
    if not models:
        sys.exit("unknown model id; choose from: " + ", ".join(m["id"] for m in manifest["models"]))
    global CARD
    CARD = gpupick.apply()
    keep_awake()
    guard_heat()
    runner.Server, runner.download = Server, download
    runner.prefetch_next = lambda *a: None
    runner.temps = lambda: smi("temperature.gpu")
    os.makedirs(runner.RES, exist_ok=True)
    cfg = manifest["config"]
    for m in models:
        if m.get("server") and not os.path.exists(runner.server_path(m, cfg)):
            sys.exit(f"{m['server']} not found - build llama.cpp first (see windows-gpu/README.md)")
        m["keep"] = True
        if m.get("server"):
            m["server"] = runner.server_path(m, cfg)
        prepare_meta(m, cfg)
        forget_failures(m)
    if "--smoke" in sys.argv:
        for m in models:
            smoke(m, cfg)
        return
    run = os.path.join(HERE, "run_" + "_".join(ids)[:60] + ".json")
    runner.jdump({"config": dict(cfg, server=sys.executable), "models": models}, run)
    sys.argv = ["runner", run]
    threading.Thread(target=heartbeat, daemon=True).start()
    runner.main()
    for m in models:
        meta = meta_file(m)
        print(m["id"], "COMPLETE" if meta.get("complete") else "NOT FINISHED: " + str(meta.get("error")))


if __name__ == "__main__":
    main()
