@echo off
rem Sobe os tres servicos do StrategiFood, cada um em uma janela.
cd /d "%~dp0.."
set PY=%CD%\.venv\Scripts\python.exe
start "api-rest :8001" cmd /k "cd api-rest && "%PY%" manage.py runserver 127.0.0.1:8001"
start "api-soap :8002" cmd /k "cd api-soap && "%PY%" manage.py runserver 127.0.0.1:8002"
start "gateway :8000"  cmd /k "cd gateway && "%PY%" manage.py runserver 0.0.0.0:8000"
