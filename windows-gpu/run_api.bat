@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
rem Benchmarks a hosted model through an OpenAI-compatible chat API (settings in api.json).
rem usage: run_api.bat [model-id]        default model-id: digby-dart-1
rem
rem The key is NEVER stored in this file. Either set it before running:   set API_KEY=your-key-here
rem or just run this file and paste it when asked (it is only kept in this window).
rem It keeps going until the API says the credit is used up, then saves and stops. Run it again to resume.
set "MODEL=%~1"
if "%MODEL%"=="" set "MODEL=digby-dart-1"

set "PY=py -3"
%PY% -V >nul 2>&1 || set "PY=python"
%PY% -V >nul 2>&1 || (echo Python 3 not found. Install it from python.org & pause & exit /b 1)

if "%API_KEY%"=="" set /p API_KEY=Paste your API key and press Enter: 
if "%API_KEY%"=="" (echo No key given. & pause & exit /b 1)

rem Seconds to wait between requests so the rate limit is not hit. Raise it if you still see 429 messages.
if "%API_DELAY%"=="" set "API_DELAY=1.5"
rem Free credit: no prices set, so there is no spend guard. (To add one: set API_PRICE_IN, API_PRICE_OUT, API_BUDGET_USD.)

echo.
echo ===== step 1: probe (2 tiny requests, shows what the API supports) =====
%PY% ..\bench\api_run.py %MODEL% --probe
if errorlevel 1 (echo Probe failed, see the message above. & pause & exit /b 1)
echo.
echo ===== step 2: full benchmark, starting in 10 s. Close this window to stop; run again to resume. =====
timeout /t 10
%PY% ..\bench\api_run.py %MODEL%
echo.
echo Finished or stopped. Results: bench\results\%MODEL%\
pause
