"""Valida que o endpoint DANFSe oficial devolve PDF. Somente GET, nada e salvo."""
import sys
import warnings
from pathlib import Path

import requests
from requests_pkcs12 import Pkcs12Adapter

warnings.filterwarnings("ignore")

CANDIDATAS = [
    "https://adn.nfse.gov.br/danfse/{chave}",
    "https://sefin.nfse.gov.br/SefinNacional/danfse/{chave}",
]


def ler_senha(env_path: Path) -> str:
    for linha in env_path.read_text(encoding="utf-8").splitlines():
        if linha.strip().lower().startswith("senha="):
            return linha.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("variavel 'senha' nao encontrada no .env")


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit("uso: validar_danfse.py <arquivo.pfx> <cnpj>")
    pfx, cnpj = Path(sys.argv[1]), sys.argv[2]
    senha = ler_senha(Path(__file__).resolve().parent.parent / ".env")
    s = requests.Session()
    s.mount("https://", Pkcs12Adapter(pkcs12_data=pfx.read_bytes(), pkcs12_password=senha))

    r = s.get(f"https://adn.nfse.gov.br/contribuintes/DFe/0?cnpjConsulta={cnpj}&lote=true", timeout=60)
    print("DFe/0:", r.status_code)
    chave = r.json()["LoteDFe"][0]["ChaveAcesso"]
    for tpl in CANDIDATAS:
        url = tpl.format(chave=chave)
        r = s.get(url, timeout=60)
        ct = r.headers.get("content-type")
        print(url.replace(chave, "{chave}"), r.status_code, ct, "%PDF=" + str(r.content[:4] == b"%PDF"))
        if r.content[:4] == b"%PDF":
            return
        print("  corpo:", r.content[:200])


if __name__ == "__main__":
    main()
