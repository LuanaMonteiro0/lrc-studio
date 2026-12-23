@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" -m lrcstudio
    exit /b 0
)

if exist "dist\LRC Studio.exe" (
    start "" "dist\LRC Studio.exe"
    exit /b 0
)

where py >nul 2>nul
if %errorlevel%==0 (
    start "" py -3 -m lrcstudio
    exit /b 0
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw -m lrcstudio
    exit /b 0
)

echo Python 3 nao encontrado. Para preparar o projeto, execute nesta pasta:
echo   py -3 -m venv .venv
echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
pause
exit /b 1
