from pathlib import Path

import pytest

from nfse.adn import DocDFe, ErroAdn, Lote
from nfse.cache import Cache
from nfse.sincronizar import sincronizar

CNPJ = "11222333000181"
FIX = Path(__file__).parent / "fixtures"


def _docs(n):
    return [DocDFe(nsu=i, chave=f"C{i}", tipo="EVENTO", xml=b"<x/>") for i in range(1, n + 1)]


class ClienteFalso:
    def __init__(self, docs, falha_na_chamada=None):
        self.docs = docs
        self.falha_na_chamada = falha_na_chamada
        self.chamadas = []

    def baixar_lote(self, cnpj, ult_nsu):
        self.chamadas.append(ult_nsu)
        if self.falha_na_chamada == len(self.chamadas):
            raise ErroAdn("falha")
        novos = [d for d in self.docs if d.nsu > ult_nsu][:50]
        return Lote(status="PROCESSADO" if novos else "NENHUM_DOCUMENTO_LOCALIZADO",
                    docs=novos, erros=[])


@pytest.fixture
def cache(tmp_path):
    c = Cache(tmp_path / "cache.sqlite")
    c.adicionar_empresa(CNPJ)
    return c


def test_sincroniza_ate_esgotar(cache):
    progresso = []
    assert sincronizar(ClienteFalso(_docs(103)), cache, CNPJ, progresso.append) == 103
    assert cache.ult_nsu(CNPJ) == 103
    assert progresso == [50, 100, 103]


def test_retoma_do_ultimo_nsu(cache):
    cli = ClienteFalso(_docs(103), falha_na_chamada=2)
    with pytest.raises(ErroAdn):
        sincronizar(cli, cache, CNPJ)
    assert cache.ult_nsu(CNPJ) == 50
    cli2 = ClienteFalso(_docs(103))
    assert sincronizar(cli2, cache, CNPJ) == 53
    assert cli2.chamadas[0] == 50
    assert len(cache.docs(CNPJ, "EVENTO")) == 103


def test_razao_social_emitente(cache):
    xml = (FIX / "nfse_prestador.xml").read_bytes()
    cli = ClienteFalso([DocDFe(1, "CHAVE", "NFSE", xml)])
    sincronizar(cli, cache, "11.222.333/0001-81")
    assert cache.razao(CNPJ) == "CLINICA EXEMPLO LTDA"


def test_razao_social_tomadora(tmp_path):
    c = Cache(tmp_path / "c2.sqlite")
    c.adicionar_empresa("77889900000166")
    xml = (FIX / "nfse_prestador.xml").read_bytes()
    sincronizar(ClienteFalso([DocDFe(1, "CHAVE", "NFSE", xml)]), c, "77889900000166")
    assert c.razao("77889900000166") == "PROGRAMA DE SAÚDE"


def test_razao_ignora_xml_invalido(cache):
    cli = ClienteFalso([DocDFe(1, "X", "NFSE", b"lixo")])
    assert sincronizar(cli, cache, CNPJ) == 1
    assert cache.razao(CNPJ) is None


def test_cnpj_normalizado(cache):
    cache.adicionar_empresa("11.223.344/0001-86")
    assert ("11223344000186", None) in cache.listar_empresas()
    with pytest.raises(ValueError, match="CNPJ inválido"):
        cache.adicionar_empresa("11.223.344/0001-87")
    assert cache.ult_nsu("11.222.333/0001-81") == 0
    assert cache.ult_nsu("99999999999999") == 0


def test_cnpj_alfanumerico_da_rfb(cache):
    # IN RFB 2.229/2024: 12.ABC.345/01DE-35 é o exemplo oficial; letras entram no módulo 11 (ASCII - 48)
    cache.adicionar_empresa("12.abc.345/01de-35")
    assert ("12ABC34501DE35", None) in cache.listar_empresas()
    assert cache.ult_nsu("12.ABC.345/01DE-35") == 0
    for errado in ("12ABC34501DE34", "12ABC34501DE3A", "12ABC34501DE3", "AAAAAAAAAAAA00"):
        with pytest.raises(ValueError, match="CNPJ inválido"):
            cache.adicionar_empresa(errado)



def test_termina_sem_progresso(cache):
    class Repete:
        def baixar_lote(self, cnpj, ult_nsu):
            return Lote("PROCESSADO", _docs(50), [])

    assert sincronizar(Repete(), cache, CNPJ) == 50
    assert cache.ult_nsu(CNPJ) == 50


def test_cnpj_nao_cadastrado_persiste_nsu(tmp_path):
    c = Cache(tmp_path / "c3.sqlite")
    assert sincronizar(ClienteFalso(_docs(60)), c, CNPJ) == 60
    assert c.ult_nsu(CNPJ) == 60
