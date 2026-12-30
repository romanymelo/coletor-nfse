"""DANFSe gerado localmente a partir do XML, idêntico em desenho ao DANFSe v2.0 do Portal Nacional.

Este módulo lê o XML e monta o conteúdo; quem desenha é nfse.danfse_pdf. O PDF não é o arquivo
baixado do governo: isso fica registrado nas propriedades do documento (assunto) e na pasta onde o
Coletor o salva ("PDF (gerado - não oficial)"), sem nenhuma marca na página.
"""
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from decimal import Decimal

from nfse.danfse_pdf import desenhar
from nfse.formato import fmt_doc, fmt_valor
from nfse.parser import _child, _desc, _first_txt, _local, _path, _txt, parse_nfse

AVISO = "Gerado a partir do XML pelo Coletor NFS-e — não é o DANFSe baixado do Portal Nacional"
URL_CONSULTA = "https://www.nfse.gov.br/ConsultaPublica?tpc=1&chave={}"

_UF = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
       "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
       "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
       "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}
_TRIB_ISSQN = {"1": "Operação Tributável", "2": "Imunidade", "3": "Exportação de Serviço",
               "4": "Não Incidência"}
_RET_ISSQN = {1: "Não Retido", 2: "Retido pelo Tomador", 3: "Retido pelo Intermediário"}
_SIMPLES = {"1": "Não optante", "2": "Optante - Microempresa Individual (MEI)",
            "3": "Optante - Microempresa ou Empresa de Pequeno Porte (ME/EPP)"}
_REG_AP = {
    "1": "Regime de apuração dos tributos federais e municipal pelo Simples Nacional",
    "2": "Regime de apuração dos tributos federais pelo Simples Nacional e o ISSQN pela NFS-e "
         "conforme respectiva legislação municipal do tributo",
    "3": "Regime de apuração dos tributos federais e municipal pela NFS-e conforme respectivas "
         "legislações federal e municipal de cada tributo"}
_RET_PIS = {"0": "0 - PIS/COFINS/CSLL Não Retidos", "1": "1 - PIS/COFINS Retidos",
            "2": "2 - PIS/COFINS Não Retidos", "3": "3 - PIS/COFINS/CSLL Retidos",
            "4": "4 - PIS/COFINS Retidos, CSLL Não Retido",
            "5": "5 - PIS/COFINS Não Retidos, CSLL Retido"}
_EMITENTE = {"1": "Prestador", "2": "Tomador", "3": "Intermediário"}
_FINALIDADE = {"0": "NFS-e regular"}  # finNFSe; os demais códigos saem como vêm no XML


# --- formatação ----------------------------------------------------------------------------
def _dig(s):
    return re.sub(r"\D", "", s or "")


def _fone(s):
    d = _dig(s)
    if len(d) == 11:
        return f"({d[:2]}) {d[2:7]}-{d[7:]}"
    if len(d) == 10:
        return f"({d[:2]}) {d[2:6]}-{d[6:]}"
    return s or None


def _cep(s):
    d = _dig(s)
    return f"{d[:2]}.{d[2:5]}-{d[5:]}" if len(d) == 8 else s


def _ibge(s):
    d = _dig(s)
    return f"{d[:2]}.{d[2:]}" if len(d) == 7 else s


def _trib(s):
    d = _dig(s)
    return f"{d[:2]}.{d[2:4]}.{d[4:]}" if len(d) == 6 else s


def _nbs(s):
    d = _dig(s)
    return f"{d[0]}.{d[1:5]}.{d[5:7]}.{d[7:]}" if len(d) == 9 else s


def _brl(v, zero="-"):
    t = fmt_valor(v, zero)
    return t if t == "-" else f"R$ {t}"


def _dec(texto):
    try:
        return Decimal(texto) if texto else None
    except ArithmeticError:
        return None


def _brl_t(texto):
    """Dinheiro a partir do texto do XML: ausente -> '-', presente (mesmo zero) -> 'R$ 0,00'."""
    v = _dec(texto)
    return "-" if v is None else _brl(v, "0,00")


def _pct(texto):
    v = _dec(texto)
    return "-" if v is None else fmt_valor(v, "0,00") + " %"


def _dthm(s):
    try:
        return datetime.fromisoformat(s).strftime("%d/%m/%Y %H:%M:%S")
    except (TypeError, ValueError):
        return None


def _t(el, *caminho):
    return _txt(_path(el, *caminho))


def _endereco(el):
    partes = [_txt(_child(el, c)) for c in ("xLgr", "nro", "xCpl", "xBairro")]
    return ", ".join(p for p in partes if p) or None


