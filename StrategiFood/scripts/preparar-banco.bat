@echo off
rem Cria ou atualiza o banco unico em database\ com tabelas, usuarios de teste e cardapio.
cd /d "%~dp0.."
set PY=%CD%\.venv\Scripts\python.exe
cd gateway  && "%PY%" manage.py migrate --noinput || exit /b 1
cd ..\api-rest && "%PY%" manage.py migrate --noinput || exit /b 1
cd ..\gateway  && "%PY%" manage.py criar_usuarios || exit /b 1
cd ..\api-rest && "%PY%" manage.py seed || exit /b 1
cd ..
