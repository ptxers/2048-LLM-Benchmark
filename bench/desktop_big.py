r"""desktop_run.py for the four large models: same benchmark, plus
  - two-part GGUF files ("-00001-of-00002.gguf"), which the normal runner refuses,
  - an optional alternative file (environment variable G2048_VARIANT=mainline),
  - a smoke test that really fails (exit code 3) when the answers look broken,
  - the downloaded file(s) deleted again once a model is finished, to save disk.
usage: python desktop_big.py <model-id> [--smoke]"""
import contextlib, io, os, re, shutil, sys

import desktop_run as D
import runner

HERE = D.HERE
orig_resolve, orig_download, orig_smoke = runner.resolve, D.download, D.smoke


def resolve(m, cfg):
    variant = os.environ.get("G2048_VARIANT", "")
    if variant and variant in (m.get("variants") or {}):
        want = m["variants"][variant]
        for repo in m["gguf_repos"]:
            for f in runner.repo_files(repo):
                if f["path"] == want:
                    return {"repo": repo, "file": want, "bytes": f["size"], "quant": m["quants"][0] + " (" + variant + " file)",
                            "sha256": (f.get("lfs") or {}).get("oid")}
        raise RuntimeError("variant file not found: " + want)
    if not m.get("sharded"):
        return orig_resolve(m, cfg)
    max_gb = m.get("max_gb", cfg["max_gb"])
    for repo in m["gguf_repos"]:
        files = runner.repo_files(repo)
        for q in m["quants"]:
            parts = sorted((f for f in files if q in f["path"] and re.search(r"-\d+-of-\d+\.gguf$", f["path"])
                            and not re.search(r"mmproj|mtp|draft|dflash|imatrix", f["path"], re.I)), key=lambda f: f["path"])
            if parts and sum(p["size"] for p in parts) <= max_gb * 1e9:
                return {"repo": repo, "file": parts[0]["path"], "bytes": sum(p["size"] for p in parts), "quant": q,
                        "shards": [{"file": p["path"], "bytes": p["size"]} for p in parts], "sha256": None}
    raise RuntimeError("no suitable GGUF found for " + m["id"])


def download(info):
    if not info.get("shards"):
        return orig_download(info)
    paths, secs = [], 0.0
    for s in info["shards"]:                                  # all parts land in one folder; llama.cpp finds the others itself
        path, t = orig_download({"repo": info["repo"], "file": s["file"], "bytes": s["bytes"], "sha256": None})
        paths.append(path)
        secs += t
    return paths[0], secs


class Tee(io.TextIOBase):
    def __init__(self, *outs):
        self.outs = outs

    def write(self, s):
        for o in self.outs:
            o.write(s)
        return len(s)

    def flush(self):
        for o in self.outs:
            o.flush()


def smoke(m, cfg):
    buf = io.StringIO()
    with contextlib.redirect_stdout(Tee(sys.__stdout__, buf)):
        orig_smoke(m, cfg)
    if "PASSED" not in buf.getvalue():
        print("\n*** smoke test did not pass for", m["id"])
        sys.exit(3)


def cleanup(ids):
    for i in ids:
        meta = runner.jload(os.path.join(runner.RES, i, "meta.json"), {}) or {}
        info = meta.get("file_info") or {}
        if not meta.get("complete") or not info:
            continue
        names = [os.path.basename(s["file"]) for s in info.get("shards", [])] or [os.path.basename(info["file"])]
        for n in names:
            p = os.path.join(runner.MODELS, n)
            if os.path.exists(p):
                os.remove(p)
                runner.log("  deleted", n)


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith("--")]
    if os.environ.get("G2048_VARIANT"):                       # a file picked earlier must not be reused
        for i in ids:
            mp = os.path.join(runner.RES, i, "meta.json")
            meta = runner.jload(mp, {}) or {}
            if meta.get("file_info") and not meta.get("complete"):
                meta.pop("file_info")
                runner.jdump(meta, mp)
    free = shutil.disk_usage(HERE).free / 1e9
    print(f"free disk space here: {free:.0f} GB")
    runner.resolve, D.download, D.smoke = resolve, download, smoke
    D.main()
    if "--smoke" not in sys.argv:
        cleanup(ids)


if __name__ == "__main__":
    main()
