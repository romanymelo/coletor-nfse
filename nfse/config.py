import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

# Janela "Selecionar pasta" do Windows, num processo separado (o Tkinter não roda bem
# dentro da thread do Streamlit). Imprime o caminho escolhido; vazio se cancelar.
_DIALOGO = (
    "import sys, tkinter as tk\n"
    "from tkinter import filedialog\n"
    "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
    "print(filedialog.askdirectory(initialdir=sys.argv[1] or None, "
    "title='Escolha a pasta de saída', parent=r) or '')\n"
)


# No .exe (launcher.py) não há Python para o subprocesso: o launcher registra aqui o
# diálogo de pasta da própria janela. Recebe a pasta inicial, devolve a escolhida ou None.
DIALOGO_PASTA = None


def escolher_pasta(inicial: str) -> str | None:
    """Abre a janela de seleção de pasta e devolve o caminho escolhido (None se cancelar)."""
    if DIALOGO_PASTA is not None:
        escolhida = (DIALOGO_PASTA(inicial) or "").strip()
    else:
        proc = subprocess.run([sys.executable, "-c", _DIALOGO, inicial or ""],
                              capture_output=True, text=True)
        escolhida = proc.stdout.strip()
    return str(Path(escolhida)) if escolhida else None

RAIZ = Path(__file__).resolve().parent.parent


def dados_dir() -> Path:
    """Pasta de dados de runtime; `NFSE_DADOS` sobrescreve (usado nos testes)."""
    return Path(os.environ.get("NFSE_DADOS") or RAIZ / "dados")


def ler_config(caminho: Path | None = None) -> dict:
    caminho = caminho or dados_dir() / "config.json"
    try:
        d = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if isinstance(d, dict) and isinstance(d.get("pasta_base"), str):
        return {"pasta_base": d["pasta_base"]}
    return {}


def salvar_config(d: dict, caminho: Path | None = None):
    """Grava só `pasta_base`; nunca senha nem certificado."""
    caminho = caminho or dados_dir() / "config.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps({"pasta_base": d.get("pasta_base", "")}, ensure_ascii=False),
                       encoding="utf-8")


def selecionar_mes(ini: str, fim: str, esperando_fim: bool, clicado: str) -> tuple[str, str, bool]:
    """Período no calendário: o 1º clique escolhe o mês (inicial e final); o 2º clique fecha o período."""
    if not esperando_fim:
        return clicado, clicado, True
    return min(ini, clicado), max(ini, clicado), False


def mes_anterior(hoje: date) -> str:
    a, m = (hoje.year - 1, 12) if hoje.month == 1 else (hoje.year, hoje.month - 1)
    return f"{a:04d}-{m:02d}"


def meses_entre(inicio: str, fim: str) -> list[str]:
    """Lista 'AAAA-MM' de inicio a fim, inclusive. ValueError se inicio > fim."""
    if inicio > fim:
        raise ValueError("O mês inicial é maior que o mês final.")
    a, m = map(int, inicio.split("-"))
    af, mf = map(int, fim.split("-"))
    saida = []
    while (a, m) <= (af, mf):
        saida.append(f"{a:04d}-{m:02d}")
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return saida
