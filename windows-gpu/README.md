# Running on a Windows PC with an NVIDIA GPU

The PC results were produced on Windows 10/11 with a **Tesla M40 24 GB** (Maxwell, no display output, needs its own
cooling) and, for a few early models, a **GTX 1080 Ti 11 GB**. Both are old cards; any NVIDIA GPU with enough memory works,
you only need to set `CUDA_ARCH` for your card when building. The accelerator each model actually used is recorded in
its `meta.json` and in the results table.

## One-time setup
1. Install Git, CMake, Python 3.11, Visual Studio 2022 Build Tools (workload "Desktop development with C++" and the
   optional component "C++ CMake tools for Windows"), then the CUDA Toolkit 12.x (install it **after** Visual Studio).
2. `windows-gpu\build_llamacpp.bat` builds three servers into the repository folder:
   `llama-main` (mainline, used by almost every model), `llama-dhir` and `llama-dory` (the model authors' forks).
   Set `CUDA_ARCH` first if your card is not an M40 / GTX 10-series, e.g. `set CUDA_ARCH=86` for an RTX 30-series.
3. Only for the PyTorch models (Huginn, Matilda-Platypus, Loopie): `windows-gpu\setup_python.bat`.

## Running
```bat
windows-gpu\run_gguf.bat ah-mechanic-4b lumi-4b spark-x2.6-4b     :: any GGUF model id from manifests\windows-gpu.json
windows-gpu\run_pytorch.bat huginn-0125 venv_huginn
windows-gpu\run_pytorch.bat loopie-6b venv
```
Each run starts with a short smoke test (does the model answer with U/D/L/R?) and only then plays. Close the window to stop,
run the same command to resume. Results go to `bench\results\<model-id>\`; downloads go to `bench\models\` and
`bench\hf_cache\` (both git-ignored). Use `set G2048_GPU=1080` to pick another card when several are installed.

`bench\gpupick.py` also pauses play whenever the card gets too hot (87 C, resumes at 75 C; change with `G2048_HOT` and
`G2048_RESUME`). An M40 has no fan of its own, so give it airflow. This only delays moves, it never changes them.

## What is different from the Rock 5B
Same `runner.py`, same prompts, same positions. Only the model server differs (CUDA instead of CPU, `-ngl` chosen automatically
with `--fit`), so scores are comparable, **speeds and memory are not**. Two details that matter when you compare:
* PyTorch models use 4-bit bitsandbytes (NF4) weights, the nearest equivalent of the Q4 GGUFs, but not identical.
* Huginn's context limit is 4096 tokens, so its "4096-token" suite really allows about 4000 minus the prompt.
