"""Choose the NVIDIA card the benchmark runs on: a Tesla M40 if one is installed, else the first card.
To force another card, set G2048_GPU to part of its name first, e.g.  set G2048_GPU=1080"""
import os, subprocess, time


class GpuLost(SystemExit):
    """The card stopped answering. Derived from SystemExit so no 'except Exception' can carry on without it."""


LOST = ("The NVIDIA card is not responding (nvidia-smi fails), so the benchmark has stopped rather than run on "
        "the CPU. Shut the PC fully down, check the card's cooling and power, start it again and rerun.")


def cards():
    try:
        out = subprocess.check_output(["nvidia-smi", "--query-gpu=uuid,name,memory.total,driver_version",
                                       "--format=csv,noheader"], text=True, timeout=30)
    except Exception:
        raise GpuLost(LOST)
    return [dict(zip(("uuid", "name", "memory", "driver"), (x.strip() for x in line.split(","))))
            for line in out.splitlines() if line.strip()]


def apply(quiet=False):
    """Limit this process, and every server it starts, to the chosen card. Returns that card."""
    found = cards()
    want = os.environ.get("G2048_GPU", "").strip().lower()
    if want:
        match = [c for c in found if want in c["name"].lower()]
    else:
        match = [c for c in found if "m40" in c["name"].lower()] or found
    if not match:
        raise SystemExit("No matching NVIDIA card. nvidia-smi sees: " + (", ".join(c["name"] for c in found) or "none"))
    card = match[0]
    os.environ["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    os.environ["CUDA_VISIBLE_DEVICES"] = card["uuid"]
    if not quiet:
        print("NVIDIA cards seen:", "; ".join(f"{c['name']} ({c['memory']})" for c in found))
        print("Benchmark will use:", card["name"], flush=True)
    return card


def temperature(card):
    try:
        out = subprocess.check_output(["nvidia-smi", "-i", card["uuid"], "--query-gpu=temperature.gpu",
                                       "--format=csv,noheader,nounits"], text=True, timeout=15)
        return float(out.split()[0])
    except Exception:
        return None


def require(card):
    """Current temperature of the card, or stop everything if it has stopped answering."""
    for _ in range(3):
        temp = temperature(card)
        if temp is not None:
            return temp
        time.sleep(5)
    raise GpuLost(LOST)


def cool_down(card, hot=None, resume=None, max_wait=None):
    """Hold the next request while the card is too hot. Returns the seconds spent waiting.
    The safety limits (87 C, resume at 75 C) can be changed with G2048_HOT and G2048_RESUME."""
    hot = float(os.environ.get("G2048_HOT", 87)) if hot is None else hot
    resume = float(os.environ.get("G2048_RESUME", 75)) if resume is None else resume
    temp = require(card)
    if temp < hot:
        return 0.0
    start, said = time.time(), 0.0
    while temp > resume and (max_wait is None or time.time() - start < max_wait):
        if time.time() - said > 60:
            said = time.time()
            print(time.strftime("%F %T"), f"  PAUSED to cool: GPU at {temp:.0f} C, resuming at {resume:.0f} C."
                  " Check the card's blower.", flush=True)
        time.sleep(10)
        temp = require(card)
    print(time.strftime("%F %T"), f"  resumed at {temp} C after {time.time() - start:.0f} s of cooling", flush=True)
    return time.time() - start
