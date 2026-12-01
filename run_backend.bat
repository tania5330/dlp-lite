@echo off
title DLP-lite Backend
cd /d "%~dp0backend"
echo ==============================================
echo Iniciando DLP-lite Backend (FastAPI + Uvicorn)
echo ==============================================
call .\.venv\Scripts\activate.bat
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
pause
