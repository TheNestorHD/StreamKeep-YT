@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=python"
where py >nul 2>&1
if not errorlevel 1 (
    py -3.12 -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PYTHON=py"
)
if "%PYTHON%"=="py" (
    py -3.12 -c "import sys; print(sys.version); print(sys.executable)"
) else (
    python -c "import sys; assert sys.version_info[:2] in ((3,11),(3,12)), 'Use Python 3.11 or 3.12'; print(sys.version)"
)
if errorlevel 1 goto fail
echo.
echo [1/2] Downloading build dependencies if needed...
if /i "%~1"=="--refresh" goto fetch
for %%F in (yt-dlp.exe ffmpeg.exe ffprobe.exe deno.exe THIRD-PARTY.txt versions.json) do if not exist "build-tools\%%F" goto fetch
goto build
:fetch
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "desktop\fetch-tools.ps1"
if errorlevel 1 goto fail
:build
echo.
echo [2/2] Running tests and building Windows installer...
if "%PYTHON%"=="py" (
    for /f "delims=" %%P in ('py -3.12 -c "import sys; print(sys.executable)"') do set "PYTHON_EXE=%%P"
) else (
    for /f "delims=" %%P in ('python -c "import sys; print(sys.executable)"') do set "PYTHON_EXE=%%P"
)
if not defined PYTHON_EXE goto fail
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "desktop\build.ps1" -Python "%PYTHON_EXE%"
if errorlevel 1 goto fail
if not exist "out\StreamKeep-YT-0.1.0-Setup.exe" goto fail
echo.
echo Installer: "%CD%\out\StreamKeep-YT-0.1.0-Setup.exe"
pause
exit /b 0
:fail
echo.
echo Build failed. Copy the error above before closing.
pause
exit /b 1
