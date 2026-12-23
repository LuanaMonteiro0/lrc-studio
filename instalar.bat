@echo off
setlocal
cd /d "%~dp0"

set "WINMAJOR="
for /f "tokens=4 delims=. " %%i in ('ver') do if not defined WINMAJOR set "WINMAJOR=%%i"

if defined WINMAJOR if %WINMAJOR% LSS 10 goto :unsupported
goto :check_arch

:unsupported
echo.
echo ============================================================
echo  LRC Studio - sistema nao compativel
echo ============================================================
echo.
echo O LRC Studio usa Python 3.10+ e Qt 6 (PySide6), que exigem
echo Windows 10 ou 11 de 64 bits.
echo O Windows 7/8 nao e compativel com essa tecnologia.
echo.
echo No notebook com Windows 7, uma alternativa e instalar o
echo Zorin OS (se o aparelho for de 64 bits) e usar o instalador
echo do Linux (instalar.sh).
echo.
pause
exit /b 1

:check_arch
if /i "%PROCESSOR_ARCHITECTURE%"=="x86" if /i not "%PROCESSOR_ARCHITEW6432%"=="AMD64" (
    echo.
    echo Este instalador precisa de Windows de 64 bits.
    echo.
    pause
    exit /b 1
)

where powershell >nul 2>nul
if errorlevel 1 (
    echo.
    echo PowerShell nao encontrado. Ele e necessario para instalar o LRC Studio.
    echo.
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install_windows.ps1"
if errorlevel 1 (
    echo.
    echo A instalacao falhou. Veja as mensagens acima.
    echo.
    pause
    exit /b 1
)

echo.
pause
exit /b 0
