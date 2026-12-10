param([string]$IsccPath="")
$ErrorActionPreference="Stop"
$Root=Split-Path $PSScriptRoot -Parent
Set-Location $Root
if (-not (Test-Path "build-output\StreamKeep-YT\StreamKeep-YT.exe" -PathType Leaf)) {
    throw "Application not built. Run BUILD-WINDOWS.bat first."
}
function Find-Iscc {
    param([string]$ExplicitPath)
    if ($ExplicitPath) {
        if (-not (Test-Path -LiteralPath $ExplicitPath -PathType Leaf)) { throw "ISCC not found at: $ExplicitPath" }
        return (Resolve-Path -LiteralPath $ExplicitPath).Path
    }
    $Cmd=Get-Command ISCC.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($Cmd) { return $Cmd.Source }
    $Keys=@(
        "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*"
    )
    foreach ($Key in $Keys) {
        foreach ($App in (Get-ItemProperty $Key -ErrorAction SilentlyContinue | Where-Object {$_.DisplayName -like "Inno Setup*"})) {
            if ($App.InstallLocation) {
                $Candidate=Join-Path $App.InstallLocation "ISCC.exe"
                if (Test-Path -LiteralPath $Candidate -PathType Leaf) { return $Candidate }
            }
        }
    }
    $Bases=@($env:ProgramFiles,[Environment]::GetEnvironmentVariable("ProgramFiles(x86)"))
    if ($env:LOCALAPPDATA) { $Bases+=@((Join-Path $env:LOCALAPPDATA "Programs"),$env:LOCALAPPDATA) }
    foreach ($Base in ($Bases | Where-Object {$_} | Select-Object -Unique)) {
        foreach ($Dir in (Get-ChildItem -LiteralPath $Base -Directory -Filter "Inno Setup*" -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
            $Candidate=Join-Path $Dir.FullName "ISCC.exe"
            if (Test-Path -LiteralPath $Candidate -PathType Leaf) { return $Candidate }
        }
    }
    throw "Inno Setup compiler not found. Install Inno Setup 6 or supply -IsccPath 'C:\path\ISCC.exe'. The application build is preserved."
}
& (Join-Path $PSScriptRoot "smoke-test.ps1") -Executable (Join-Path $Root "build-output\StreamKeep-YT\StreamKeep-YT.exe")
$Compiler=Find-Iscc -ExplicitPath $IsccPath
Write-Host "Inno Setup compiler: $Compiler"
& $Compiler (Join-Path $PSScriptRoot "installer.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed (exit $LASTEXITCODE)." }
$Installer=Join-Path $Root "out\StreamKeep-YT-0.1.0-Setup.exe"
if (-not (Test-Path -LiteralPath $Installer -PathType Leaf)) { throw "Expected installer not found: $Installer" }
Write-Host "Installer: $Installer"
