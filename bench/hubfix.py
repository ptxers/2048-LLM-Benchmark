"""Windows only lets some accounts create symlinks (WinError 1314). Make the Hugging Face cache use hard links
instead: they need no special permission and take no extra space. Falls back to a copy."""
import os, shutil


def link(src, dst, new_blob=False):
    if not os.path.exists(src):
        raise FileNotFoundError(src)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.lexists(dst):
        os.remove(dst)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def apply(force=False):
    if os.name != "nt" and not force:
        return
    from huggingface_hub import file_download
    file_download._create_symlink = link
