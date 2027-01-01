param(
    [string]$KiCadCli
)

$ErrorActionPreference = "Stop"
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$schematic = Join-Path $repositoryRoot "unigib-mk14-clone.kicad_sch"
$outputDirectory = $PSScriptRoot

if (-not $KiCadCli) {
    $command = Get-Command "kicad-cli" -ErrorAction SilentlyContinue
    if ($command) {
        $KiCadCli = $command.Source
    }
}

if (-not $KiCadCli) {
    $defaultPaths = @(
        "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe",
        "C:\Program Files\KiCad\9.0\bin\kicad-cli.exe",
        "C:\Program Files\KiCad\8.0\bin\kicad-cli.exe"
    )

    $KiCadCli = $defaultPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
}

if (-not $KiCadCli -or -not (Test-Path $KiCadCli)) {
    throw "KiCad kicad-cli.exe was not found. Pass its path with -KiCadCli."
}

if (-not (Test-Path $schematic)) {
    throw "Schematic not found: $schematic"
}

New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null

$spiceOutput = Join-Path $outputDirectory "unigib-mk14-clone.cir"
$kicadOutput = Join-Path $outputDirectory "unigib-mk14-clone.net"

& $KiCadCli sch export netlist --format spice --output $spiceOutput $schematic
if ($LASTEXITCODE -ne 0) {
    throw "KiCad SPICE netlist export failed with exit code $LASTEXITCODE."
}

& $KiCadCli sch export netlist --format kicadsexpr --output $kicadOutput $schematic
if ($LASTEXITCODE -ne 0) {
    throw "KiCad S-expression netlist export failed with exit code $LASTEXITCODE."
}

Write-Host "Exported:"
Write-Host "  $spiceOutput"
Write-Host "  $kicadOutput"
