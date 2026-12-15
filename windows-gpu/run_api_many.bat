@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
rem Extra Digby games with a HARD dollar cap.   usage: run_api_many.bat [both|direct|think|report]     default: both
rem   direct = 10 more seeds (104-113) in preview and raw, alternating so any stop is balanced      (60 percent of the cap)
rem   think  = expanded reasoning, 1024 thinking tokens, seeds 101-106 in preview and raw          (40 percent of the cap)
rem   report = table of everything finished (also saved to results_many\digby_report.txt)
rem "both" opens two windows so the two parts run side by side. Each part has its own results folder and its own cap.
rem The key is NEVER stored in this file: set it first (set API_KEY=...) or paste it when asked. It only lives in these windows.
set "PHASE=%~1"
if "%PHASE%"=="" set "PHASE=both"

set "PY=py -3"
%PY% -V >nul 2>&1 || set "PY=python"
%PY% -V >nul 2>&1 || (echo Python 3 not found. Install it from python.org & pause & exit /b 1)

if /i "%PHASE%"=="report" (%PY% ..\bench\api_many.py report & pause & exit /b 0)

if "%API_KEY%"=="" set /p API_KEY=Paste your API key and press Enter: 
if "%API_KEY%"=="" (echo No key given. & pause & exit /b 1)
if "%API_PRICE_IN%"=="" set /p API_PRICE_IN=Price per 1 million INPUT tokens in USD (from your account's pricing page): 
if "%API_PRICE_OUT%"=="" set /p API_PRICE_OUT=Price per 1 million OUTPUT tokens in USD (reasoning tokens count as output): 
if "%API_PRICE_IN%"=="" (echo Prices are needed for the spend cap. & pause & exit /b 1)
if "%API_PRICE_OUT%"=="" (echo Prices are needed for the spend cap. & pause & exit /b 1)
if "%API_DELAY%"=="" set "API_DELAY=1.5"
rem TOTAL cap in whole US dollars across both parts.
if "%TOTAL_USD%"=="" set "TOTAL_USD=45"
set /a CAP_DIRECT=%TOTAL_USD%*60/100
set /a CAP_THINK=%TOTAL_USD%-%CAP_DIRECT%

if /i "%PHASE%"=="both" goto both
if /i "%PHASE%"=="direct" set "API_BUDGET_USD=%CAP_DIRECT%"
if /i "%PHASE%"=="think" set "API_BUDGET_USD=%CAP_THINK%"
if "%API_BUDGET_USD%"=="" (echo Unknown part "%PHASE%". Use both, direct, think or report. & pause & exit /b 1)

echo.
echo ===== %PHASE%: probe, cap $%API_BUDGET_USD% =====
%PY% ..\bench\api_many.py %PHASE% --probe
if errorlevel 1 (echo Probe failed, see above. & pause & exit /b 1)
echo.
echo ===== %PHASE%: running. Close this window to stop, run again to resume. =====
%PY% ..\bench\api_many.py %PHASE%
echo.
%PY% ..\bench\api_many.py report
echo.
echo Finished or stopped. Results: results_many\
pause
exit /b 0

:both
echo Opening two windows: direct (cap $%CAP_DIRECT%) and think (cap $%CAP_THINK%), total $%TOTAL_USD%.
start "Digby direct" cmd /k call run_api_many.bat direct
timeout /t 20 /nobreak >nul
start "Digby think" cmd /k call run_api_many.bat think
echo Both windows started. You can close this one.
pause
exit /b 0
