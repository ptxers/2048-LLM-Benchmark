"""Download the Hugging Face profile pictures for the model labs used in the 2048 charts.

Run it on your PC (needs internet, Python 3.8+, no extra packages):

    python get_pfps.py

It creates an "avatars" folder next to the script with one image per lab, named
exactly like the lab (Qwen.png, nvidia.png, LiquidAI.png ...). Then drop that
folder back to Claude (or point the chart scripts at it) and the charts and
video will use the real pictures instead of the monogram badges.

If Pillow is installed the images are converted to square PNGs; otherwise they
are saved as downloaded (webp/png/jpg), which the chart code also accepts.
"""
import json
import os
import re
import sys
import urllib.request

LABS = [
    "Qwen", "prism-ml", "electroglyph", "zenteiq-ai", "ahtx", "google", "nvidia",
    "tomg-group-umd", "thinkingmachines", "zitian-gao", "ceia-research", "Maincode",
    "meta-models", "XHToken", "allenai", "mradermacher", "LiquidAI", "Nanbeige",
    "microsoft", "deepseek-ai",
]
HEAD = {"User-Agent": "Mozilla/5.0 (g2048-pfp-fetch)"}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "avatars")


def get(url, timeout=25):
    req = urllib.request.Request(url, headers=HEAD)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def is_image(b):
    return b[:4] == b"RIFF" or b[:4] == b"\x89PNG" or b[:2] == b"\xff\xd8" or b[:3] == b"GIF"


def ext_of(b):
    if b[:4] == b"RIFF":
        return ".webp"
    if b[:4] == b"\x89PNG":
        return ".png"
    if b[:2] == b"\xff\xd8":
        return ".jpg"
    return ".gif"


def find_avatar(name):
    """Try the avatar API for orgs and users, then fall back to scraping the profile page."""
    for kind in ("organizations", "users"):
        url = "https://huggingface.co/api/%s/%s/avatar" % (kind, name)
        try:
            b = get(url)
        except Exception:
            continue
        if is_image(b):
            return b
        try:  # JSON answer with the image url
            u = json.loads(b)["avatarUrl"]
            b = get(u)
            if is_image(b):
                return b
        except Exception:
            pass
    try:  # last resort: the profile page names its avatar in the HTML
        html = get("https://huggingface.co/" + name).decode("utf-8", "ignore")
        m = re.search(r'https://cdn-avatars\.huggingface\.co/[^"\' )]+', html)
        if m:
            b = get(m.group(0).replace("&amp;", "&"))
            if is_image(b):
                return b
    except Exception:
        pass
    return None


def main():
    os.makedirs(OUT, exist_ok=True)
    try:
        from PIL import Image
        import io
    except ImportError:
        Image = None
    ok, bad = [], []
    for lab in LABS:
        b = find_avatar(lab)
        if not b:
            bad.append(lab)
            print("FAILED ", lab)
            continue
        if Image is not None:
            try:
                im = Image.open(io.BytesIO(b)).convert("RGBA")
                side = min(im.size)
                im = im.crop(((im.width - side) // 2, (im.height - side) // 2,
                              (im.width + side) // 2, (im.height + side) // 2)).resize((256, 256))
                im.save(os.path.join(OUT, lab + ".png"))
                ok.append(lab)
                print("ok     ", lab)
                continue
            except Exception:
                pass
        with open(os.path.join(OUT, lab + ext_of(b)), "wb") as f:
            f.write(b)
        ok.append(lab)
        print("ok     ", lab)
    print("\n%d saved to %s" % (len(ok), OUT))
    if bad:
        print("Missing (the chart code falls back to a monogram badge for these):", ", ".join(bad))
        print("Open https://huggingface.co/<name>, right click the picture, save as <name>.png into the avatars folder.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
