# YTDLP Studio – Windows 11 x64 portable build
#
# Használat (PowerShell, a projekt gyökeréből vagy bárhonnan):
#   powershell -ExecutionPolicy Bypass -File build\build_windows.ps1
# Kapcsolók:
#   -SkipTests      az automatikus tesztek kihagyása
#   -OfflineTools   a bin\ mappában lévő eszközök használata letöltés nélkül
#
# Eredmény: dist\YTDLPStudio\ (portable mappa) és dist\YTDLPStudio-<verzió>-Windows-x64-portable.zip
param([switch]$SkipTests, [switch]$OfflineTools)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$ProgressPreference = 'SilentlyContinue'   # az Invoke-WebRequest így sokkal gyorsabb

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Bin = Join-Path $Root 'bin'
$Cache = Join-Path $Root '.build-cache'
$Downloads = Join-Path $Cache 'downloads'
$Dist = Join-Path $Root 'dist'
$AppDir = Join-Path $Dist 'YTDLPStudio'
New-Item -ItemType Directory -Force $Bin, $Downloads, $Dist | Out-Null

$Version = (Select-String -Path 'src\ytstudio\__init__.py' -Pattern '__version__ = "([0-9.]+)"').Matches[0].Groups[1].Value
Write-Host "YTDLP Studio $Version - portable build" -ForegroundColor Cyan

# --------------------------------------------------------------------------
# Python 3.11–3.13 x64 keresése ('py' launcher vagy 'python')
# --------------------------------------------------------------------------
function Find-BuildPython {
  $candidates = @(
    @{ Command = 'py'; Prefix = @('-3.12') }, @{ Command = 'py'; Prefix = @('-3.13') },
    @{ Command = 'py'; Prefix = @('-3.11') }, @{ Command = 'python'; Prefix = @() },
    @{ Command = 'python3'; Prefix = @() }, @{ Command = 'py'; Prefix = @() })
  $check = "import sys, struct; v=sys.version_info; ok=(3,11)<=v[:2]<=(3,13) and struct.calcsize('P')==8; print('PYTHON_OK:'+sys.version.split()[0]) if ok else sys.exit(2)"
  foreach ($c in $candidates) {
    if (-not (Get-Command $c.Command -ErrorAction SilentlyContinue)) { continue }
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
      $out = & $c.Command @($c.Prefix + @('-c', $check)) 2>$null
      if ($LASTEXITCODE -eq 0 -and "$out" -match 'PYTHON_OK:([0-9.]+)') {
        return @{ Command = $c.Command; Prefix = @($c.Prefix); Version = $Matches[1] }
      }
    } catch { } finally { $ErrorActionPreference = $previous }
  }
  throw 'Nem talalhato 64 bites Python 3.11-3.13. Telepitsd: https://www.python.org/downloads/windows/'
}

# --------------------------------------------------------------------------
# Hivatalos GitHub-kiadások letöltése SHA-256 ellenőrzéssel, gyorsítótárral
# --------------------------------------------------------------------------
$ApiHeaders = @{ 'User-Agent' = "YTDLPStudio-Build/$Version"; 'Accept' = 'application/vnd.github+json' }
# CI-ben a GitHub tokenje csak az api.github.com-nak megy (a korlátozás miatt); a letöltésekhez nem.
if ($env:GITHUB_TOKEN) { $ApiHeaders['Authorization'] = "Bearer $($env:GITHUB_TOKEN)" }

function Invoke-GitHubApi([string]$Path, [string]$Accept = 'application/vnd.github+json') {
  $headers = $ApiHeaders.Clone()
  $headers['Accept'] = $Accept
  return Invoke-RestMethod -Uri "https://api.github.com/$Path" -Headers $headers
}

function Get-Release([string]$Repo, [string]$Tag = 'latest') {
  $path = if ($Tag -eq 'latest') { "repos/$Repo/releases/latest" } else { "repos/$Repo/releases/tags/$Tag" }
  return Invoke-GitHubApi $path
}

