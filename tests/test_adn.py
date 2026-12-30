import base64
import gzip
from datetime import datetime, timezone

import pytest

from nfse.adn import AdnClient, ErroAdn
from nfse.certificado import Certificado

CNPJ = "11223344000186"
CERT = Certificado(b"x", "s", "T", datetime(2030, 1, 1, tzinfo=timezone.utc))


def _xml(conteudo: bytes = b"<x/>") -> str:
    return base64.b64encode(gzip.compress(conteudo)).decode()


class Resp:
    def __init__(self, status=200, json_data=None, content=b""):
        self.status_code = status
        self._json = json_data
        self.content = content

    def json(self):
        if self._json is None:
            raise ValueError("sem json")
        return self._json


class Sessao:
    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.urls = []

    def get(self, url, **kw):
        self.urls.append(url)
        return self.respostas.pop(0) if len(self.respostas) > 1 else self.respostas[0]


def _cliente(*respostas):
    s = Sessao(*respostas)
    return AdnClient(CERT, pausa=0, sessao=s), s


def _ok():
    return Resp(200, {
        "StatusProcessamento": "DOCUMENTOS_LOCALIZADOS",
        "LoteDFe": [
            {"NSU": 1, "ChaveAcesso": "A" * 50, "TipoDocumento": "NFSE", "ArquivoXml": _xml()},
            {"NSU": 2, "ChaveAcesso": "B" * 50, "TipoDocumento": "EVENTO", "ArquivoXml": _xml(b"<e/>")},
        ],
    })


def test_lote_decodifica_xml():
    c, s = _cliente(_ok())
    lote = c.baixar_lote(CNPJ, 0)
    assert len(lote.docs) == 2
    assert lote.docs[0].xml == b"<x/>"
    assert lote.docs[0].nsu == 1
    assert lote.docs[1].tipo == "EVENTO"
    assert "/contribuintes/DFe/0" in s.urls[0]
    assert f"cnpjConsulta={CNPJ}" in s.urls[0]
    assert "lote=true" in s.urls[0]


@pytest.mark.parametrize("status", [200, 400])
def test_nenhum_documento_retorna_lote_vazio(status):
    c, _ = _cliente(Resp(status, {"StatusProcessamento": "NENHUM_DOCUMENTO_LOCALIZADO"}))
    assert c.baixar_lote(CNPJ, 0).docs == []


def test_rejeicao_levanta_erro_com_mensagem():
    c, _ = _cliente(Resp(400, {"StatusProcessamento": "REJEICAO",
                               "Erros": [{"Codigo": "E1", "Descricao": "Sem procuração"}]}))
    with pytest.raises(ErroAdn, match="Sem procuração"):
        c.baixar_lote(CNPJ, 0)


def test_429_tenta_de_novo():
    c, s = _cliente(Resp(429), Resp(429), _ok())
    assert len(c.baixar_lote(CNPJ, 0).docs) == 2
    assert len(s.urls) == 3


def test_5xx_esgota_tentativas():
    c, s = _cliente(Resp(503))
    with pytest.raises(ErroAdn):
        c.baixar_lote(CNPJ, 0)
    assert len(s.urls) == 4


def test_danfse_retorna_pdf():
    c, s = _cliente(Resp(200, content=b"%PDF-1.4 abc"))
    assert c.baixar_danfse("CHAVE") == b"%PDF-1.4 abc"
    assert s.urls[0].endswith("/danfse/CHAVE")
    c, _ = _cliente(Resp(200, content=b"<html>"))
    with pytest.raises(ErroAdn):
        c.baixar_danfse("CHAVE")
