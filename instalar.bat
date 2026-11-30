@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo QA Infrastructure Monitor - Instalacao
echo ==========================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python nao foi encontrado. Instale Python 3.12 ou superior e marque "Add Python to PATH".
  pause
  exit /b 1
)
py -3 -m venv .venv
if errorlevel 1 (
  echo Falha ao criar ambiente virtual.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo Falha ao instalar dependencias. Verifique sua conexao e tente novamente.
  pause
  exit /b 1
)
if not exist data mkdir data
echo.
echo Instalacao concluida. Execute iniciar.bat.
pause
