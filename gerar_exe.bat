@echo off
rem Gera dist\ColetorNFSe.exe (arquivo unico, sem instalar nada).
cd /d %~dp0
rem Compila num ambiente limpo (so o requirements.txt) para nao embutir pacotes alheios no .exe.
if not exist .venv\Scripts\python.exe (
  python -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
)
.venv\Scripts\python -m PyInstaller --noconfirm --clean --onefile --windowed --name ColetorNFSe ^
  --add-data "app.py;." ^
  --add-data ".streamlit\config.toml;.streamlit" ^
  --add-data "nfse\assets;nfse\assets" ^
  --collect-all streamlit --copy-metadata streamlit ^
  --collect-submodules nfse ^
  --collect-all reportlab ^
  --collect-all webview ^
  launcher.py
if errorlevel 1 (
  echo.
  echo ERRO: a geracao do .exe falhou. O arquivo em dist pode estar desatualizado.
  exit /b 1
)
echo.
echo Pronto: dist\ColetorNFSe.exe
