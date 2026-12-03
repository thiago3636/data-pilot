@echo off
chcp 65001 >nul
title Data Pilot
cd /d "%~dp0"

echo ============================================
echo   Data Pilot - iniciando
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [ERRO] Python nao encontrado.
  echo Instale pelo site python.org e marque "Add Python to PATH" na instalacao.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\activate.bat" (
  echo [1/3] Criando ambiente virtual...
  python -m venv .venv
  if errorlevel 1 ( echo [ERRO] Falha ao criar o ambiente virtual. & pause & exit /b 1 )
)
call ".venv\Scripts\activate.bat"

if not exist ".venv\instalado.ok" (
  echo [2/3] Instalando bibliotecas - pode levar alguns minutos...
  python -m pip install --upgrade pip -q
  pip install -r requirements.txt -q
  if errorlevel 1 ( echo [ERRO] Falha na instalacao das bibliotecas. & pause & exit /b 1 )
  echo ok> ".venv\instalado.ok"
)

if not exist ".env" (
  echo.
  echo [3/3] Configuracao do Chat
  echo Cole a sua chave do OpenRouter - comeca com sk-or-v1- - e pressione Enter.
  echo Para usar so o Painel, apenas pressione Enter.
  set /p OR_KEY="Chave: "
  setlocal EnableDelayedExpansion
  (
    echo OPENROUTER_API_KEY=!OR_KEY!
    echo OPENROUTER_MODEL=openrouter/free
  ) > .env
  endlocal
  echo Arquivo .env criado.
)

echo.
echo Abrindo o Data Pilot no navegador. Para encerrar, feche esta janela.
echo.
streamlit run app.py
pause
