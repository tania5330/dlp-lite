@echo off
title DLP-lite Redis
echo ==============================================
echo Iniciando Redis 8 (portable) para DLP-lite
echo ==============================================
cd /d "%~dp0tools\redis"
redis-server.exe --port 6379 --bind 127.0.0.1
pause
