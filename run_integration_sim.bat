@echo off
title DLP-lite Integration Simulator (n8n + LangFlow)
cd /d "%~dp0backend"
echo ==============================================
echo Iniciando simulador de integraciones (n8n + LangFlow)
echo Escucha en http://127.0.0.1:7860
echo ==============================================
".\.venv\Scripts\python.exe" -m app.integrations.sim.server
pause