function Get-VerifiedAsset([object]$Release, [string]$Name, [string]$Target, [switch]$RequireSha) {
  $asset = @($Release.assets | Where-Object { $_.name -eq $Name }) | Select-Object -First 1
  if ($null -eq $asset) { throw "A kiadasbol hianyzik: $Name" }
  $expected = $null
  if ($asset.PSObject.Properties['digest'] -and "$($asset.digest)" -match '^sha256:([a-fA-F0-9]{64})$') { $expected = $Matches[1].ToUpper() }
  $sums = @($Release.assets | Where-Object { $_.name -in @('SHA2-256SUMS', 'checksums.sha256') }) | Select-Object -First 1
  if ($null -ne $sums) {
    $sumFile = Join-Path $Downloads "$($Release.tag_name)-$($sums.name)"
    Invoke-WebRequest -UseBasicParsing -Uri $sums.browser_download_url -OutFile $sumFile
    foreach ($line in Get-Content $sumFile) {
      if ($line -match '^([A-Fa-f0-9]{64})\s+\*?(.+)$' -and $Matches[2].Trim() -eq $Name) {
        $listed = $Matches[1].ToUpper()
        if ($expected -and $expected -ne $listed) { throw "Eltero hivatalos SHA-256 ertekek: $Name" }
        $expected = $listed
      }
    }
  }
  if ($RequireSha -and -not $expected) { throw "Nincs hivatalos SHA-256 ehhez: $Name" }
  if ($expected -and (Test-Path -LiteralPath $Target -PathType Leaf)) {
    if ((Get-FileHash -LiteralPath $Target -Algorithm SHA256).Hash -eq $expected) {
      Write-Host "  gyorsitotarbol (SHA-256 OK): $Name" -ForegroundColor Green
      return
    }
  }
  Write-Host "  letoltes: $Name" -ForegroundColor Cyan
  $temp = "$Target.download"
  if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force }
  try {
    Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $temp
    if ($expected) {
      if ((Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash -ne $expected) { throw "SHA-256 elteres: $Name" }
      Write-Host "  SHA-256 OK: $Name" -ForegroundColor Green
    } else {
      Write-Warning "${Name}: a kiadas nem ad SHA-256 erteket; HTTPS-en letoltve."
    }
    Move-Item -LiteralPath $temp -Destination $Target -Force
  } finally {
    if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force }
  }
}

