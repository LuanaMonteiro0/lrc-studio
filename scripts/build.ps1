# Gera o executável "LRC Studio.exe" em dist\ usando PyInstaller.
# Uso (na pasta lrc-studio):  powershell -ExecutionPolicy Bypass -File scripts\build.ps1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    $candidate = Get-Command python -ErrorAction SilentlyContinue
    if (-not $candidate) {
        throw "Python nao encontrado. Crie o .venv e instale requirements-dev.txt."
    }
    $python = $candidate.Source
}

& $python "scripts\make_icon.py"
if ($LASTEXITCODE -ne 0) { throw "Falha ao gerar o icone." }

# Caminhos absolutos: com --specpath em build\, o PyInstaller resolve --icon a partir da pasta do .spec.
$entry = Join-Path $root "lrc_studio.py"
$icon = Join-Path $root "assets\icon.ico"

& $python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name "LRC Studio" `
    --icon $icon `
    --distpath (Join-Path $root "dist") `
    --workpath (Join-Path $root "build") `
    --specpath (Join-Path $root "build") `
    $entry
if ($LASTEXITCODE -ne 0) { throw "Falha no empacotamento com PyInstaller." }

Write-Host ""
Write-Host "Executavel gerado em: $(Join-Path $root 'dist\LRC Studio.exe')"
