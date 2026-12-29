@echo off
rem Clique duas vezes neste arquivo para abrir o Inventário de Brincos no Windows.
rem Com a palavra "preparar" depois do nome, só instala o que falta e não abre o programa.
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Inventário de Brincos
set "VENV_PYTHON=.venv\Scripts\python.exe"

if exist "%VENV_PYTHON%" goto dependencias

set "PYTHON=%INVENTARIO_PYTHON%"
if defined PYTHON goto conferir_versao
set "PYTHON=py"
py -c "import sys" >nul 2>nul && goto conferir_versao
set "PYTHON=python"
python -c "import sys" >nul 2>nul && goto conferir_versao
echo O Python não está instalado. Baixe em https://www.python.org/downloads/ e instale.
goto falhou

:conferir_versao
"%PYTHON%" -c "import sys; sys.exit(sys.version_info < (3, 10))"
if errorlevel 1 (
  echo É preciso o Python 3.10 ou mais novo: https://www.python.org/downloads/
  goto falhou
)
echo Preparando na primeira execução...
"%PYTHON%" -m venv .venv
if errorlevel 1 (
  echo Não foi possível criar o ambiente.
  goto falhou
)

:dependencias
rem confere toda vez: uma instalação interrompida é refeita
"%VENV_PYTHON%" -c "import bleak, webview, serial, clr" >nul 2>nul && goto abrir
echo Instalando o que o programa precisa. Leva alguns minutos, só na primeira vez...
"%VENV_PYTHON%" -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo Falha ao instalar. Confira a internet e tente de novo.
  goto falhou
)

:abrir
if "%~1"=="preparar" exit /b 0
echo O programa está abrindo. Não feche esta janela enquanto usa o programa.
"%VENV_PYTHON%" -m inventario
if errorlevel 1 goto falhou
exit /b 0

:falhou
if not "%~1"=="preparar" pause
exit /b 1
