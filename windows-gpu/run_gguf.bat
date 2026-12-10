@echo off
setlocal
cd /d "%~dp0..\bench"
set PYTHONUTF8=1
rem usage: run_gguf.bat <model-id> [<model-id> ...]
rem Runs one or more GGUF models from manifests\windows-gpu.json: smoke test first (stops if it fails), then the full benchmark.
rem Safe to close and run again: it resumes from the last saved move. The downloaded file is deleted after a model finishes.
if "%~1"=="" (echo usage: run_gguf.bat ^<model-id^> & exit /b 1)
rem Two benchmarks must never run at once (they share port 8199).
py -3.11 -c "import socket,sys; sys.exit(socket.socket().connect_ex(('127.0.0.1',8199))==0)"
if errorlevel 1 (echo Another benchmark window is still running. Close it first. & pause & exit /b 1)
:next
if "%~1"=="" goto :done
echo.
echo ===== %~1 =====
py -3.11 desktop_big.py %~1 --smoke
if errorlevel 1 (echo Smoke test failed for %~1, see bench\results\%~1\smoke.log. Skipping it. & shift & goto :next)
py -3.11 desktop_big.py %~1
shift
goto :next
:done
echo Finished.
pause
