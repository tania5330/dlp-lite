@echo off
title DLP-lite Runner
echo ==============================================
echo Iniciando DLP-lite (Backend + Frontend)
echo ==============================================
start "DLP-lite Backend" cmd /k "%~dp0run_backend.bat"
timeout /t 3 /nobreak >nul
start "DLP-lite Frontend" cmd /k "%~dp0run_frontend.bat"
echo.
echo Servicios iniciados en ventanas independientes:
echo - Backend: http://127.0.0.1:8000 (Docs: http://127.0.0.1:8000/api/docs)
echo - Frontend: http://localhost:5173
echo.
