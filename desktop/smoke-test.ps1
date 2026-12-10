param(
    [Parameter(Mandatory=$true)][string]$Executable,
    [switch]$Source
)
$ErrorActionPreference="Stop"
$Root=Split-Path $PSScriptRoot -Parent
$Executable=(Resolve-Path -LiteralPath $Executable).Path
$Marker=Join-Path ([IO.Path]::GetTempPath()) ("streamkeep-smoke-"+[guid]::NewGuid()+".json")
$Arguments=@()
if($Source){$Arguments+=('"'+(Join-Path $PSScriptRoot "app.py")+'"')}
$Arguments+=@("--smoke-test",('"'+$Marker+'"'))
$Process=$null
try {
    Write-Host "Running GUI startup smoke test: $Executable"
    $Process=Start-Process -FilePath $Executable -ArgumentList $Arguments -WorkingDirectory $Root -PassThru
    if(-not $Process.WaitForExit(45000)){
        Stop-Process -Id $Process.Id -Force -ErrorAction SilentlyContinue
        throw "GUI smoke test timed out; installer will not be built."
    }
    if(-not (Test-Path -LiteralPath $Marker)){
        throw "GUI smoke test returned no result (exit $($Process.ExitCode)); installer will not be built."
    }
    $Result=Get-Content -LiteralPath $Marker -Raw -Encoding UTF8 | ConvertFrom-Json
    if($Process.ExitCode -ne 0 -or -not $Result.ok){
        throw "GUI smoke test failed: $($Result.error)"
    }
    Write-Host "GUI smoke test passed: $($Result.checks -join ', ')"
} finally {
    Remove-Item -LiteralPath $Marker -Force -ErrorAction SilentlyContinue
    if($Process){$Process.Dispose()}
}
