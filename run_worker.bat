@echo off
title DLP-lite Celery Worker
cd /d "%~dp0backend"
echo ==============================================
echo Iniciando DLP-lite Celery Worker
echo ==============================================
call .\.venv\Scripts\activate.bat
celery -A app.workers.celery_app:celery_app worker --pool=solo --loglevel=info -Q default,scan,extract,detect,remediate,reports,dlq
pause
