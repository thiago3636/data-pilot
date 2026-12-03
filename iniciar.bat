@echo off
chcp 65001 >nul
title Data Pilot
cd /d "%~dp0"

echo ============================================
echo   Data Pilot
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [ERRO] Python nao encontrado.
  echo Instale pelo site python.org e marque "Add Python to PATH" na instalacao.
  pause
  exit /b 1
)
python --version

if not exist ".venv\Scripts\activate.bat" (
  echo.
  echo [1/3] Criando ambiente virtual...
  python -m venv .venv
  if errorlevel 1 ( echo [ERRO] Falha ao criar o ambiente virtual. & pause & exit /b 1 )
  echo Ambiente criado.
)
call ".venv\Scripts\activate.bat"

if not exist ".venv\instalado.ok" (
  echo.
  echo [2/3] Instalando bibliotecas. Na primeira vez leva de 3 a 10 minutos.
  echo O progresso aparece abaixo - aguarde ate surgir "Instalacao concluida".
  echo.
  python -m pip install -r requirements.txt --progress-bar on --disable-pip-version-check
  if errorlevel 1 (
    echo.
    echo [ERRO] Falha na instalacao das bibliotecas.
    echo Se estiver na rede da empresa, o proxy/firewall pode estar bloqueando o pip.
    echo Tire um print desta janela e envie no chat.
    pause
    exit /b 1
  )
  echo ok> ".venv\instalado.ok"
  echo.
  echo Instalacao concluida.
)

if not exist ".env" (
  echo.
  echo [3/3] Configuracao do Chat
  echo Cole a sua chave do OpenRouter com o botao direito e pressione Enter.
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
echo Abrindo o Data Pilot no navegador em http://localhost:8501
echo Para encerrar, feche esta janela.
echo.
streamlit run app.py --browser.gatherUsageStats false
pause
