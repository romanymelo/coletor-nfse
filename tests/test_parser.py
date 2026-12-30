from datetime import date
from decimal import Decimal
from pathlib import Path

from nfse.parser import Evento, parse_evento, parse_nfse

FIX = Path(__file__).parent / "fixtures"


def _nota(nome):
    return parse_nfse((FIX / nome).read_bytes(), "CHAVE")


def test_parse_prestador_valores():
    n = _nota("nfse_prestador.xml")
    assert n.chave == "CHAVE"
    assert n.nNFSe == "1234"
    assert n.dCompet == date(2026, 10, 6)
    assert n.dhEmi.year == 2026 and n.dhEmi.utcoffset() is not None
    assert n.emit_doc == "11222333000181"
    assert n.toma_doc == "77889900000166"
    assert n.toma_nome == "PROGRAMA DE SAÚDE"
    assert n.xLocIncid == "Maceió"
    assert n.cTribNac == "040801" and n.cNBS == "123019900"
    assert n.tpRetISSQN == 1
    assert n.pAliqAplic == Decimal("3.00") and n.vISSQN == Decimal("133.06")
    assert n.CST == "01" and n.tpRetPisCofins == "3"
    assert n.vServ == Decimal("4435.20")
    assert n.vLiq == Decimal("3953.98")
    assert n.vRetIRRF == Decimal("53.22")
    assert n.vRetCP == Decimal("221.76") and n.vRetCSLL == Decimal("206.24")
    assert n.vIBSUF == Decimal("1.72") and n.vCBS == Decimal("15.49")
    assert n.vIBSMun is None and n.vDescIncond is None
    assert n.chave_substituida is None


def test_parse_tomador_cpf():
    assert _nota("nfse_tomador_cpf.xml").toma_doc == "52998224725"


def test_parse_sem_tomador():
    n = _nota("nfse_sem_tomador.xml")
    assert n.toma_doc is None and n.toma_nome is None


def test_parse_substituta():
    assert _nota("nfse_substituta.xml").chave_substituida == "CHAVEANTIGA"


def test_parse_evento_cancelamento():
    ev = parse_evento((FIX / "evento_cancelamento.xml").read_bytes())
    assert ev == Evento("CHAVE1", "cancelamento")


def test_parse_evento_substituicao_e_outro():
    base = b'<evento xmlns="http://www.sped.fazenda.gov.br/nfse"><infEvento><pedRegEvento><infPedReg><chNFSe>C2</chNFSe>%s</infPedReg></pedRegEvento></infEvento></evento>'
    assert parse_evento(base % b"<e105102><xDesc>x</xDesc></e105102>") == Evento("C2", "substituicao")
    assert parse_evento(base % b"<e999999/>") == Evento("C2", "outro")


def test_parse_evento_outros_cancelamentos():
    base = b'<evento xmlns="http://www.sped.fazenda.gov.br/nfse"><infEvento><pedRegEvento><infPedReg><chNFSe>C3</chNFSe>%s</infPedReg></pedRegEvento></infEvento></evento>'
    assert parse_evento(base % b"<e105104><xDesc>x</xDesc></e105104>") == Evento("C3", "cancelamento")
    assert parse_evento(base % b"<e305101><xDesc>x</xDesc></e305101>") == Evento("C3", "cancelamento")


def test_parse_prest_doc():
    assert _nota("nfse_prestador.xml").prest_doc == "11222333000181"
