@echo off
setlocal
cd /d "%~dp0PROGRAMA"
if not exist ".venv\Scripts\python.exe" (
  echo Instale primeiro com INSTALAR_WINDOWS.bat na raiz do ESCRIBA.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller || goto erro
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --name ESCRIBA_Investigador --add-data "escriba/catalogo_escritas.json;escriba" retroativo_main.py || goto erro
"dist\ESCRIBA_Investigador\ESCRIBA_Investigador.exe" --help || goto erro
echo Executavel gerado em PROGRAMA\dist\ESCRIBA_Investigador.
echo Preserve a pasta inteira ao copiar o executavel.
pause
exit /b 0
:erro
echo Compilacao ou teste inicial falhou. Veja os detalhes acima.
pause
exit /b 1
