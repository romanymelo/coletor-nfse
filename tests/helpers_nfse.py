"""Gera variações sintéticas da fixture nfse_prestador.xml para os testes de exportação."""
from pathlib import Path

from nfse.adn import DocDFe
from nfse.cache import Cache

FIX = Path(__file__).parent / "fixtures"
BASE = (FIX / "nfse_prestador.xml").read_bytes()
EMPRESA = "11222333000181"
OUTRA = "77889900000166"


def xml_nota(nNFSe="1408", dCompet="2026-10-06", emit=EMPRESA, toma=OUTRA, tpRet="1",
             vISSQN="133.06", vServ="4435.20", subst=None, sem_toma=False, prest=None) -> bytes:
    x = BASE.replace(b"<nNFSe>1234</nNFSe>", b"<nNFSe>%s</nNFSe>" % nNFSe.encode())
    x = x.replace(b"<dCompet>2026-10-06</dCompet>", b"<dCompet>%s</dCompet>" % dCompet.encode())
    x = x.replace(b"<CNPJ>11222333000181</CNPJ>", b"<CNPJ>@EMIT@</CNPJ>")
    x = x.replace(b"<CNPJ>77889900000166</CNPJ>", b"<CNPJ>@TOMA@</CNPJ>")
    x = x.replace(b"@EMIT@", emit.encode()).replace(b"@TOMA@", toma.encode())
    if prest:
        x = x.replace(b"<prest><CNPJ>%s</CNPJ>" % emit.encode(), b"<prest><CNPJ>%s</CNPJ>" % prest.encode())
    x = x.replace(b"<tpRetISSQN>1</tpRetISSQN>", b"<tpRetISSQN>%s</tpRetISSQN>" % tpRet.encode())
    x = x.replace(b"<vISSQN>133.06</vISSQN>", b"<vISSQN>%s</vISSQN>" % vISSQN.encode())
    x = x.replace(b"<vServ>4435.20</vServ>", b"<vServ>%s</vServ>" % vServ.encode())
    if subst:
        x = x.replace(b"</serv>", b"</serv><subst><chSubstda>%s</chSubstda></subst>" % subst.encode())
    if sem_toma:
        ini, fim = x.index(b"<toma>"), x.index(b"</toma>") + len(b"</toma>")
        x = x[:ini] + x[fim:]
    return x


def xml_cancelamento(chave: str) -> bytes:
    return (FIX / "evento_cancelamento.xml").read_bytes().replace(b"CHAVE1", chave.encode())


def cache_com(tmp_path, notas: dict[str, bytes], eventos: list[bytes] = (), razao=None) -> Cache:
    c = Cache(tmp_path / "cache.sqlite")
    docs = [DocDFe(i, ch, "NFSE", x) for i, (ch, x) in enumerate(notas.items(), 1)]
    docs += [DocDFe(100 + i, f"EV{i}", "EVENTO", x) for i, x in enumerate(eventos)]
    c.salvar_lote(EMPRESA, docs, 200)
    if razao:
        c.definir_razao(EMPRESA, razao)
    return c
