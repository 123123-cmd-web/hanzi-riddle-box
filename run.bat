@echo off
chcp 65001 >nul
cd /d %~dp0
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv not found. Run the setup commands in DAY1.md first.
    pause
    exit /b 1
)
call ".venv\Scripts\activate.bat"
echo Starting FastAPI on http://127.0.0.1:8000/docs
python -m uvicorn main:app --reload --port 8000
pause
