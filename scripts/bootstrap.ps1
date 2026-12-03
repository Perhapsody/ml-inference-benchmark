[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot

$launcher = $null
foreach ($commandName in @("py", "python")) {
    $candidate = Get-Command $commandName -ErrorAction SilentlyContinue
    if ($null -eq $candidate) {
        continue
    }
    try {
        & $candidate.Source -c "import sys; print(sys.executable)" 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            $launcher = $candidate
            break
        }
    }
    catch {
        continue
    }
}
if ($null -eq $launcher) {
    throw "Python 3.11+ was not found. Install it from https://www.python.org/downloads/windows/, enable 'Add python.exe to PATH', reopen PowerShell, and rerun this script."
}

if (-not (Test-Path -LiteralPath ".venv\Scripts\python.exe")) {
    & $launcher.Source -m venv .venv
}

$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
& $venvPython -c "import sys; assert sys.version_info >= (3, 11), 'Python 3.11+ is required'"
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -e ".[dev]"

Write-Host ""
Write-Host "Environment ready. Start the server with .\scripts\run_server.ps1"
