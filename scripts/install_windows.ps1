# Instalador do LRC Studio para Windows 10/11 (64 bits).
# Verifica/instala o Python, cria o .venv, instala PySide6 e PyInstaller,
# gera o executavel, copia para a pasta do usuario e cria os atalhos.
# Uso: clique em instalar.bat na raiz do projeto.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
} catch {}

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host ""
Write-Host "============================================================"
Write-Host "  LRC Studio - instalador para Windows"
Write-Host "============================================================"
Write-Host ""

function Get-PythonVersion {
    param([string]$Exe)
    try {
        $output = & $Exe -c "import sys; print('%d.%d' % (sys.version_info[0], sys.version_info[1]))" 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $output) { return $null }
        $text = ($output | Select-Object -First 1).ToString().Trim()
        if ($text -match '^(\d+)\.(\d+)$') {
            $major = [int]$Matches[1]
            $minor = [int]$Matches[2]
            if ($major -gt 3 -or ($major -eq 3 -and $minor -ge 10)) { return $text }
        }
    } catch {}
    return $null
}

function Find-Python {
    $candidates = New-Object System.Collections.Generic.List[string]

    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($ver in @("3.12", "3.11", "3.13", "3.10", "3")) {
            try {
                $found = & py "-$ver" -c "import sys; print(sys.executable)" 2>$null
                if ($LASTEXITCODE -eq 0 -and $found) {
                    $line = ($found | Select-Object -First 1).ToString().Trim()
                    if ($line) { $candidates.Add($line) }
                }
            } catch {}
        }
    }

    foreach ($cmd in @("python", "python3")) {
        $foundCmd = Get-Command $cmd -ErrorAction SilentlyContinue
        if ($foundCmd -and $foundCmd.Source) { $candidates.Add($foundCmd.Source) }
    }

    $local = $env:LOCALAPPDATA
    if ($local) {
        foreach ($ver in @("Python314", "Python313", "Python312", "Python311", "Python310")) {
            $candidates.Add((Join-Path $local "Programs\Python\$ver\python.exe"))
        }
    }
    foreach ($ver in @("Python314", "Python313", "Python312", "Python311", "Python310")) {
        $candidates.Add("C:\$ver\python.exe")
    }

    $preferred = @()
    $others = @()
    foreach ($raw in $candidates) {
        if (-not $raw) { continue }
        $cand = $raw
        if (-not (Test-Path -LiteralPath $cand)) {
            $cmd = Get-Command $cand -ErrorAction SilentlyContinue
            if (-not $cmd -or -not $cmd.Source) { continue }
            $cand = $cmd.Source
        }
        if ($cand -match 'Python312') { $preferred += $cand } else { $others += $cand }
    }

    foreach ($cand in ($preferred + $others)) {
        $version = Get-PythonVersion $cand
        if ($version) {
            return @{ Path = $cand; Version = $version }
        }
    }
    return $null
}

function Install-Python {
    Write-Host "[1/5] Python 3.10+ nao encontrado. Instalando o Python 3.12..." -ForegroundColor Yellow

    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Host "      Tentando instalar pelo winget..."
        try {
            & winget install --id Python.Python.3.12 --exact --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Host
        } catch {
            Write-Host "      winget nao conseguiu instalar; tentando o instalador oficial..." -ForegroundColor DarkYellow
        }
        Start-Sleep -Seconds 2
        $python = Find-Python
        if ($python) { return $python }
    }

    Write-Host "      Baixando o instalador oficial do Python 3.12.10..."
    $url = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
    $installer = Join-Path $env:TEMP "lrcstudio-python-3.12.10-amd64.exe"
    Invoke-WebRequest -Uri $url -OutFile $installer -UseBasicParsing
    Write-Host "      Executando o instalador do Python (pode levar alguns minutos)..."
    $process = Start-Process -FilePath $installer -ArgumentList @("/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_launcher=1", "Include_pip=1") -Wait -PassThru
    Remove-Item -LiteralPath $installer -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2

    foreach ($dir in @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312"),
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\Scripts")
    )) {
        if ((Test-Path -LiteralPath $dir) -and ($env:Path -notlike "*$dir*")) {
            $env:Path = "$dir;$env:Path"
        }
    }

    $python = Find-Python
    if (-not $python) {
        throw "Nao foi possivel instalar o Python automaticamente. Instale o Python 3.12 de https://www.python.org/downloads/ e execute o instalar.bat novamente."
    }
    return $python
}

