@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Ambiente nao instalado. Execute instalar.bat primeiro.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
set QAMONITOR_CONFIG=config/config.yaml
set QAMONITOR_DATA_DIR=data
echo QA Infrastructure Monitor iniciando...
echo Acesse: http://127.0.0.1:8000
start "" http://127.0.0.1:8000
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
