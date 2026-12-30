from decimal import Decimal

from nfse.adn import DocDFe, ErroAdn
from nfse.exportar import PASTA_GERADO as GERADO
from nfse.exportar import exportar, notas_do_periodo, resumo
from tests.helpers_nfse import EMPRESA, OUTRA, cache_com, xml_cancelamento, xml_nota


def test_separa_papeis_e_mes(tmp_path):
    c = cache_com(tmp_path, {
        "P1": xml_nota("1408"),
        "P2": xml_nota("1400", dCompet="2026-09-30"),
        "T1": xml_nota("77", emit=OUTRA, toma=EMPRESA),
        "X1": xml_nota("5", emit=OUTRA, toma="99888777000166"),
    })
    r = notas_do_periodo(c, EMPRESA, ["2026-10"])
    assert [s.nota.chave for s in r["2026-10"]["PRESTADOR"]] == ["P1"]
    assert [s.nota.chave for s in r["2026-10"]["TOMADOR"]] == ["T1"]


def test_ordena_por_numero(tmp_path):
    c = cache_com(tmp_path, {"A": xml_nota("1408"), "B": xml_nota("99"), "C": xml_nota("1000")})
    r = notas_do_periodo(c, EMPRESA, ["2026-10"])
    assert [s.nota.nNFSe for s in r["2026-10"]["PRESTADOR"]] == ["99", "1000", "1408"]


def test_situacoes(tmp_path):
    c = cache_com(tmp_path, {
        "CANC": xml_nota("1"),
        "ANTIGA": xml_nota("2"),
        "NOVA": xml_nota("3", subst="ANTIGA"),
    }, eventos=[xml_cancelamento("CANC")])
    sit = {s.nota.chave: s.situacao
           for s in notas_do_periodo(c, EMPRESA, ["2026-10"])["2026-10"]["PRESTADOR"]}
    assert sit == {"CANC": "Cancelada", "ANTIGA": "Substituída", "NOVA": "Regular"}


def test_resumo_so_regular(tmp_path):
    c = cache_com(tmp_path, {
        "R1": xml_nota("1408"),
        "R2": xml_nota("1409", tpRet="2", vISSQN="1570.20"),
        "CANC": xml_nota("1410", vServ="450.00"),
    }, eventos=[xml_cancelamento("CANC")])
    notas = notas_do_periodo(c, EMPRESA, ["2026-10"])["2026-10"]["PRESTADOR"]
    r = resumo(notas)
    assert r["vServ"] == Decimal("8870.40")
    assert r["vISSQN_retido"] == Decimal("1570.20")
    assert r["vISSQN"] == Decimal("1703.26")
    assert r["cancelada"] == 1 and r["regular"] == 2 and r["total"] == 3
    assert r["total_retencoes"] == r["vISSQN_retido"] + r["vRetCP"] + r["vRetIRRF"] + r["vRetCSLL"]
    assert r["vTotalRet"] == Decimal("962.44")


def test_resumo_vazio():
    r = resumo([])
    assert r["total"] == 0 and r["vServ"] == Decimal("0") and r["total_ibscbs"] == Decimal("0")


class ClienteFalso:
    def __init__(self, falhar=()):
        self.falhar = set(falhar)
        self.chamadas = []

    def baixar_danfse(self, chave):
        self.chamadas.append(chave)
        if chave in self.falhar:
            raise ErroAdn("503")
        return b"%PDF-1.4 falso " + chave.encode()


def _cache_export(tmp_path, razao="EMPRESA X"):
    return cache_com(tmp_path, {
        "CH1": xml_nota("1408"),
        "CH2": xml_nota("1409"),
        "CH3": xml_nota("77", emit=OUTRA, toma=EMPRESA),
    }, razao=razao)


def _todos(base):
    return sorted(p.relative_to(base) for p in base.rglob("*") if p.is_file())


def test_estrutura_de_pastas(tmp_path):
    base = tmp_path / "saida"
    r = exportar(_cache_export(tmp_path), ClienteFalso(), EMPRESA, ["2026-10"], base,
                 True, True, {"PRESTADOR", "TOMADOR"})
    pap = base / "11222333000181 - EMPRESA X" / "2026-10" / "PRESTADOR"
    assert (pap / "XML" / "1408_CH1.xml").read_bytes() == xml_nota("1408")
    assert (pap / "PDF" / "1408_CH1.pdf").exists()
    assert (pap / "RELATORIO PRESTADOR 2026-10.pdf").read_bytes().startswith(b"%PDF")
    tom = base / "11222333000181 - EMPRESA X" / "2026-10" / "TOMADOR"
    assert (tom / "XML" / "77_CH3.xml").exists()
    assert (tom / "RELATORIO TOMADOR 2026-10.pdf").exists()
    assert r == {"PRESTADOR": 2, "TOMADOR": 1, "falhas_pdf": [], "ilegiveis": 0, "pdf_gerados": 0}
    assert not (pap / GERADO).exists()


