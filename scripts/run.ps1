$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$venvPath = Join-Path $root '.venv'
$python = Join-Path $venvPath 'Scripts\python.exe'
$backendPath = Join-Path $root 'backend'
$frontendPath = Join-Path $root 'frontend'

if (-not (Test-Path $python)) {
    & py -3.12 -m venv $venvPath
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m pip install --no-cache-dir -r (Join-Path $backendPath 'requirements.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$envPath = Join-Path $backendPath '.env'
if (-not (Test-Path $envPath)) {
    Copy-Item (Join-Path $backendPath '.env.example') $envPath
}

if (-not (Test-Path (Join-Path $frontendPath 'dist'))) {
    if (-not (Test-Path (Join-Path $frontendPath 'node_modules'))) {
        & npm.cmd --prefix $frontendPath ci
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    & npm.cmd --prefix $frontendPath run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Push-Location $backendPath
& $python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
$exitCode = $LASTEXITCODE
Pop-Location
exit $exitCode
