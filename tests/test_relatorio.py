from datetime import datetime
from io import BytesIO

from pypdf import PdfReader

from nfse.exportar import NotaSit
from nfse.parser import parse_nfse
from nfse.relatorio import fmt_doc, fmt_valor, gerar_relatorio
from tests.helpers_nfse import EMPRESA, OUTRA, xml_nota

GERADO = datetime(2026, 11, 11, 11, 24)


def _texto(pdf):
    return "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf.read_bytes())).pages)


def _sit(xml, chave="CH", situacao="Regular"):
    return NotaSit(parse_nfse(xml, chave), situacao)


def test_formatos():
    from decimal import Decimal
    assert fmt_valor(Decimal("1570.2")) == "1.570,20"
    assert fmt_valor(Decimal("0")) == "-" and fmt_valor(None) == "-"
    assert fmt_valor(Decimal("0"), zero="0,00") == "0,00"
    assert fmt_doc("77889900000166") == "77.889.900/0001-66"
    assert fmt_doc("52998224725") == "529.982.247-25"
    assert fmt_doc(None) == "-"


def test_relatorio_contem_linha_e_totais(tmp_path):
    destino = tmp_path / "r.pdf"
    notas = [_sit(xml_nota("1408"), "A"), _sit(xml_nota("1409", vServ="450.00"), "B", "Cancelada")]
    gerar_relatorio(destino, "EMPRESA X", EMPRESA, "PRESTADOR", "2026-10", notas, GERADO)
    t = _texto(destino)
    for esperado in ["EMPRESA X — 11.222.333/0001-81", "Período: 10/2026 a 10/2026",
                     "NFS-e EMITIDAS", "4.435,20", "3.953,98", "Total (só Regular)",
                     "RESUMO — NFS-e EMITIDAS", "Página 1 de", "Gerado pelo Coletor NFS-e em 11/11/2026 às 11:24",
                     "77.889.900/0001-66", "Cancelada", "MACEIÓ"]:
        assert esperado in t, esperado


def test_relatorio_tomador_sem_tomador(tmp_path):
    destino = tmp_path / "r.pdf"
    notas = [_sit(xml_nota("77", emit=OUTRA, toma=EMPRESA)), _sit(xml_nota("78", sem_toma=True))]
    gerar_relatorio(destino, "EMPRESA X", EMPRESA, "TOMADOR", "2026-10", notas, GERADO)
    t = _texto(destino)
    assert "NFS-e RECEBIDAS" in t and "RESUMO — NFS-e RECEBIDAS" in t
    assert "PRESTADOR" in t


def test_relatorio_vazio(tmp_path):
    destino = tmp_path / "r.pdf"
    gerar_relatorio(destino, "", EMPRESA, "PRESTADOR", "2026-10", [], GERADO)
    t = _texto(destino)
    assert "Total" in t and "0,00" in t
    assert "Página 2 de 2" in t


def test_relatorio_avisa_notas_ilegiveis(tmp_path):
    destino = tmp_path / "r.pdf"
    gerar_relatorio(destino, "EMPRESA X", EMPRESA, "PRESTADOR", "2026-10", [], GERADO, ilegiveis=2)
    t = _texto(destino).replace("\n", " ")
    assert "ATENÇÃO: 2 notas desta empresa não puderam ser lidas" in t
    gerar_relatorio(destino, "EMPRESA X", EMPRESA, "PRESTADOR", "2026-10", [], GERADO)
    assert "ATENÇÃO" not in _texto(destino)
