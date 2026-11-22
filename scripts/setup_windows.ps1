# Repo Janitor setup for Windows (PowerShell). Creates .venv, installs pinned dependencies, copies config templates.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$py = if ($env:PYTHON) { $env:PYTHON } else { "python" }
& $py -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.10+ is required" }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "git is required" }
& $py -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip | Out-Null
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (-not (Test-Path config\settings.yaml)) { Copy-Item config\settings.example.yaml config\settings.yaml }
if (-not (Test-Path config\repositories.yaml)) { Copy-Item config\repositories.example.yaml config\repositories.yaml }
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Write-Host ""
Write-Host "Repo Janitor installed. Next steps:"
Write-Host "  1. Edit .env (GEMINI_API_KEY), config\settings.yaml (llm.model) and config\repositories.yaml"
Write-Host "  2. .\.venv\Scripts\Activate.ps1; python -m app.main --validate-config"
Write-Host "  3. python -m app.main --dry-run"
