param([string]$ToolsDir="",[string]$Python="python",[switch]$SkipInstaller)
$ErrorActionPreference="Stop"
$Root=Split-Path $PSScriptRoot -Parent
Set-Location $Root
if ($env:OS -ne "Windows_NT") { throw "Build on Windows x64." }
if (-not $ToolsDir) { $ToolsDir=Join-Path $Root "build-tools" }
$ToolsDir=(Resolve-Path $ToolsDir).Path
foreach ($f in @("yt-dlp.exe","ffmpeg.exe","ffprobe.exe","deno.exe","THIRD-PARTY.txt")) {
    if (-not (Test-Path (Join-Path $ToolsDir $f))) { throw "Missing tool or notice: $f" }
}
$Venv=Join-Path $Root ".venv-desktop"
if (-not (Test-Path "$Venv\Scripts\python.exe")) {
    & $Python -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw "venv failed" }
}
$Py="$Venv\Scripts\python.exe"
& $Py -m pip install -r desktop/requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip failed" }
$env:PYTHONPATH=Join-Path $Root "desktop"
& $Py -m unittest discover -s desktop/tests -v
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
& $Py -m compileall -q desktop
if ($LASTEXITCODE -ne 0) { throw "Syntax check failed" }
New-Item -ItemType Directory -Force build-work | Out-Null
& $Py -m PyInstaller --noconfirm --clean --onedir --windowed --name StreamKeep-YT --distpath build-output --workpath build-work --specpath build-work --collect-all customtkinter --hidden-import pystray._win32 --add-data "$ToolsDir;tools" --add-data "$Root\chat-viewer.html;." --add-data "$Root\LICENSE;." "$Root\desktop\app.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
& $Py -m pip freeze | Out-File -Encoding utf8 build-output/StreamKeep-YT/build-dependencies.txt
if (-not $SkipInstaller) {
    $Iscc=Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($Iscc) { $Compiler=$Iscc.Source }
    else { $Compiler=Join-Path ([Environment]::GetEnvironmentVariable("ProgramFiles(x86)")) "Inno Setup 6\ISCC.exe" }
    if (-not (Test-Path $Compiler)) { throw "Install Inno Setup 6 or use -SkipInstaller." }
    & $Compiler desktop/installer.iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
}
Write-Host "Built: build-output\StreamKeep-YT\StreamKeep-YT.exe"
if (-not $SkipInstaller) { Write-Host "Installer: out\StreamKeep-YT-0.1.0-Setup.exe" }
