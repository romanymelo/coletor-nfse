"""Parser de NFS-e (Padrão Nacional) e eventos. Busca por nome local, ignorando namespace."""
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


def _local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _child(el, nome):
    if el is None:
        return None
    for c in el:
        if _local(c.tag) == nome:
            return c
    return None


def _path(el, *nomes):
    for n in nomes:
        el = _child(el, n)
        if el is None:
            return None
    return el


def _desc(el, nome):
    if el is None:
        return None
    for e in el.iter():
        if _local(e.tag) == nome:
            return e
    return None


def _txt(el):
    if el is None or el.text is None:
        return None
    t = el.text.strip()
    return t or None


def _dec(el):
    t = _txt(el)
    return Decimal(t) if t is not None else None


def _first_txt(el, *nomes):
    for n in nomes:
        t = _txt(_child(el, n))
        if t is not None:
            return t
    return None


@dataclass
class Nota:
    chave: str
    nNFSe: str
    dCompet: date
    dhEmi: datetime
    emit_doc: str
    emit_nome: str
    toma_doc: str | None
    toma_nome: str | None
    xLocIncid: str | None
    cTribNac: str | None
    cNBS: str | None
    tpRetISSQN: int | None
    pAliqAplic: Decimal | None
    vISSQN: Decimal | None
    vPis: Decimal | None
    vCofins: Decimal | None
    vIBSUF: Decimal | None
    vIBSMun: Decimal | None
    vCBS: Decimal | None
    vIBSSN: Decimal | None
    vCBSSN: Decimal | None
    vRetCP: Decimal | None
    vRetIRRF: Decimal | None
    vRetCSLL: Decimal | None
    vDescIncond: Decimal | None
    vDescCond: Decimal | None
    vDR: Decimal | None
    vServ: Decimal | None
    vLiq: Decimal | None
    vTotalRet: Decimal | None
    CST: str | None
    tpRetPisCofins: str | None
    chave_substituida: str | None
    prest_doc: str | None = None


def parse_nfse(xml: bytes, chave: str) -> Nota:
    root = ET.fromstring(xml)
    inf = root if _local(root.tag) == "infNFSe" else _desc(root, "infNFSe")
    dps = _desc(inf, "infDPS")
    emit = _child(inf, "emit")
    toma = _child(dps, "toma")
    prest = _child(dps, "prest")
    val_nfse = _child(inf, "valores")
    val_dps = _child(dps, "valores")
    trib = _child(val_dps, "trib")
    fed = _child(trib, "tribFed")
    pc = _child(fed, "piscofins")
    desc = _child(val_dps, "vDescCondIncond")
    serv = _child(dps, "serv")
    cserv = _child(serv, "cServ")

    tp = _txt(_path(trib, "tribMun", "tpRetISSQN"))
    dh = _txt(_child(dps, "dhEmi"))
    dc = _txt(_child(dps, "dCompet"))

    return Nota(
        chave=chave,
        nNFSe=_txt(_child(inf, "nNFSe")),
        dCompet=date.fromisoformat(dc),
        dhEmi=datetime.fromisoformat(dh),
        emit_doc=_first_txt(emit, "CNPJ", "CPF"),
        emit_nome=_txt(_child(emit, "xNome")),
        toma_doc=_first_txt(toma, "CNPJ", "CPF", "NIF"),
        toma_nome=_txt(_child(toma, "xNome")),
        xLocIncid=_txt(_child(inf, "xLocIncid")),
        cTribNac=_txt(_child(cserv, "cTribNac")),
        cNBS=_txt(_child(cserv, "cNBS")),
        tpRetISSQN=int(tp) if tp is not None else None,
        pAliqAplic=_dec(_child(val_nfse, "pAliqAplic")),
        vISSQN=_dec(_child(val_nfse, "vISSQN")),
        vPis=_dec(_child(pc, "vPis")),
        vCofins=_dec(_child(pc, "vCofins")),
        vIBSUF=_dec(_desc(inf, "vIBSUF")),
        vIBSMun=_dec(_desc(inf, "vIBSMun")),
        vCBS=_dec(_desc(inf, "vCBS")),
        vIBSSN=_dec(_desc(inf, "vIBSSN")),
        vCBSSN=_dec(_desc(inf, "vCBSSN")),
        vRetCP=_dec(_child(fed, "vRetCP")),
        vRetIRRF=_dec(_child(fed, "vRetIRRF")),
        vRetCSLL=_dec(_child(fed, "vRetCSLL")),
        vDescIncond=_dec(_child(desc, "vDescIncond")),
        vDescCond=_dec(_child(desc, "vDescCond")),
        vDR=_dec(_path(val_dps, "vDedRed", "vDR")),
        vServ=_dec(_path(val_dps, "vServPrest", "vServ")),
        vLiq=_dec(_child(val_nfse, "vLiq")),
        vTotalRet=_dec(_child(val_nfse, "vTotalRet")),
        CST=_txt(_child(pc, "CST")),
        tpRetPisCofins=_txt(_child(pc, "tpRetPisCofins")),
        chave_substituida=_txt(_path(dps, "subst", "chSubstda")),
        prest_doc=_first_txt(prest, "CNPJ", "CPF", "NIF"),
    )


@dataclass
class Evento:
    chave: str
    tipo: str


def parse_evento(xml: bytes) -> Evento:
    root = ET.fromstring(xml)
    nomes = {_local(e.tag) for e in root.iter()}
    tipo = ("cancelamento" if nomes & {"e101101", "e105104", "e305101"}
            else "substituicao" if "e105102" in nomes else "outro")
    return Evento(_txt(_desc(root, "chNFSe")), tipo)