$versions = [ordered]@{ 'YTDLP Studio' = $Version }
$FFmpegRepo = 'FFmpeg-Builds/FFmpeg-Builds'
$FFmpegInfo = $null
$FFmpegSource = @()
if ($OfflineTools) {
  foreach ($tool in 'yt-dlp', 'ffmpeg', 'ffprobe', 'deno') {
    if (-not (Test-Path (Join-Path $Bin "$tool.exe"))) { throw "Hianyzik: bin\$tool.exe (futtasd -OfflineTools nelkul)" }
  }
  $versions['Eszkozok'] = 'a meglevo bin\ mappabol (offline build)'
} else {
  Write-Host 'Fuggosegek a hivatalos kiadasokbol:' -ForegroundColor Cyan
  $ytdlp = Get-Release 'yt-dlp/yt-dlp'
  Get-VerifiedAsset $ytdlp 'yt-dlp.exe' (Join-Path $Bin 'yt-dlp.exe') -RequireSha
  $versions['yt-dlp'] = "$($ytdlp.tag_name) (github.com/yt-dlp/yt-dlp)"

  $deno = Get-Release 'denoland/deno'
  $denoZip = Join-Path $Downloads 'deno-x86_64-pc-windows-msvc.zip'
  Get-VerifiedAsset $deno 'deno-x86_64-pc-windows-msvc.zip' $denoZip -RequireSha
  $denoOut = Join-Path $Cache 'deno-extract'
  if (Test-Path $denoOut) { Remove-Item $denoOut -Recurse -Force }
  Expand-Archive -LiteralPath $denoZip -DestinationPath $denoOut -Force
  Copy-Item (Join-Path $denoOut 'deno.exe') (Join-Path $Bin 'deno.exe') -Force
  $versions['Deno'] = "$($deno.tag_name) (github.com/denoland/deno)"

  # A legújabb napi build (autobuild-...) kiadása: ugyanaz a build, mint a 'latest', de a címke és a fájlnév
  # állandó, így a pontos forrás rögzíthető. (A tároló 2026-ban BtbN/FFmpeg-Builds-ről költözött ide.)
  $ffBest = $null
  # Változóba: a Windows PowerShell 5.1 a JSON-tömböt egyetlen elemként adná tovább a @(...)-nek.
  $ffReleases = Invoke-GitHubApi "repos/$FFmpegRepo/releases?per_page=6"
  foreach ($rel in $ffReleases) {
    if ($rel.draft -or $rel.prerelease -or $rel.tag_name -notlike 'autobuild-*') { continue }
    foreach ($a in $rel.assets) {
      if ($a.name -match '^ffmpeg-N-(\d+)-g([0-9a-f]+)-win64-gpl\.zip$') {
        if ($null -eq $ffBest -or [int]$Matches[1] -gt $ffBest.Build) {
          $ffBest = @{ Release = $rel; Name = $a.name; Build = [int]$Matches[1]; Short = $Matches[2]; Version = "N-$($Matches[1])-g$($Matches[2])" }
        }
      }
    }
  }
  if ($null -eq $ffBest) { throw "Nem talalhato FFmpeg napi build (autobuild-...) a $FFmpegRepo tarolo kiadasai kozott." }
  $ff = $ffBest.Release
  $ffName = $ffBest.Name
  $ffZip = Join-Path $Downloads $ffName
  Get-VerifiedAsset $ff $ffName $ffZip -RequireSha
  $ffOut = Join-Path $Cache 'ffmpeg-extract'
  if (Test-Path $ffOut) { Remove-Item $ffOut -Recurse -Force }
  Expand-Archive -LiteralPath $ffZip -DestinationPath $ffOut -Force
  foreach ($tool in 'ffmpeg.exe', 'ffprobe.exe') {
    $found = Get-ChildItem $ffOut -Recurse -Filter $tool -File | Select-Object -First 1
    if (-not $found) { throw "Az FFmpeg ZIP-bol hianyzik: $tool" }
    Copy-Item $found.FullName (Join-Path $Bin $tool) -Force
  }
  $ffLicense = Get-ChildItem $ffOut -Recurse -File -Filter 'LICENSE*' | Select-Object -First 1
  if ($ffLicense) { Copy-Item $ffLicense.FullName (Join-Path $Cache 'ffmpeg-distribution-LICENSE.txt') -Force }
  $versions['FFmpeg'] = "$($ffBest.Version) (win64-gpl), $FFmpegRepo $($ff.tag_name)"

  # A pontos forrás (GPL): az FFmpeg forrása a build commitjánál és a build teljes receptje (szkriptek, javítások;
  # a scripts.d-ben minden beépített könyvtár tárolója és commitja). Mindkettő a kiadás mellé kerül.
  $ref = Invoke-GitHubApi "repos/$FFmpegRepo/git/ref/tags/$($ff.tag_name)"
  $recipeSha = "$($ref.object.sha)"
  if ($ref.object.type -eq 'tag') { $recipeSha = "$((Invoke-GitHubApi "repos/$FFmpegRepo/git/tags/$recipeSha").object.sha)" }
  $ffCommit = "$(Invoke-GitHubApi "repos/FFmpeg/FFmpeg/commits/$($ffBest.Short)" 'application/vnd.github.sha')".Trim()
  if ($ffCommit -notmatch '^[0-9a-f]{40}$' -or -not $ffCommit.StartsWith($ffBest.Short)) { throw "Az FFmpeg-commit nem azonosithato: $($ffBest.Short) -> $ffCommit" }
  if ($recipeSha -notmatch '^[0-9a-f]{40}$') { throw "A build receptjenek commitja nem azonosithato: $recipeSha" }
  Get-ChildItem $Dist -File -Filter 'FFmpeg-*.tar.gz' | Remove-Item -Force
  $FFmpegSource = @(
    @{ File = Join-Path $Dist "FFmpeg-source-$($ffBest.Version).tar.gz"; Url = "https://github.com/FFmpeg/FFmpeg/archive/$ffCommit.tar.gz"; Top = "FFmpeg-$ffCommit/" },
    @{ File = Join-Path $Dist "FFmpeg-Builds-recipe-$($recipeSha.Substring(0, 10)).tar.gz"; Url = "https://github.com/$FFmpegRepo/archive/$recipeSha.tar.gz"; Top = "FFmpeg-Builds-$recipeSha/" })
  foreach ($src in $FFmpegSource) {
    Write-Host "  forras: $(Split-Path $src.File -Leaf)" -ForegroundColor Cyan
    Invoke-WebRequest -UseBasicParsing -Uri $src.Url -OutFile $src.File -Headers @{ 'User-Agent' = "YTDLPStudio-Build/$Version" }
    # A Windows saját tar.exe-je (a Git GNU tar-ja a 'D:\...' útvonalat távoli gépnek venné).
    $entries = @(& (Join-Path $env:SystemRoot 'System32\tar.exe') -tzf $src.File)
    if ($LASTEXITCODE -ne 0 -or $entries.Count -lt 2 -or "$($entries[0])" -ne $src.Top) { throw "Hibas forrascsomag: $($src.File) ($($entries[0]))" }
    $src.Sha = (Get-FileHash -LiteralPath $src.File -Algorithm SHA256).Hash.ToLower()
  }
  $FFmpegInfo = @{ Version = $ffBest.Version; Tag = $ff.tag_name; Commit = $ffCommit; Recipe = $recipeSha }
}

