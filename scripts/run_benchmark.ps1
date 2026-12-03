[CmdletBinding()]
param(
    [string]$Config = "benchmark.toml"
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Virtual environment not found. Run .\scripts\bootstrap.ps1 first."
}
Set-Location -LiteralPath $projectRoot
& $python -m inference_benchmark.benchmark --config $Config --output-dir results
