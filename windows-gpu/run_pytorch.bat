@echo off
setlocal
cd /d "%~dp0..\bench"
set PYTHONUTF8=1
rem usage: run_pytorch.bat <model-id> <venv-folder-name>      e.g.  run_pytorch.bat huginn-0125 venv_huginn
rem                                                                run_pytorch.bat loopie-6b venv
rem For the models llama.cpp cannot load. Needs setup_python.bat first. Resumable.
if "%~2"=="" (echo usage: run_pytorch.bat ^<model-id^> ^<venv^> & exit /b 1)
if not exist ..\%~2\Scripts\python.exe (echo Run setup_python.bat first & pause & exit /b 1)
..\%~2\Scripts\python.exe desktop_run.py %~1 --smoke || (echo Smoke test failed, see bench\results\%~1\smoke.log & pause & exit /b 1)
..\%~2\Scripts\python.exe desktop_run.py %~1
pause
