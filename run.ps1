# Inicia o LRC Studio usando o .venv, o executavel gerado ou o Python do sistema.
# Uso (na pasta lrc-studio):  powershell -ExecutionPolicy Bypass -File run.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$pythonw = Join-Path $PSScriptRoot ".venv\Scripts\pythonw.exe"
if (Test-Path $pythonw) {
    Start-Process -FilePath $pythonw -ArgumentList "-m", "lrcstudio" -WorkingDirectory $PSScriptRoot
    exit 0
}

$exe = Join-Path $PSScriptRoot "dist\LRC Studio.exe"
if (Test-Path $exe) {
    Start-Process -FilePath $exe -WorkingDirectory $PSScriptRoot
    exit 0
}

if (Get-Command py -ErrorAction SilentlyContinue) {
    Start-Process -FilePath "py" -ArgumentList "-3", "-m", "lrcstudio" -WorkingDirectory $PSScriptRoot
    exit 0
}

Write-Host "Python 3 nao encontrado. Para preparar o projeto, execute nesta pasta:"
Write-Host "  py -3 -m venv .venv"
Write-Host "  .venv\Scripts\python.exe -m pip install -r requirements.txt"
exit 1
