@echo off
setlocal
cd /d "%~dp0PROGRAMA"
if not exist ".venv\Scripts\python.exe" (
  echo Execute INSTALAR_AMBIENTE_DESENVOLVIMENTO.bat primeiro (somente para publicar via Git).
  pause
  exit /b 1
)
echo Este comando prepara e publica SOMENTE o acervo de manuscrito selecionado.
echo O repositorio ESCRIBA e PUBLICO. Nao selecione pastas com outros documentos.
".venv\Scripts\python.exe" popular_acervo.py --publicar
if errorlevel 1 (pause & exit /b 1)
".venv\Scripts\python.exe" retroativo_main.py
if errorlevel 1 pause