def test_sem_razao_usa_so_cnpj(tmp_path):
    base = tmp_path / "saida"
    exportar(_cache_export(tmp_path, razao=None), ClienteFalso(), EMPRESA, ["2026-10"], base,
             True, False, {"PRESTADOR"})
    assert [p.name for p in base.iterdir()] == [EMPRESA]


def test_somente_papel_escolhido(tmp_path):
    base = tmp_path / "saida"
    r = exportar(_cache_export(tmp_path), ClienteFalso(), EMPRESA, ["2026-10"], base,
                 True, False, {"TOMADOR"})
    mes = base / "11222333000181 - EMPRESA X" / "2026-10"
    assert [p.name for p in mes.iterdir()] == ["TOMADOR"]
    assert r["TOMADOR"] == 1 and r["PRESTADOR"] == 0


def test_razao_com_caracteres_invalidos(tmp_path):
    base = tmp_path / "saida"
    exportar(_cache_export(tmp_path, razao='A/B: C*'), ClienteFalso(), EMPRESA, ["2026-10"],
             base, True, False, {"PRESTADOR"})
    (pasta,) = list(base.iterdir())
    assert not any(ch in pasta.name for ch in '\\/:*?"<>|')
    assert pasta.name.startswith(EMPRESA)


def test_falha_danfse_nao_para(tmp_path):
    base = tmp_path / "saida"
    r = exportar(_cache_export(tmp_path), ClienteFalso(falhar={"CH1"}), EMPRESA, ["2026-10"],
                 base, True, True, {"PRESTADOR", "TOMADOR"})
    pap = base / "11222333000181 - EMPRESA X" / "2026-10" / "PRESTADOR"
    assert (pap / "XML" / "1408_CH1.xml").exists()
    assert not (pap / "PDF" / "1408_CH1.pdf").exists()
    assert (pap / "PDF" / "1409_CH2.pdf").exists()
    assert r["falhas_pdf"] == ["CH1"]
    assert (pap / GERADO / "1408_CH1.pdf").read_bytes().startswith(b"%PDF")
    assert not (pap / GERADO / "1409_CH2.pdf").exists()
    assert r["pdf_gerados"] == 1


def test_so_relatorio_salva_so_os_relatorios_na_pasta_base(tmp_path):
    base = tmp_path / "saida"
    cli = ClienteFalso()
    r = exportar(_cache_export(tmp_path), cli, EMPRESA, ["2026-10"], base, False, False,
                 {"PRESTADOR", "TOMADOR"}, so_relatorio=True)
    assert sorted(p.name for p in base.iterdir()) == [
        "EMPRESA X - 11222333000181 - 10.2026 - RELATORIO PRESTADOR.pdf",
        "EMPRESA X - 11222333000181 - 10.2026 - RELATORIO TOMADOR.pdf"]
    assert all(p.is_file() for p in base.iterdir())
    assert cli.chamadas == []
    assert r["PRESTADOR"] == 2 and r["TOMADOR"] == 1


def test_oficial_baixado_depois_remove_gerado(tmp_path):
    base = tmp_path / "saida"
    cache = _cache_export(tmp_path)
    exportar(cache, ClienteFalso(falhar={"CH1"}), EMPRESA, ["2026-10"], base, True, True,
             {"PRESTADOR"})
    pap = base / "11222333000181 - EMPRESA X" / "2026-10" / "PRESTADOR"
    assert (pap / GERADO / "1408_CH1.pdf").exists()
    r = exportar(cache, ClienteFalso(), EMPRESA, ["2026-10"], base, False, True, {"PRESTADOR"})
    assert (pap / "PDF" / "1408_CH1.pdf").exists()
    assert not (pap / GERADO / "1408_CH1.pdf").exists()
    assert r["falhas_pdf"] == [] and r["pdf_gerados"] == 0


def test_reexecucao_sobrescreve(tmp_path):
    base = tmp_path / "saida"
    args = (EMPRESA, ["2026-10"], base, True, True, {"PRESTADOR", "TOMADOR"})
    c = _cache_export(tmp_path)
    exportar(c, ClienteFalso(), *args)
    antes = _todos(base)
    exportar(c, ClienteFalso(), *args)
    assert _todos(base) == antes and len(antes) == 8


def test_somente_xml(tmp_path):
    base = tmp_path / "saida"
    exportar(_cache_export(tmp_path), ClienteFalso(), EMPRESA, ["2026-10"], base,
             True, False, {"PRESTADOR"})
    pap = base / "11222333000181 - EMPRESA X" / "2026-10" / "PRESTADOR"
    assert not (pap / "PDF").exists()
    assert (pap / "RELATORIO PRESTADOR 2026-10.pdf").exists()


