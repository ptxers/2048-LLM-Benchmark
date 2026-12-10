@echo off
setlocal
cd /d "%~dp0.."
set PYTHONUTF8=1
set HF_HUB_DISABLE_SYMLINKS_WARNING=1
rem Only needed for the three PyTorch models (Huginn, Matilda-Platypus, Loopie). GGUF models need no Python packages.
rem Two environments: Huginn needs an older transformers than Loopie and Matilda.
py -3.11 -V >nul 2>&1 || (echo Install Python 3.11 from python.org first & pause & exit /b 1)
for %%E in (venv venv_huginn) do (
  if not exist %%E py -3.11 -m venv %%E
  %%E\Scripts\python -m pip install --upgrade pip
  rem cu124 builds still support the GTX 10-series and the Tesla M40
  %%E\Scripts\python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124 || goto :fail
)
venv\Scripts\python -m pip install transformers==4.57.1 accelerate==1.10.1 bitsandbytes==0.45.5 safetensors sentencepiece jinja2 || goto :fail
venv_huginn\Scripts\python -m pip install transformers==4.44.2 accelerate==1.2.1 bitsandbytes==0.45.5 safetensors sentencepiece jinja2 "numpy<2.3" || goto :fail
venv\Scripts\python -c "import torch;print('GPU:',torch.cuda.get_device_name(0))" || goto :fail
echo. & echo Setup finished. & pause & exit /b 0
:fail
echo. & echo SETUP FAILED - read the messages above. & pause & exit /b 1
