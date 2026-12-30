from nfse.adn import DocDFe, ErroAdn, Lote
from nfse.cache import Cache
from nfse.lote import ResultadoEmpresa, executar_lote
from tests.helpers_nfse import EMPRESA, OUTRA, xml_nota

TERCEIRA = "11444777000161"


class ClienteFalso:
    def __init__(self, docs_por_cnpj, erros=None):
        self.docs_por_cnpj = docs_por_cnpj
        self.erros = erros or {}

    def baixar_lote(self, cnpj, ult_nsu):
        if cnpj in self.erros:
            raise self.erros[cnpj]
        novos = [d for d in self.docs_por_cnpj.get(cnpj, []) if d.nsu > ult_nsu]
        return Lote(status="PROCESSADO" if novos else "NENHUM_DOCUMENTO_LOCALIZADO",
                    docs=novos, erros=[])

    def baixar_danfse(self, chave):
        return b"%PDF-1.4 falso " + chave.encode()


def _docs(emit, toma, prefixo):
    return [DocDFe(1, prefixo + "A", "NFSE", xml_nota("10", emit=emit, toma=toma)),
            DocDFe(2, prefixo + "B", "NFSE", xml_nota("11", emit=emit, toma=toma))]


def _rodar(tmp_path, cliente, cnpjs, msgs=None):
    cache = Cache(tmp_path / "cache.sqlite")
    base = tmp_path / "saida"
    res = executar_lote(cliente, cache, cnpjs, ["2026-10"], base, True, True,
                        {"PRESTADOR", "TOMADOR"},
                        (lambda c, m: msgs.append((c, m))) if msgs is not None else (lambda c, m: None))
    return res, base


def test_erro_em_uma_empresa_nao_para_lote(tmp_path):
    cli = ClienteFalso({EMPRESA: _docs(EMPRESA, OUTRA, "E"),
                        TERCEIRA: _docs(TERCEIRA, OUTRA, "T")},
                       erros={OUTRA: ErroAdn("Sem procuração")})
    msgs = []
    res, base = _rodar(tmp_path, cli, [EMPRESA, OUTRA, TERCEIRA], msgs)
    assert [r.cnpj for r in res] == [EMPRESA, OUTRA, TERCEIRA]
    assert res[1].erro and "Sem procuração" in res[1].erro
    assert res[0].erro is None and res[0].prestador == 2 and res[0].tomador == 0
    assert res[2].erro is None and res[2].prestador == 2
    assert res[0].razao and res[1].razao is None
    (pasta_e,) = base.glob(f"{EMPRESA} - *")
    assert pasta_e.name == f"{EMPRESA} - {res[0].razao}"
    assert (pasta_e / "2026-10" / "PRESTADOR" / "XML" / "10_EA.xml").exists()
    (pasta_t,) = base.glob(f"{TERCEIRA}*")
    assert (pasta_t / "2026-10" / "PRESTADOR" / "PDF" / "11_TB.pdf").exists()
    assert not list(base.glob(f"{OUTRA}*"))
    assert (OUTRA, "Erro: Sem procuração") in msgs
    assert (EMPRESA, "2 documentos novos") in msgs and (EMPRESA, "Concluído") in msgs


def test_excecao_inesperada_isolada(tmp_path):
    cli = ClienteFalso({EMPRESA: _docs(EMPRESA, OUTRA, "E")},
                       erros={OUTRA: ValueError("boom")})
    res, _ = _rodar(tmp_path, cli, [OUTRA, EMPRESA])
    assert res[0].erro == "ValueError: boom"
    assert res[1].erro is None and res[1].prestador == 2


def test_empresa_sem_documentos_nao_e_erro(tmp_path):
    res, base = _rodar(tmp_path, ClienteFalso({}), [EMPRESA])
    r = res[0]
    assert isinstance(r, ResultadoEmpresa)
    assert r.erro is None and r.prestador == 0 and r.tomador == 0 and r.falhas_pdf == []
    assert (base / EMPRESA / "2026-10" / "PRESTADOR" / "RELATORIO PRESTADOR 2026-10.pdf").exists()


def test_ilegiveis_propagado(tmp_path):
    docs = _docs(EMPRESA, OUTRA, "E") + [DocDFe(3, "RUIM", "NFSE", b"<nao-e-xml")]
    res, _ = _rodar(tmp_path, ClienteFalso({EMPRESA: docs}), [EMPRESA])
    assert res[0].ilegiveis == 1 and res[0].prestador == 2
    assert ResultadoEmpresa(cnpj="x").ilegiveis == 0


def test_pdf_gerados_propagado(tmp_path):
    from nfse.adn import ErroAdn

    class DanfseFora(ClienteFalso):
        def baixar_danfse(self, chave):
            raise ErroAdn("503")

    res, _ = _rodar(tmp_path, DanfseFora({EMPRESA: _docs(EMPRESA, OUTRA, "E")}), [EMPRESA])
    assert res[0].pdf_gerados == 2 and len(res[0].falhas_pdf) == 2
    assert ResultadoEmpresa(cnpj="x").pdf_gerados == 0
