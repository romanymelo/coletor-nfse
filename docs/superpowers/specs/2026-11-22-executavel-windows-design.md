# Executável único para Windows — Design curto

Data: 2026-11-22

**Por quê:** usar o programa em qualquer computador Windows sem instalar Python nem nada.

**Decidido com o usuário:** um único `ColetorNFSe.exe` (não instalador, não pasta .zip), abrindo a tela atual numa janela própria.

**Abordagens consideradas:** (1) atalho com Python instalado — exige Python; (2) instalador — exige instalar; (3) `.exe` único — escolhido (aceito: ~150–250 MB, 10–20 s para abrir, possível alerta do SmartScreen/antivírus por não ter assinatura); (4) pasta .zip — mais rápida, recusada.

**Como:**
- `launcher.py`: sobe o servidor Streamlit do `app.py` numa thread, em porta livre, e abre a janela com pywebview (motor Edge WebView2 do Windows). Fechar a janela encerra o processo.
- Dados em `dados\` ao lado do `.exe` (via `NFSE_DADOS`); pasta de saída padrão `saida\` ao lado do `.exe`.
- "Escolher pasta…" no `.exe` usa o diálogo de pasta do próprio pywebview (o subprocesso Python atual não existe dentro do `.exe`).
- `gerar_exe.bat` gera o `.exe` com PyInstaller (`--onefile --windowed`).
- Atualização 2026-12-13: o build roda num `.venv` limpo (só `requirements.txt`). Com o Python global, o PyInstaller embutiu o PyTorch (instalado à parte) e o `.exe` foi de 153 para 291 MB; no `.venv` ficou em ~97 MB.

**Fora do escopo:** assinatura digital, atualização automática.
