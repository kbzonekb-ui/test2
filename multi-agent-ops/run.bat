@echo off
echo ============================================
echo   Multi-Agent Ops System v1.0
echo   多Agent协同运营自动化系统
echo ============================================
echo.

cd /d "%~dp0"

if not exist "logs" mkdir logs
if not exist "data" mkdir data

echo [*] Installing dependencies...
pip install -r requirements.txt -q

echo [*] Starting server...
echo [*] Dashboard: http://localhost:8000
echo.

python main.py

pause