$python = Find-Python
if ($python) {
    Write-Host "[1/5] Python $($python.Version) encontrado: $($python.Path)" -ForegroundColor Green
} else {
    $python = Install-Python
    Write-Host "[1/5] Python $($python.Version) instalado: $($python.Path)" -ForegroundColor Green
}

Write-Host "[2/5] Preparando o ambiente virtual (.venv)..."
$venvDir = Join-Path $root ".venv"
$venvPy = Join-Path $venvDir "Scripts\python.exe"
$venvOk = $false
if (Test-Path -LiteralPath $venvPy) {
    if (Get-PythonVersion $venvPy) { $venvOk = $true }
}
if (-not $venvOk) {
    if (Test-Path -LiteralPath $venvDir) {
        Write-Host "      Recriando o .venv..."
        Remove-Item -Recurse -Force $venvDir
    }
    & $python.Path -m venv $venvDir
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPy)) {
        throw "Nao foi possivel criar o ambiente virtual .venv."
    }
}

& $venvPy -m pip install --upgrade pip --disable-pip-version-check --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "      aviso: nao foi possivel atualizar o pip; continuando com a versao atual..." -ForegroundColor DarkYellow
}

Write-Host "[3/5] Verificando/instalando as dependencias (PySide6, PyInstaller)..."
& $venvPy -m pip install -r (Join-Path $root "requirements-build.txt") --disable-pip-version-check
if ($LASTEXITCODE -ne 0) {
    throw "Falha ao instalar as dependencias. Verifique sua conexao com a internet e tente novamente."
}

Write-Host "[4/5] Gerando o executavel..."
& (Join-Path $root "scripts\build.ps1")
$built = Join-Path $root "dist\LRC Studio.exe"
if (-not (Test-Path -LiteralPath $built)) {
    throw "O executavel nao foi encontrado em dist\LRC Studio.exe."
}

Write-Host "[5/5] Instalando e criando os atalhos..."
$installDir = Join-Path $env:LOCALAPPDATA "Programs\LRC Studio"
$installedExe = Join-Path $installDir "LRC Studio.exe"
New-Item -ItemType Directory -Path $installDir -Force | Out-Null

$running = Get-Process -Name "LRC Studio" -ErrorAction SilentlyContinue
if ($running) {
    Write-Host "      Fechando o LRC Studio que esta aberto para atualizar o executavel..."
    $running | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 800
}

try {
    Copy-Item -LiteralPath $built -Destination $installedExe -Force
} catch {
    throw "Nao foi possivel copiar o executavel. Feche o LRC Studio e tente novamente. Detalhe: $($_.Exception.Message)"
}
if (-not (Test-Path -LiteralPath $installedExe)) {
    throw "Nao foi possivel instalar o executavel em $installedExe."
}

$shell = New-Object -ComObject WScript.Shell

function New-LrcShortcut {
    param([string]$Folder, [string]$FileName)
    if (-not $Folder) { return $null }
    if (-not (Test-Path -LiteralPath $Folder)) {
        New-Item -ItemType Directory -Path $Folder -Force | Out-Null
    }
    $path = Join-Path $Folder $FileName
    $shortcut = $shell.CreateShortcut($path)
    $shortcut.TargetPath = $installedExe
    $shortcut.WorkingDirectory = $installDir
    $shortcut.IconLocation = "$installedExe,0"
    $shortcut.Description = "Criar letras .lrc simples ou sincronizadas"
    $shortcut.Save()
    return $path
}

$desktopShortcut = New-LrcShortcut -Folder ([Environment]::GetFolderPath("Desktop")) -FileName "LRC Studio.lnk"
$menuShortcut = New-LrcShortcut -Folder ([Environment]::GetFolderPath("Programs")) -FileName "LRC Studio.lnk"

Write-Host ""
Write-Host "============================================================"
Write-Host "  Instalacao concluida!" -ForegroundColor Green
Write-Host "============================================================"
Write-Host "Executavel: $installedExe"
if ($desktopShortcut) {
    Write-Host "Atalho na Area de Trabalho: $desktopShortcut"
}
if ($menuShortcut) {
    Write-Host "Atalho no Menu Iniciar: $menuShortcut"
}
Write-Host ""
write-host "Abra o LRC Studio pelo icone na Area de Trabalho." -ForegroundColor Cyan
Write-Host ""
