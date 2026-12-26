# No machine-wide installation. Extract only the verified, pinned portable build.
param([switch]$Offline)
$ErrorActionPreference = 'Stop'
$base = Join-Path (Split-Path $PSScriptRoot -Parent) '.runtime'
$package = 'FreeCAD_26.3-Windows-x86_64'
$archive = Join-Path $base "$package.7z"
$hash = '097f7bb05e43770583599ed9f079ae3a70649be23a776fa7c426cb33c3413a5a'
New-Item -Path $base -ItemType Directory -Force | Out-Null
if (-not (Test-Path -LiteralPath $archive)) {
    if ($Offline -or (Test-Path -LiteralPath (Join-Path $base 'offline-only'))) {
        throw "Offline setup requires the original pinned runtime archive at $archive"
    }
    & curl.exe -fLsS --retry 3 -o "$archive.part" "https://github.com/FreeCAD/FreeCAD/releases/download/26.3/$package.7z"
    if ($LASTEXITCODE -ne 0) { throw "Portable runtime download failed" }
    Move-Item -LiteralPath "$archive.part" -Destination $archive
}
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $hash) {
    throw "Invalid runtime archive. Check $archive before retrying."
}
$target = Join-Path $base $package
if (-not (Test-Path -LiteralPath $target)) {
    $stage = Join-Path $base ([guid]::NewGuid().ToString())
    New-Item -Path $stage -ItemType Directory | Out-Null
    & tar.exe -xf $archive -C $stage
    if ($LASTEXITCODE -ne 0) { throw "Extraction failed" }
    Move-Item -LiteralPath (Join-Path $stage $package) -Destination $target
}
& (Join-Path $target 'bin\python.exe') -Es -c "import sys; print(sys.version)"
if ($LASTEXITCODE -ne 0) { throw 'Runtime check failed' }