_PARTICULAS = {"de", "da", "do", "das", "dos", "e"}


def _nome_proprio(nome):
    """'SÃO MIGUEL DOS CAMPOS' -> 'São Miguel dos Campos' (o oficial usa a grafia do IBGE nos endereços)."""
    if not nome or nome != nome.upper():
        return nome
    palavras = nome.lower().split(" ")
    return " ".join(p if (i and p in _PARTICULAS) else p.capitalize() for i, p in enumerate(palavras))




# --- documento -----------------------------------------------------------------------------
def gerar_danfse(xml: bytes, chave: str) -> bytes:
    n = parse_nfse(xml, chave)
    raiz = ET.fromstring(xml)
    inf = next((e for e in raiz.iter() if _local(e.tag) == "infNFSe"), None)
    dps = _desc(inf, "infDPS")
    emit, prest, toma, serv = _path(inf, "emit"), _path(dps, "prest"), _path(dps, "toma"), _path(dps, "serv")
    ibs_nf, ibs_dps = _path(inf, "IBSCBS"), _path(dps, "IBSCBS")

    nomes = {}  # código IBGE -> nome do município, só o que o próprio XML informa
    for cod, nome in ((_t(dps, "cLocEmi"), _t(inf, "xLocEmi")),
                      (_t(serv, "locPrest", "cLocPrestacao"), _t(inf, "xLocPrestacao")),
                      (_t(inf, "cLocIncid"), _t(inf, "xLocIncid")),
                      (_t(ibs_nf, "cLocalidadeIncid"), _t(ibs_nf, "xLocalidadeIncid"))):
        if cod and nome:
            nomes[cod] = nome

    def mun(cod, proprio=False):  # "Maceió / AL" (sem a tabela do IBGE, município fora do XML sai pelo código)
        if not cod:
            return None
        nome = nomes.get(cod, cod)
        return f"{_nome_proprio(nome) if proprio else nome} / {_UF.get(cod[:2], '-')}"

    cstat = _t(inf, "cStat")
    finalidade = _t(ibs_dps, "finNFSe")
    ident = [
        [("CHAVE DE ACESSO DA NFS-e", chave)],
        [("NÚMERO DA NFS-e", n.nNFSe), ("COMPETÊNCIA DA NFS-e", n.dCompet.strftime("%d/%m/%Y")),
         ("DATA E HORA DA EMISSÃO DA NFS-e",
          _dthm(_t(inf, "dhProc")) or n.dhEmi.strftime("%d/%m/%Y %H:%M:%S"))],
        [("NÚMERO DA DPS", _t(dps, "nDPS")), ("SÉRIE DA DPS", _t(dps, "serie")),
         ("DATA E HORA DA EMISSÃO DA DPS", _dthm(_t(dps, "dhEmi")))],
        [("EMITENTE DA NFS-e", _EMITENTE.get(_t(dps, "tpEmit") or "", "-")),
         ("SITUAÇÃO DA NFS-e", "NFS-e Gerada" if cstat in (None, "100") else f"cStat {cstat}"),
         ("FINALIDADE", _FINALIDADE.get(finalidade or "", finalidade))],
    ]
    blocos = []

    # Prestador
    end_p = _path(emit, "enderNac")
    blocos.append(("secao", "PRESTADOR / FORNECEDOR", [
        [("CNPJ / CPF / NIF", fmt_doc(n.prest_doc or n.emit_doc)),
         ("Indicador Municipal (Inscrição)", _t(prest, "IM")),
         ("Telefone", _fone(_t(prest, "fone")))],  # contato do prestador: só o da DPS, como no oficial
        [("Nome / Nome Empresarial", n.emit_nome, 2),
         ("Município / Sigla UF", mun(_t(end_p, "cMun"), proprio=True)),
         ("Código IBGE / CEP", f"{_ibge(_t(end_p, 'cMun')) or '-'} / {_cep(_t(end_p, 'CEP')) or '-'}")],
        [("Endereço", _endereco(end_p), 2), ("E-mail", _t(prest, "email"), 2)],
        [("Simples Nacional na Data de Competência", _SIMPLES.get(_t(prest, "regTrib", "opSimpNac") or "")),
         ("Regime de Apuração Tributária pelo SN", _REG_AP.get(_t(prest, "regTrib", "regApTribSN") or ""), 3)],
    ]))

    # Tomador, destinatário e intermediário
    if toma is not None:
        end_t = _path(toma, "end")
        cmun_t = _t(end_t, "endNac", "cMun")
        blocos.append(("secao", "TOMADOR / ADQUIRENTE", [
            [("CNPJ / CPF / NIF", fmt_doc(n.toma_doc)), ("Indicador Municipal (Inscrição)", _t(toma, "IM")),
             ("Telefone", _fone(_t(toma, "fone")))],
            [("Nome / Nome Empresarial", n.toma_nome, 2),
             ("Município / Sigla UF", mun(cmun_t, proprio=True)),
             ("Código IBGE / CEP", f"{_ibge(cmun_t) or '-'} / {_cep(_t(end_t, 'endNac', 'CEP')) or '-'}")],
            [("Endereço", _endereco(end_t), 2), ("E-mail", _t(toma, "email"), 2)],
        ]))
    else:
        blocos.append(("central", "TOMADOR NÃO IDENTIFICADO NA NFS-e"))
    for rotulo, bloco in (("DESTINATÁRIO DA OPERAÇÃO", _path(ibs_dps, "dest")),
                          ("INTERMEDIÁRIO DA OPERAÇÃO", _path(dps, "interm"))):
        if bloco is None:
            blocos.append(("central", f"{rotulo} NÃO IDENTIFICADO NA NFS-e"))
        else:
            doc = fmt_doc(_first_txt(bloco, "CNPJ", "CPF", "NIF"))
            blocos.append(("central", f"{rotulo}: {_t(bloco, 'xNome') or '-'} - {doc}"))

    # Serviço (a descrição cresce conforme o texto)
    loc_prest = _t(serv, "locPrest", "cLocPrestacao")
    blocos.append(("servico", [
        ("Código de Tributação Nacional/Municipal",
         f"{_trib(n.cTribNac) or '-'} / {_t(serv, 'cServ', 'cTribMun') or '-'}"),
        ("Código da NBS", _nbs(n.cNBS)),
        ("Local da Prestação / Sigla UF / País", f"{mun(loc_prest) or '-'} / -")],
        _t(inf, "xTribMun") or _t(inf, "xTribNac"), _t(serv, "cServ", "xDescServ")))

    # ISSQN
    v_inf = _path(inf, "valores")
    blocos.append(("secao", "TRIBUTAÇÃO MUNICIPAL (ISSQN)", [
        [("Tipo de Tributação do ISSQN", _TRIB_ISSQN.get(_t(dps, "valores", "trib", "tribMun", "tribISSQN") or "")),
         ("Município / Sigla UF / País de Incidência do ISSQN", f"{mun(_t(inf, 'cLocIncid')) or '-'} / -", 2)],
        [("BC ISSQN", _brl_t(_t(v_inf, "vBC"))), ("Alíquota Aplicada", _pct(_t(v_inf, "pAliqAplic"))),
         ("Retenção do ISSQN", _RET_ISSQN.get(n.tpRetISSQN, "-")), ("ISSQN Apurado", _brl_t(_t(v_inf, "vISSQN")))],
    ]))

    # Federal
    blocos.append(("secao", "TRIBUTAÇÃO FEDERAL (EXCETO CBS)", [
        [("IRRF", _brl(n.vRetIRRF)), ("Contribuição Previdenciária - Retida", _brl(n.vRetCP)),
         ("Contribuições Sociais - Retidas", _brl(n.vRetCSLL))],
        [("PIS - Débito Apuração Própria", _brl(n.vPis)), ("COFINS - Débito Apuração Própria", _brl(n.vCofins)),
         ("Descrição Contrib. Sociais - Retidas",
          _RET_PIS.get(n.tpRetPisCofins or "", n.tpRetPisCofins), 2)],
    ]))

    # IBS/CBS (a reforma tributária; notas antigas não têm o bloco)
    g = lambda *c: _t(ibs_nf, *c)  # noqa: E731
    cst = _t(dps, "IBSCBS", "valores", "trib", "gIBSCBS", "CST")
    red = " / ".join(_pct(g("valores", grupo, nome))
                     for grupo, nome in (("uf", "pRedAliqUF"), ("mun", "pRedAliqMun"), ("fed", "pRedAliqCBS")))
    base_ibs = _dec(g("valores", "vBC"))
    # Exclusões e reduções = o que saiu do valor do serviço até a base do IBS/CBS (na Gurian: o ISSQN)
    exclusoes = (max((n.vServ or Decimal("0")) - (n.vDescIncond or Decimal("0")) - base_ibs, Decimal("0"))
                 if base_ibs is not None else Decimal("0"))
    tot_ibs = _dec(g("totCIBS", "gIBS", "vIBSTot"))
    tot_cbs = _dec(g("totCIBS", "gCBS", "vCBS"))
    total_ibs_cbs = (tot_ibs or 0) + (tot_cbs or 0) if (tot_ibs is not None or tot_cbs is not None) else 0
    cod_loc = g("cLocalidadeIncid")
    blocos.append(("secao", "TRIBUTAÇÃO IBS/CBS", [
        [("CST / cClassTrib", f"{cst or '-'} / {_t(dps, 'IBSCBS', 'valores', 'trib', 'gIBSCBS', 'cClassTrib') or '-'}"),
         ("Indicador de Operação / Código IBGE Incidência / Município Incidência / Sigla UF",
          " / ".join([_t(ibs_dps, "cIndOp") or "-", cod_loc or "-", g("xLocalidadeIncid") or "-",
                      _UF.get((cod_loc or "")[:2], "-")]), 2)],
        [("Exclusões e Reduções da Base de Cálculo", _brl(exclusoes, "0,00")),
         ("Base de Cálculo Após Exclusões e Reduções", _brl_t(g("valores", "vBC"))),
         ("Red. Alíquota IBS / Red. Alíquota CBS", red),
         ("Alíquota - IBS UF / IBS Mun",
          f"{_pct(g('valores', 'uf', 'pIBSUF'))} / {_pct(g('valores', 'mun', 'pIBSMun'))}")],
        [("Alíq. Efetiva Municipal - IBS", _pct(g("valores", "mun", "pAliqEfetMun"))),
         ("Valor Apurado Municipal - IBS", _brl_t(g("totCIBS", "gIBS", "gIBSMunTot", "vIBSMun"))),
         ("Alíq. Efetiva Estadual - IBS", _pct(g("valores", "uf", "pAliqEfetUF"))),
         ("Valor Apurado Estadual - IBS", _brl_t(g("totCIBS", "gIBS", "gIBSUFTot", "vIBSUF")))],
        [("Valor Total Apurado - IBS", _brl_t(g("totCIBS", "gIBS", "vIBSTot"))),
         ("Alíquota - CBS", _pct(g("valores", "fed", "pCBS"))),
         ("Alíquota Efetiva - CBS", _pct(g("valores", "fed", "pAliqEfetCBS"))),
         ("Valor Total Apurado - CBS", _brl_t(g("totCIBS", "gCBS", "vCBS")))],
    ]))

    # Valores
    blocos.append(("secao", "VALOR TOTAL DA NFS-e", [
        [("VALOR DA OPERAÇÃO / SERVIÇO", _brl(n.vServ, "0,00")), ("Desconto Incondicionado", _brl(n.vDescIncond)),
         ("Desconto Condicionado", _brl(n.vDescCond))],
        [("Total das Retenções (ISSQN / Federais)", _brl(n.vTotalRet)),
         ("VALOR LÍQUIDO DA NFS-e", _brl(n.vLiq, "0,00")),
         ("Total do IBS/CBS", _brl(total_ibs_cbs, "0,00")),
         ("VALOR LÍQUIDO DA NFS-e + IBS/CBS", _brl_t(g("totCIBS", "vTotNF")) if g("totCIBS", "vTotNF") else "R$ 0,00",
          1, True)],
    ]))

    # Informações complementares
    info = []
    comp = _t(serv, "infoCompl", "xInfComp")
    if comp:
        info.append(f"Inf. Cont.: {comp}")
    if (pt := _path(dps, "valores", "trib", "totTrib", "pTotTrib")) is not None:
        if not comp:
            info.append("")  # o oficial deixa a 1ª linha em branco: os totais ficam sempre na 2ª
        p = lambda nome: fmt_valor(_dec(_t(pt, nome)) or Decimal("0"), "0,00")  # noqa: E731
        info.append("Totais aproximados dos Tributos cfe. Lei n° 12.741/2012: "
                    f"Federais: {p('pTotTribFed')} %; Estaduais: {p('pTotTribEst')} %; "
                    f"Municipais: {p('pTotTribMun')} %;")
    if n.chave_substituida:
        info.append(f"NFS-e substituída: {n.chave_substituida}")

    return desenhar({
        "chave": chave, "numero": n.nNFSe, "aviso": AVISO, "url_qr": URL_CONSULTA.format(chave),
        "cabecalho": {"municipio": f"{_t(inf, 'xLocEmi') or '-'} - {_UF.get((_t(dps, 'cLocEmi') or '')[:2], '-')}",
                      "amb_ger": _t(inf, "ambGer"), "tp_amb": _t(dps, "tpAmb")},
        "ident": ident, "blocos": blocos, "info": info})