# --------------------------------------------------------------------------
# Python-környezet, tesztek, PyInstaller
# --------------------------------------------------------------------------
$py = Find-BuildPython
Write-Host "Python $($py.Version) ($($py.Command) $($py.Prefix -join ' '))" -ForegroundColor Green
$venv = Join-Path $Root '.build-venv'
$venvPython = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
  & $py.Command @($py.Prefix + @('-m', 'venv', $venv))
  if ($LASTEXITCODE -ne 0) { throw 'A virtualis kornyezet letrehozasa nem sikerult.' }
}
& $venvPython -m pip install --disable-pip-version-check -q -r 'build\requirements-build.txt'
if ($LASTEXITCODE -ne 0) { throw 'A Python-csomagok telepitese nem sikerult.' }
if (-not (Test-Path 'assets\icon.ico')) { & $venvPython 'build\make_icon.py' }

if (-not $SkipTests) {
  Write-Host 'Automatikus tesztek...' -ForegroundColor Cyan
  Push-Location 'tests'
  try {
    & $venvPython -m unittest discover -s .
    if ($LASTEXITCODE -ne 0) { throw 'A tesztek hibat jeleztek; a build leallt.' }
  } finally { Pop-Location }
}

$parts = ($Version.Split('.') + @('0', '0', '0', '0'))[0..3] -join ', '
$dotted = ($Version.Split('.') + @('0', '0', '0', '0'))[0..3] -join '.'
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($parts), prodvers=($parts), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040E04B0', [
      StringStruct('CompanyName', 'YTDLP Studio contributors'),
      StringStruct('FileDescription', 'YTDLP Studio - video- es hangletolto'),
      StringStruct('FileVersion', '$dotted'),
      StringStruct('InternalName', 'YTDLPStudio'),
      StringStruct('LegalCopyright', 'MIT License'),
      StringStruct('OriginalFilename', 'YTDLPStudio.exe'),
      StringStruct('ProductName', 'YTDLP Studio'),
      StringStruct('ProductVersion', '$Version')])]),
    VarFileInfo([VarStruct('Translation', [0x040E, 1200])])
  ]
)
"@ | Set-Content -Path (Join-Path $Cache 'version_info.txt') -Encoding UTF8

Write-Host 'PyInstaller (onedir)...' -ForegroundColor Cyan
# Tiszta munkamappába épít: a ZIP-be így sosem kerül felhasználói adat (data\),
# és a dist\YTDLPStudio akkor is megmarad, ha éppen fut belőle a program.
$StageRoot = Join-Path $Cache 'stage'
$Stage = Join-Path $StageRoot 'YTDLPStudio'
if (Test-Path $StageRoot) { Remove-Item $StageRoot -Recurse -Force }
& $venvPython -m PyInstaller --noconfirm --clean --log-level WARN --distpath $StageRoot --workpath (Join-Path $Cache 'pyinstaller') 'build\YTDLPStudio.spec'
if ($LASTEXITCODE -ne 0) { throw 'A PyInstaller-forditas nem sikerult.' }
if (-not (Test-Path (Join-Path $Stage 'YTDLPStudio.exe'))) { throw 'Nem keszult el a YTDLPStudio.exe' }