def test_pdf_existente_nao_rebaixa(tmp_path):
    base = tmp_path / "saida"
    pdf_dir = base / "11222333000181 - EMPRESA X" / "2026-10" / "PRESTADOR" / "PDF"
    pdf_dir.mkdir(parents=True)
    (pdf_dir / "1408_CH1.pdf").write_bytes(b"%PDF antigo")
    cli = ClienteFalso()
    exportar(_cache_export(tmp_path), cli, EMPRESA, ["2026-10"], base, True, True, {"PRESTADOR"})
    assert cli.chamadas == ["CH2"]
    assert (pdf_dir / "1408_CH1.pdf").read_bytes() == b"%PDF antigo"


def test_mes_sem_notas_gera_relatorio(tmp_path):
    base = tmp_path / "saida"
    r = exportar(_cache_export(tmp_path), ClienteFalso(), EMPRESA, ["2026-11"], base,
                 True, True, {"PRESTADOR"})
    pap = base / "11222333000181 - EMPRESA X" / "2026-11" / "PRESTADOR"
    assert (pap / "RELATORIO PRESTADOR 2026-11.pdf").exists()
    assert r["PRESTADOR"] == 0


class ClienteRoteirizado:
    def __init__(self, roteiro):
        self.roteiro = list(roteiro)  # True = sucesso, False = ErroAdn
        self.chamadas = []

    def baixar_danfse(self, chave):
        self.chamadas.append(chave)
        if not self.roteiro.pop(0):
            raise ErroAdn("503")
        return b"%PDF-1.4 falso"


def _cache_n(tmp_path, n):
    return cache_com(tmp_path, {f"CH{i:02d}": xml_nota(str(100 + i)) for i in range(n)},
                     razao="EMPRESA X")


def test_disjuntor_danfse_para_apos_3_falhas(tmp_path):
    base = tmp_path / "saida"
    cli = ClienteRoteirizado([False] * 10)
    r = exportar(_cache_n(tmp_path, 10), cli, EMPRESA, ["2026-10"], base, True, True,
                 {"PRESTADOR"})
    assert len(cli.chamadas) == 3
    assert sorted(r["falhas_pdf"]) == [f"CH{i:02d}" for i in range(10)]
    xmls = list(base.rglob("*.xml"))
    assert len(xmls) == 10
    assert r["pdf_gerados"] == 10  # disjuntor aberto também gera o não oficial


def test_disjuntor_zera_com_sucesso(tmp_path):
    base = tmp_path / "saida"
    cli = ClienteRoteirizado([False, False, True, False, False, True, False, False, True, False])
    r = exportar(_cache_n(tmp_path, 10), cli, EMPRESA, ["2026-10"], base, True, True,
                 {"PRESTADOR"})
    assert len(cli.chamadas) == 10
    assert len(r["falhas_pdf"]) == 7


def test_conta_notas_ilegiveis_uma_vez(tmp_path):
    c = cache_com(tmp_path, {"OK": xml_nota("1"), "RUIM": b"<nao-e-xml"}, razao="X")
    r = exportar(c, ClienteFalso(), EMPRESA, ["2026-09", "2026-10"], tmp_path / "saida",
                 True, False, {"PRESTADOR", "TOMADOR"})
    assert r["ilegiveis"] == 1 and r["PRESTADOR"] == 1


def test_prestador_prefere_prest_da_dps(tmp_path):
    c = cache_com(tmp_path, {
        "A": xml_nota("1", emit=OUTRA, toma="99888777000166", prest=EMPRESA),
        "B": xml_nota("2", emit=EMPRESA, toma="99888777000166", prest=OUTRA),
    })
    r = notas_do_periodo(c, EMPRESA, ["2026-10"])["2026-10"]["PRESTADOR"]
    assert [s.nota.chave for s in r] == ["A"]


def test_dedup_por_chave_mantem_maior_nsu(tmp_path):
    c = cache_com(tmp_path, {})
    c.salvar_lote(EMPRESA, [DocDFe(1, "DUP", "NFSE", xml_nota("1", vServ="10.00")),
                            DocDFe(5, "DUP", "NFSE", xml_nota("1", vServ="20.00"))], 5)
    r = notas_do_periodo(c, EMPRESA, ["2026-10"])["2026-10"]["PRESTADOR"]
    assert len(r) == 1 and r[0].nota.vServ == Decimal("20.00")


def test_gravar_nao_deixa_arquivo_parcial(tmp_path):
    from nfse.exportar import _gravar
    destino = tmp_path / "nota.pdf"
    _gravar(destino, b"%PDF-1")
    assert destino.read_bytes() == b"%PDF-1" and not (tmp_path / "nota.pdf.tmp").exists()
    _gravar(destino, b"%PDF-2")  # substitui o anterior
    assert destino.read_bytes() == b"%PDF-2"
