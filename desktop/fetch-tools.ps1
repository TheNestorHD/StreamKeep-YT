param([string]$YtDlpTag="latest",[string]$DenoTag="latest",[string]$FFmpegTag="latest")
$ErrorActionPreference="Stop"
$Root=Split-Path $PSScriptRoot -Parent
$Dest=Join-Path $Root "build-tools"
$Temp=Join-Path ([IO.Path]::GetTempPath()) ("streamkeep-"+[guid]::NewGuid())
New-Item -ItemType Directory -Force -Path $Dest,$Temp | Out-Null
$Headers=@{"User-Agent"="StreamKeep-YT-build";"Accept"="application/vnd.github+json"}
$Manifest=@()
function Get-Asset($Repo,$Tag,$Name) {
    $Suffix=if($Tag -eq "latest"){"latest"}else{"tags/$Tag"}
    $Release=Invoke-RestMethod -Headers $Headers -Uri "https://api.github.com/repos/$Repo/releases/$Suffix"
    $Asset=@($Release.assets | Where-Object {$_.name -eq $Name})
    if($Asset.Count -ne 1){throw "Missing asset: $Repo/$Name"}
    $Path=Join-Path $Temp $Name
    Invoke-WebRequest -UseBasicParsing -Uri $Asset[0].browser_download_url -OutFile $Path
    $Hash=(Get-FileHash -Algorithm SHA256 $Path).Hash.ToLowerInvariant()
    if($Asset[0].digest -and $Asset[0].digest -ne "sha256:$Hash"){throw "Digest mismatch: $Name"}
    $script:Manifest += [pscustomobject]@{repo=$Repo;tag=$Release.tag_name;asset=$Name;url=$Asset[0].browser_download_url;sha256=$Hash;publisher_digest=$Asset[0].digest}
    return $Path
}
try {
    $Yt=Get-Asset "yt-dlp/yt-dlp" $YtDlpTag "yt-dlp.exe"
    Copy-Item $Yt (Join-Path $Dest "yt-dlp.exe") -Force
    $Deno=Get-Asset "denoland/deno" $DenoTag "deno-x86_64-pc-windows-msvc.zip"
    Expand-Archive $Deno (Join-Path $Temp "deno")
    Copy-Item (Join-Path $Temp "deno\deno.exe") $Dest -Force
    $FF=Get-Asset "BtbN/FFmpeg-Builds" $FFmpegTag "ffmpeg-master-latest-win64-lgpl-shared.zip"
    Expand-Archive $FF (Join-Path $Temp "ffmpeg")
    $Bin=(Get-ChildItem (Join-Path $Temp "ffmpeg") -Filter ffmpeg.exe -Recurse | Select-Object -First 1).Directory
    if(-not $Bin){throw "Invalid FFmpeg archive"}
    Copy-Item "$($Bin.FullName)\*" $Dest -Force
    $Notices=Join-Path $Dest "licenses"
    New-Item -ItemType Directory -Force $Notices | Out-Null
    Get-ChildItem $Bin.Parent.FullName -File | Copy-Item -Destination $Notices -Force
    $YtRelease=$Manifest | Where-Object {$_.repo -eq "yt-dlp/yt-dlp"}
    $DenoRelease=$Manifest | Where-Object {$_.repo -eq "denoland/deno"}
    Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/yt-dlp/yt-dlp/$($YtRelease.tag)/LICENSE" -OutFile (Join-Path $Notices "yt-dlp-LICENSE.txt")
    Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/denoland/deno/$($DenoRelease.tag)/LICENSE.md" -OutFile (Join-Path $Notices "deno-LICENSE.txt")
    Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/yt-dlp/yt-dlp/$($YtRelease.tag)/THIRD_PARTY_LICENSES.txt" -OutFile (Join-Path $Notices "yt-dlp-THIRD_PARTY_LICENSES.txt")
    $Manifest | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $Dest "versions.json")
    @"
Independent binaries:
yt-dlp: https://github.com/yt-dlp/yt-dlp
Deno: https://github.com/denoland/deno
FFmpeg LGPL shared: https://github.com/BtbN/FFmpeg-Builds
FFmpeg source: https://github.com/FFmpeg/FFmpeg
Exact releases, assets and hashes: versions.json.
Before redistribution, verify and supply all component notices and corresponding source as required.
"@ | Set-Content -Encoding UTF8 (Join-Path $Dest "THIRD-PARTY.txt")
} finally { Remove-Item $Temp -Recurse -Force -ErrorAction SilentlyContinue }
