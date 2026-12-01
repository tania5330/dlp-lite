@echo off
title DLP-lite Migraciones (Alembic)
cd /d "%~dp0backend"
echo ==============================================
echo Aplicando migraciones (Alembic + rol administrador)
echo ==============================================
call .\.venv\Scripts\activate.bat
rem Las migraciones requieren DDL, por lo que se ejecutan con el rol
rem administrador. Estas variables de entorno tienen precedencia sobre .env.
set POSTGRES_USER=postgres
set POSTGRES_PASSWORD=5330
alembic upgrade head
pause
