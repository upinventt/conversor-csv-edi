@echo off
chcp 65001 >nul
title CSV para EDI - Gerador de EXE
color 0B

echo.
echo  ╔══════════════════════════════════════════════════════════╗
echo  ║        CSV → EDI Converter  -  Gerador de .EXE          ║
echo  ╚══════════════════════════════════════════════════════════╝
echo.

:: ── Verifica Python ────────────────────────────────────────────────────────
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo  [ERRO] Python nao encontrado no PATH.
    echo.
    echo  Instale o Python 3.8+ em https://www.python.org/downloads/
    echo  IMPORTANTE: Marque a opcao "Add Python to PATH" durante a instalacao.
    echo.
    pause
    exit /b 1
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo  [OK] Python %PYVER% encontrado.

:: ── Instala / atualiza pip ──────────────────────────────────────────────────
echo.
echo  [1/3] Atualizando pip...
python -m pip install --upgrade pip --quiet
if %ERRORLEVEL% neq 0 (
    echo  [AVISO] Nao foi possivel atualizar o pip. Continuando...
)

:: ── Instala PyInstaller ─────────────────────────────────────────────────────
echo  [2/3] Instalando PyInstaller...
python -m pip install pyinstaller --quiet
if %ERRORLEVEL% neq 0 (
    echo  [ERRO] Falha ao instalar PyInstaller.
    pause
    exit /b 1
)
echo  [OK] PyInstaller instalado.

:: ── Gera o .exe ─────────────────────────────────────────────────────────────
echo  [3/3] Compilando csv_to_edi.exe ...
echo.

pyinstaller ^
    --onefile ^
    --windowed ^
    --name "CSV_para_EDI" ^
    --icon NONE ^
    --clean ^
    csv_to_edi.py

if %ERRORLEVEL% neq 0 (
    echo.
    echo  [ERRO] Falha na compilacao. Verifique as mensagens acima.
    pause
    exit /b 1
)

:: ── Resultado ───────────────────────────────────────────────────────────────
echo.
echo  ╔══════════════════════════════════════════════════════════╗
echo  ║  ✔  EXE gerado com sucesso!                              ║
echo  ║                                                          ║
echo  ║  Arquivo: dist\CSV_para_EDI.exe                          ║
echo  ║                                                          ║
echo  ║  Copie apenas o .exe para qualquer maquina Windows       ║
echo  ║  sem precisar instalar Python.                           ║
echo  ╚══════════════════════════════════════════════════════════╝
echo.

:: Abre a pasta dist automaticamente
if exist dist\ (
    explorer dist
)

pause
