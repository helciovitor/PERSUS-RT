@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Conversor DBC - SIA-SUS

echo ==============================================================
echo  CONVERSOR E UNIFICADOR DBC - SIA-SUS
echo ==============================================================
echo.

where py >nul 2>nul
if errorlevel 1 (
  echo O Python Launcher ^(comando py^) nao foi encontrado.
  echo Instale o Python 3.14 em https://www.python.org/downloads/
  echo Marque as opcoes para instalar o Python Launcher e adicionar ao PATH.
  pause
  exit /b 1
)

py -3.14 --version >nul 2>nul
if errorlevel 1 (
  echo Python 3.14 nao encontrado.
  echo.
  echo Seu computador esta usando Python 3.15, que ainda nao e compativel
  echo com a versao atual do PySUS. Nao precisa desinstalar o Python 3.15.
  echo Instale o Python 3.14 em https://www.python.org/downloads/
  echo Depois, execute este arquivo novamente.
  echo.
  pause
  exit /b 1
)

echo Usando:
py -3.14 --version

echo.
echo Atualizando ferramentas de instalacao...
py -3.14 -m pip install --upgrade pip setuptools wheel
if errorlevel 1 (
  echo.
  echo Falha ao atualizar o pip. Verifique sua conexao com a internet.
  pause
  exit /b 1
)

echo.
echo Instalando PySUS compativel com Python 3.14...
py -3.14 -m pip install --upgrade "pysus>=2.12.4,<3.0"
if errorlevel 1 (
  echo.
  echo Nao foi possivel instalar o PySUS.
  echo Copie o erro exibido acima e envie para suporte.
  pause
  exit /b 1
)

echo.
echo Iniciando conversao...
echo.
py -3.14 unir_dbc_sia.py
pause