# --------------------------------------------------------------------------
# Portable mappa összeállítása
# --------------------------------------------------------------------------
New-Item -ItemType Directory -Force (Join-Path $Stage 'bin'), (Join-Path $Stage 'licenses') | Out-Null
foreach ($tool in 'yt-dlp', 'ffmpeg', 'ffprobe', 'deno') { Copy-Item (Join-Path $Bin "$tool.exe") (Join-Path $Stage 'bin') -Force }
Get-ChildItem 'docs\licenses' -File | Where-Object { $_.Name -ne 'pillow-MIT-CMU.txt' } | Copy-Item -Destination (Join-Path $Stage 'licenses') -Force
$ffLicenseCached = Join-Path $Cache 'ffmpeg-distribution-LICENSE.txt'
if (Test-Path $ffLicenseCached) { Copy-Item $ffLicenseCached (Join-Path $Stage 'licenses') -Force }
Copy-Item 'README.md', 'CHANGELOG.md' $Stage -Force
$releasePage = "https://github.com/X1wer/YTDLP-Studio/releases/tag/v$Version"
if ($FFmpegInfo) {
  $srcLines = foreach ($src in $FFmpegSource) { "  - $(Split-Path $src.File -Leaf)   (SHA-256: $($src.Sha))" }
  $sourceText = @"
FFmpeg – a bin\ffmpeg.exe és a bin\ffprobe.exe forráskódja / source code
=========================================================================

Változat / version: $($FFmpegInfo.Version), win64-gpl (static)
Build: https://github.com/$FFmpegRepo/releases/tag/$($FFmpegInfo.Tag)
Licenc / license: GNU GPL v3 (gpl-3.0.txt)

MAGYAR
A forrás ugyanott érhető el, ahonnan ezt a csomagot letöltötted – a YTDLP Studio $Version
kiadási oldalán, a csomag mellett:
  $releasePage
$($srcLines -join "`n")
Az első az FFmpeg forrása pontosan a build commitjánál:
  $($FFmpegInfo.Commit)   (eredeti: https://github.com/FFmpeg/FFmpeg/tree/$($FFmpegInfo.Commit))
A második a build teljes receptje (szkriptek, beállítások, javítások) a build commitjánál:
  $($FFmpegInfo.Recipe)   (eredeti: https://github.com/$FFmpegRepo/tree/$($FFmpegInfo.Recipe))
A beépített könyvtárak (pl. x264, x265, libvpx, opus, lame) forrásának tárolója és pontos
commitja a recept scripts.d mappájában, a SCRIPT_REPO és SCRIPT_COMMIT soroknál áll.
Ha az FFmpeget a programban frissítetted (Eszközök és frissítés), az új változatot a program
közvetlenül az FFmpeg-Builds kiadásából töltötte le; annak forrása ott, a kiadás commitjánál érhető el.

ENGLISH
The source is available from the same place you downloaded this package – the YTDLP Studio
$Version release page, next to the package (see the files listed above): the FFmpeg source at the
exact commit of the build, and the complete build recipe (scripts, settings, patches) at the exact
commit used. The repository and exact commit of every built-in library (e.g. x264, x265, libvpx,
opus, lame) are given in the recipe's scripts.d folder (SCRIPT_REPO and SCRIPT_COMMIT lines).
If you updated FFmpeg inside the app (Tools and updates), the new version was downloaded directly
from the FFmpeg-Builds release; its source is available there, at that release's commit.
"@
} else {
  $line = (& (Join-Path $Bin 'ffmpeg.exe') -version 2>$null | Select-Object -First 1)
  $sourceText = "FFmpeg forrása / source: helyi (offline) build – $line`nA kiadott csomagokban a pontos forrás a kiadási oldalon: https://github.com/X1wer/YTDLP-Studio/releases`n"
}
$sourceText.Replace("`r`n", "`n").Replace("`n", "`r`n") | Set-Content (Join-Path $Stage 'licenses\FFmpeg-SOURCE.txt') -Encoding UTF8 -NoNewline
foreach ($tool in 'yt-dlp', 'ffmpeg', 'deno') {
  $exe = Join-Path $Bin "$tool.exe"
  $flag = if ($tool -eq 'ffmpeg') { '-version' } else { '--version' }
  $line = (& $exe $flag 2>$null | Select-Object -First 1)
  $versions["$tool (futtatva)"] = "$line"
}
$versions['Build ideje'] = (Get-Date -Format 'yyyy-MM-dd HH:mm')
($versions.GetEnumerator() | ForEach-Object { "$($_.Key): $($_.Value)" }) | Set-Content (Join-Path $Stage 'VERSIONS.txt') -Encoding UTF8

$zip = Join-Path $Dist "YTDLPStudio-$Version-Windows-x64-portable.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Write-Host 'ZIP keszitese...' -ForegroundColor Cyan
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
# A bejegyzésnevekben '/' álljon (ZIP-szabvány): a Windows PowerShell 5.1 CreateFromDirectory-ja '\'-t írna,
# amit nem minden kicsomagoló ért. Az eredmény ugyanaz a szerkezet: egy YTDLPStudio/ főmappa.
$stream = [System.IO.File]::Open($zip, [System.IO.FileMode]::CreateNew)
try {
  $archive = New-Object System.IO.Compression.ZipArchive($stream, [System.IO.Compression.ZipArchiveMode]::Create)
  try {
    $base = (Resolve-Path -LiteralPath $StageRoot).Path.TrimEnd('\') + '\'
    foreach ($file in Get-ChildItem -LiteralPath $Stage -Recurse -File -Force | Sort-Object FullName) {
      $entryName = $file.FullName.Substring($base.Length).Replace('\', '/')
      [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $file.FullName, $entryName, [System.IO.Compression.CompressionLevel]::Optimal)
    }
  } finally { $archive.Dispose() }
} finally { $stream.Dispose() }
$check = [System.IO.Compression.ZipFile]::OpenRead($zip)
try {
  $bad = @($check.Entries | Where-Object { $_.FullName.Contains('\') -or -not $_.FullName.StartsWith('YTDLPStudio/') })
  if ($bad.Count -gt 0) { throw "Hibas ZIP-bejegyzesnev: $($bad[0].FullName)" }
  if (-not ($check.Entries | Where-Object { $_.FullName -eq 'YTDLPStudio/YTDLPStudio.exe' })) { throw 'A ZIP-bol hianyzik a YTDLPStudio.exe' }
  Write-Host "  $($check.Entries.Count) fajl, szabvanyos '/' utvonalakkal" -ForegroundColor Green
} finally { $check.Dispose() }
$hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLower()
"$hash  $(Split-Path $zip -Leaf)" | Set-Content "$zip.sha256" -Encoding ASCII

# dist\YTDLPStudio frissítése a felhasználói data\ mappa megőrzésével.
$exePath = Join-Path $AppDir 'YTDLPStudio.exe'
$running = @(Get-Process YTDLPStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exePath })
if ($running.Count -gt 0) {
  Write-Warning "A dist\YTDLPStudio mappabol eppen fut a program, ezert az a mappa nem frissult. Zard be, es futtasd ujra a buildet (-OfflineTools -SkipTests), vagy csomagold ki a ZIP-et."
  $published = $false
} else {
  $keep = Join-Path $Cache 'data-keep'
  if (Test-Path $keep) { Remove-Item $keep -Recurse -Force }
  if (Test-Path (Join-Path $AppDir 'data')) { Move-Item (Join-Path $AppDir 'data') $keep }
  if (Test-Path $AppDir) { Remove-Item $AppDir -Recurse -Force }
  Copy-Item $Stage $AppDir -Recurse
  if (Test-Path $keep) { Move-Item $keep (Join-Path $AppDir 'data') }
  $published = $true
}

$size = '{0:N0} MB' -f ((Get-Item $zip).Length / 1MB)
Write-Host ''
if ($published) { Write-Host "KESZ: $AppDir" -ForegroundColor Green }
Write-Host "ZIP:  $zip ($size)" -ForegroundColor Green
Write-Host "SHA-256: $hash"
foreach ($src in $FFmpegSource) { Write-Host "FFmpeg-forras: $($src.File)" -ForegroundColor Green }
