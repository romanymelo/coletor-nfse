# URLs: distribuição https://adn.nfse.gov.br/contribuintes/DFe/{NSU}?cnpjConsulta={CNPJ}&lote=true
#       DANFSe       https://adn.nfse.gov.br/danfse/{chave}  (costuma ficar fora do ar; nesse caso o app gera o DANFSe localmente, ver nfse/danfse_pdf.py)
import base64
import gzip
import time
import warnings
from dataclasses import dataclass, field

import requests
from requests_pkcs12 import Pkcs12Adapter

from nfse.certificado import Certificado

TIMEOUT = 60


class ErroAdn(Exception):
    pass


@dataclass
class DocDFe:
    nsu: int
    chave: str
    tipo: str
    xml: bytes


@dataclass
class Lote:
    status: str
    docs: list[DocDFe] = field(default_factory=list)
    erros: list[str] = field(default_factory=list)


def _texto_erro(item) -> str:
    if isinstance(item, dict):
        partes = [str(item[k]) for k in ("Codigo", "Descricao") if item.get(k)]
        if partes:
            return " - ".join(partes)
    return str(item)


class AdnClient:
    def __init__(self, cert: Certificado, base: str = "https://adn.nfse.gov.br",
                 pausa: float = 0.5, tentativas: int = 4,
                 sessao: requests.Session | None = None):
        self.base = base.rstrip("/")
        self.pausa = pausa
        self.tentativas = tentativas
        if sessao is None:
            sessao = requests.Session()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                sessao.mount("https://", Pkcs12Adapter(
                    pkcs12_data=cert.pfx, pkcs12_password=cert.senha))
        self.sessao = sessao

    def _get(self, url: str):
        """GET com espera exponencial em 429/5xx/timeout. Devolve a resposta final."""
        motivo = ""
        for i in range(self.tentativas):
            try:
                r = self.sessao.get(url, timeout=TIMEOUT)
                if r.status_code != 429 and r.status_code < 500:
                    time.sleep(self.pausa)
                    return r
                motivo = f"HTTP {r.status_code}"
            except requests.RequestException as exc:
                motivo = type(exc).__name__
            if i < self.tentativas - 1:
                time.sleep(self.pausa * 2 ** i)
        raise ErroAdn(f"ADN indisponível após {self.tentativas} tentativas ({motivo}).")

    def baixar_lote(self, cnpj: str, ult_nsu: int) -> Lote:
        r = self._get(f"{self.base}/contribuintes/DFe/{ult_nsu}?cnpjConsulta={cnpj}&lote=true")
        try:
            dados = r.json()
        except ValueError:
            raise ErroAdn(f"Resposta inválida do ADN (HTTP {r.status_code}).") from None
        status = dados.get("StatusProcessamento", "")
        erros = [_texto_erro(e) for e in dados.get("Erros") or []]
        if status == "NENHUM_DOCUMENTO_LOCALIZADO":
            return Lote(status, [], erros)
        if status == "REJEICAO" or r.status_code != 200:
            detalhe = "; ".join(erros) or status or "sem detalhes"
            raise ErroAdn(f"ADN recusou a consulta (HTTP {r.status_code}): {detalhe}")
        docs = [
            DocDFe(int(d["NSU"]), d["ChaveAcesso"], d.get("TipoDocumento", ""),
                   gzip.decompress(base64.b64decode(d["ArquivoXml"])))
            for d in dados.get("LoteDFe") or []
        ]
        return Lote(status, docs, erros)

    def baixar_danfse(self, chave: str) -> bytes:
        r = self._get(f"{self.base}/danfse/{chave}")
        if r.status_code != 200 or r.content[:4] != b"%PDF":
            raise ErroAdn(f"DANFSe indisponível para a chave (HTTP {r.status_code}).")
        return r.content
