[CmdletBinding()]
param(
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Virtual environment not found. Run .\scripts\bootstrap.ps1 first."
}
Set-Location -LiteralPath $projectRoot
& $python -m uvicorn inference_benchmark.app:app --host 127.0.0.1 --port $Port
