@echo off
setlocal
cd /d "%~dp0.."
if "%~1"=="logged" goto :work
echo Building llama.cpp with CUDA. This can take a long time with nothing shown here. Everything goes to build_log.txt.
call "%~f0" logged > build_log.txt 2>&1
if errorlevel 1 (echo BUILD FAILED - read build_log.txt) else (echo Builds finished.)
pause
exit /b
:work
set PYTHONUTF8=1
rem Prerequisites (install once): Git, CMake, Visual Studio 2022 Build Tools ("Desktop development with C++" + "C++ CMake tools for Windows"),
rem CUDA Toolkit 12.x installed AFTER Visual Studio. CUDA 13 dropped Maxwell/Pascal cards, so use 12.x for an M40 or GTX 10-series.
rem CUDA architectures: 52 = Tesla M40 (Maxwell), 61 = GTX 1080 Ti (Pascal). Change CUDA_ARCH for other cards (RTX 30xx = 86, RTX 40xx = 89).
if "%CUDA_ARCH%"=="" set "CUDA_ARCH=52;61"
for %%T in (git cmake) do (where %%T >nul 2>&1 || (echo Missing %%T & exit /b 1))

set "CUDA_DIR=%ProgramFiles%\NVIDIA GPU Computing Toolkit\CUDA\v12.9"
if not exist "%CUDA_DIR%\bin\nvcc.exe" set "CUDA_DIR=%ProgramFiles%\NVIDIA GPU Computing Toolkit\CUDA\v12.6"
if not exist "%CUDA_DIR%\bin\nvcc.exe" echo No nvcc.exe found under CUDA v12.9 or v12.6 (edit CUDA_DIR in this file)
if not exist "%CUDA_DIR%\bin\nvcc.exe" exit /b 1

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR echo Visual Studio C++ tools not found by vswhere
if not defined VSDIR exit /b 1
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat"
cd /d "%~dp0.."

set "CUDA_PATH=%CUDA_DIR%"
set "PATH=%CUDA_DIR%\bin;%PATH%"
set "NVCC=%CUDA_DIR:\=/%/bin/nvcc.exe"
echo CUDA: %CUDA_DIR%
echo Visual Studio: %VSDIR%
where cl || exit /b 1
rem Use the Ninja that ships with Visual Studio. Other copies on PATH (miniconda, mingw) can be broken or mismatched.
set "NINJA=%VSDIR%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja\ninja.exe"
if not exist "%NINJA%" goto :noninja
set "NINJA=%NINJA:\=/%"
rem Optional: set CMAKE_IGNORE to a semicolon list of folders (forward slashes) holding other toolchains that confuse CMake, e.g. a stray MinGW.
set "IGNORE=%CMAKE_IGNORE%"
"%NINJA%" --version || exit /b 1
nvcc --version

rem llama-main: the mainline build every ordinary GGUF model used. The published results used commit a105b19.
rem Set LLAMA_CPP_MAIN_REF=master to build the newest instead.
if "%LLAMA_CPP_MAIN_REF%"=="" set "LLAMA_CPP_MAIN_REF=a105b19"
call :build_ref llama-main https://github.com/ggml-org/llama.cpp %LLAMA_CPP_MAIN_REF% || exit /b 1
rem Two models need their authors' llama.cpp forks (pinned commits).
call :build_sha llama-dhir https://github.com/zenteiq-research/llama.cpp 4e70a3aa6f6f3511aff4985b4e45c1f88929651c || exit /b 1
call :build_sha llama-dory https://github.com/brianchmielNV/llama.cpp 98a74c97ea09ac72f6ceda1559808fc0a2f447ce || exit /b 1
exit /b 0

:noninja
echo Ninja not found. In Visual Studio Installer choose Modify and add "C++ CMake tools for Windows".
exit /b 1

:build_ref
echo === %1 (%3) ===
if not exist %1\.git git clone %2 %1 || exit /b 1
git -C %1 fetch origin || exit /b 1
git -C %1 checkout -f %3 || exit /b 1
goto :compile

:build_sha
echo === %1 (%3) ===
if not exist %1 git init %1
git -C %1 fetch --depth 1 %2 %3 || exit /b 1
git -C %1 checkout -f FETCH_HEAD || exit /b 1
goto :compile

:compile
rem The benchmark only needs the API, so no web page is built or downloaded.
if exist %1\build\tools\ui\dist rmdir /s /q %1\build\tools\ui\dist
cmake --fresh -S %1 -B %1\build -G "Ninja Multi-Config" "-DCMAKE_MAKE_PROGRAM=%NINJA%" "-DCMAKE_IGNORE_PREFIX_PATH=%IGNORE%" -DLLAMA_OPENSSL=OFF -DCMAKE_C_COMPILER=cl -DCMAKE_CXX_COMPILER=cl "-DCMAKE_CUDA_COMPILER=%NVCC%" "-DCMAKE_CUDA_ARCHITECTURES=%CUDA_ARCH%" -DGGML_CUDA=ON -DGGML_CCACHE=OFF -DLLAMA_CURL=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF || exit /b 1
cmake --build %1\build --config Release --target llama-server -j %NUMBER_OF_PROCESSORS% || exit /b 1
if not exist %1\build\bin\Release\llama-server.exe echo Build ran but llama-server.exe is missing from build\bin\Release
if not exist %1\build\bin\Release\llama-server.exe exit /b 1
git -C %1 rev-parse HEAD > %1\commit.txt
exit /b 0
