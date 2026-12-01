@echo off
title DLP-lite Runner
echo ==============================================
echo Iniciando DLP-lite (Redis + Backend + Worker + Simulador + Frontend)
echo ==============================================
start "DLP-lite Redis" cmd /k "%~dp0run_redis.bat"
timeout /t 2 /nobreak >nul
start "DLP-lite Backend" cmd /k "%~dp0run_backend.bat"
start "DLP-lite Celery Worker" cmd /k "%~dp0run_worker.bat"
start "DLP-lite Integration Sim" cmd /k "%~dp0run_integration_sim.bat"
timeout /t 3 /nobreak >nul
start "DLP-lite Frontend" cmd /k "%~dp0run_frontend.bat"
echo.
echo Servicios iniciados en ventanas independientes:
echo - Redis: http://127.0.0.1:6379
echo - Backend: http://127.0.0.1:8000 (Docs: http://127.0.0.1:8000/api/docs)
echo - Frontend: http://localhost:5173
echo - Simulador n8n/LangFlow: http://127.0.0.1:7860
echo.
