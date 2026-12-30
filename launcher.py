"""Ponto de entrada do ColetorNFSe.exe: sobe a tela (Streamlit) e abre numa janela própria."""
import os
import socket
import sys
import threading
import time
from pathlib import Path

# Importados aqui para o PyInstaller empacotar tudo que o app.py usa.
import nfse.adn  # noqa: F401
import nfse.cache  # noqa: F401
import nfse.certificado  # noqa: F401
import nfse.config
import nfse.danfse  # noqa: F401
import nfse.formato  # noqa: F401
import nfse.lote  # noqa: F401

CONGELADO = getattr(sys, "frozen", False)
PASTA_EXE = Path(sys.executable).parent if CONGELADO else Path(__file__).resolve().parent
PASTA_APP = Path(getattr(sys, "_MEIPASS", PASTA_EXE))  # onde o app.py foi empacotado


def porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def avisar_falha(detalhe: str):
    """Sem console (--windowed), grava o erro em dados\\erro.log e mostra uma caixa de aviso."""
    try:
        pasta = Path(os.environ["NFSE_DADOS"])
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "erro.log").write_text(detalhe, encoding="utf-8")
    except OSError:
        pass
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            0, "A tela do Coletor NFS-e não iniciou.\nO detalhe foi gravado em dados\\erro.log.",
            "Coletor NFS-e", 0x10)


def subir_streamlit(porta: int):
    try:
        _subir_streamlit(porta)
    except Exception:
        import traceback
        avisar_falha(traceback.format_exc())


def _subir_streamlit(porta: int):
    from streamlit import config as st_config
    from streamlit.web import bootstrap

    opcoes = {"server.port": porta, "server.address": "127.0.0.1", "server.headless": True,
              "global.developmentMode": False, "browser.gatherUsageStats": False,
              "server.fileWatcherType": "none", "client.toolbarMode": "minimal"}
    for k, v in opcoes.items():
        st_config.set_option(k, v)
    bootstrap._set_up_signal_handler = lambda *a, **k: None  # sinais só na thread principal
    bootstrap.run(str(PASTA_APP / "app.py"), False, [], opcoes)


def esperar_porta(porta: int, limite: float = 60) -> bool:
    fim = time.time() + limite
    while time.time() < fim:
        try:
            with socket.create_connection(("127.0.0.1", porta), timeout=1):
                return True
        except OSError:
            time.sleep(0.3)
    return False


def main():
    os.environ.setdefault("NFSE_DADOS", str(PASTA_EXE / "dados"))
    (Path(os.environ["NFSE_DADOS"]) / "erro.log").unlink(missing_ok=True)  # só vale o da última abertura
    os.chdir(PASTA_APP)  # o Streamlit lê o tema de .streamlit/config.toml na pasta atual
    import webview

    porta = porta_livre()
    threading.Thread(target=subir_streamlit, args=(porta,), daemon=True).start()
    if not esperar_porta(porta):
        if not (Path(os.environ["NFSE_DADOS"]) / "erro.log").exists():
            avisar_falha("A tela não respondeu em 60 segundos.")
        sys.exit(1)
    janela = webview.create_window("Coletor NFS-e", f"http://127.0.0.1:{porta}",
                                   width=1280, height=900, min_size=(1000, 700),
                                   maximized=True)

    def dialogo_pasta(inicial):
        r = janela.create_file_dialog(webview.FileDialog.FOLDER, directory=inicial or "")
        return r[0] if r else None

    nfse.config.DIALOGO_PASTA = dialogo_pasta
    webview.start()
    os._exit(0)  # fechou a janela: encerra o servidor junto


if __name__ == "__main__":
    main()
