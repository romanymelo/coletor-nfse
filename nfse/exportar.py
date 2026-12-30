"""Seleção das notas por competência, resumo e exportação de XML/PDF/relatório."""
import os
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from nfse.adn import ErroAdn
from nfse.cache import normalizar_cnpj
from nfse.danfse import gerar_danfse
from nfse.parser import Nota, parse_evento, parse_nfse

LIMITE_FALHAS_DANFSE = 3
PASTA_GERADO = "PDF (gerado - não oficial)"
PAPEIS = ("PRESTADOR", "TOMADOR")
_CAMPOS = ("vServ", "vDescIncond", "vDescCond", "vDR", "vLiq", "vRetCP", "vRetIRRF",
           "vRetCSLL", "vISSQN", "vPis", "vCofins", "vIBSUF", "vIBSMun", "vCBS", "vIBSSN", "vCBSSN")


@dataclass
class NotaSit:
    nota: Nota
    situacao: str


def _num(n: Nota):
    return (0, int(n.nNFSe)) if (n.nNFSe or "").isdigit() else (1, n.nNFSe or "")


def _notas_e_xml(cache, cnpj):
    notas, ilegiveis = [], 0
    por_chave = {d.chave: d for d in cache.docs(cnpj, "NFSE")}  # ordenado por NSU: fica o maior
    for d in por_chave.values():
        try:
            notas.append((parse_nfse(d.xml, d.chave), d.xml))
        except Exception:  # XML malformado: não derruba a exportação, mas é contado
            ilegiveis += 1
    return notas, ilegiveis


def _situacoes(cache, cnpj, notas):
    canceladas, substituidas = set(), {n.chave_substituida for n, _ in notas if n.chave_substituida}
    for d in cache.docs(cnpj, "EVENTO"):
        try:
            ev = parse_evento(d.xml)
        except Exception:
            continue
        if ev.tipo == "cancelamento":
            canceladas.add(ev.chave)
        elif ev.tipo == "substituicao":
            substituidas.add(ev.chave)
    return canceladas, substituidas


def _separar(cache, cnpj, meses, notas):
    canceladas, substituidas = _situacoes(cache, cnpj, notas)
    r = {m: {p: [] for p in PAPEIS} for m in meses}
    for n, xml in sorted(notas, key=lambda t: _num(t[0])):
        mes = n.dCompet.strftime("%Y-%m")
        if mes not in r:
            continue
        sit = ("Cancelada" if n.chave in canceladas
               else "Substituída" if n.chave in substituidas else "Regular")
        if (n.prest_doc or n.emit_doc) == cnpj:
            r[mes]["PRESTADOR"].append((NotaSit(n, sit), xml))
        if n.toma_doc == cnpj:
            r[mes]["TOMADOR"].append((NotaSit(n, sit), xml))
    return r


def notas_do_periodo(cache, cnpj: str, meses: list[str]) -> dict[str, dict[str, list[NotaSit]]]:
    cnpj = normalizar_cnpj(cnpj)
    sep = _separar(cache, cnpj, meses, _notas_e_xml(cache, cnpj)[0])
    return {m: {p: [s for s, _ in lst] for p, lst in d.items()} for m, d in sep.items()}


def _z(v):
    return v if v is not None else Decimal("0")


def _iss_retido(n: Nota):
    return _z(n.vISSQN) if n.tpRetISSQN in (2, 3) else Decimal("0")


def retencoes(n: Nota) -> Decimal:
    return _iss_retido(n) + _z(n.vRetCP) + _z(n.vRetIRRF) + _z(n.vRetCSLL)


def resumo(notas: list[NotaSit]) -> dict:
    reg = [s.nota for s in notas if s.situacao == "Regular"]
    r = {"regular": len(reg),
         "cancelada": sum(s.situacao == "Cancelada" for s in notas),
         "substituida": sum(s.situacao == "Substituída" for s in notas),
         "total": len(notas)}
    for c in _CAMPOS:
        r[c] = sum((_z(getattr(n, c)) for n in reg), Decimal("0"))
    r["vTotalRet"] = sum((n.vTotalRet if n.vTotalRet is not None else retencoes(n) for n in reg),
                         Decimal("0"))
    r["vISSQN_retido"] = sum((_iss_retido(n) for n in reg), Decimal("0"))
    r["total_retencoes"] = r["vISSQN_retido"] + r["vRetCP"] + r["vRetIRRF"] + r["vRetCSLL"]
    r["total_impostos"] = r["vISSQN"] + r["vPis"] + r["vCofins"]
    r["total_ibscbs"] = r["vIBSUF"] + r["vIBSMun"] + r["vCBS"] + r["vIBSSN"] + r["vCBSSN"]
    return r


def nome_pasta(nome: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", nome).strip(" .")


def _gravar(destino: Path, dados: bytes):
    """Grava inteiro ou não grava: fechar o programa no meio não deixa PDF cortado."""
    tmp = destino.with_name(destino.name + ".tmp")
    tmp.write_bytes(dados)
    os.replace(tmp, destino)


def exportar(cache, client, cnpj: str, meses: list[str], base: Path, xml: bool, pdf: bool,
             papeis: set[str], so_relatorio: bool = False) -> dict:
    """so_relatorio=True: sem pastas, XML nem PDF — só os relatórios direto em `base`."""
    from nfse.relatorio import gerar_relatorio  # relatorio importa resumo daqui
    cnpj = normalizar_cnpj(cnpj)
    razao = cache.razao(cnpj)
    pasta = Path(base) / nome_pasta(f"{cnpj} - {razao}" if razao else cnpj)
    notas, ilegiveis = _notas_e_xml(cache, cnpj)
    sep = _separar(cache, cnpj, meses, notas)
    out = {"PRESTADOR": 0, "TOMADOR": 0, "falhas_pdf": [], "ilegiveis": ilegiveis, "pdf_gerados": 0}
    gerado_em = datetime.now()
    seguidas = 0  # disjuntor: falhas consecutivas do DANFSe nesta chamada
    for mes in meses:
        for papel in (p for p in PAPEIS if p in papeis):
            itens = sep[mes][papel]
            out[papel] += len(itens)
            if so_relatorio:
                Path(base).mkdir(parents=True, exist_ok=True)
                nome = nome_pasta(f"{razao + ' - ' if razao else ''}{cnpj} - "
                                  f"{mes[5:]}.{mes[:4]} - RELATORIO {papel}")
                gerar_relatorio(Path(base) / f"{nome}.pdf", razao or "", cnpj, papel, mes,
                                [s for s, _ in itens], gerado_em, ilegiveis)
                continue
            dir_papel = pasta / mes / papel
            dir_papel.mkdir(parents=True, exist_ok=True)
            for s, conteudo in itens:
                arq = nome_pasta(f"{s.nota.nNFSe}_{s.nota.chave}")
                if xml:
                    (dir_papel / "XML").mkdir(exist_ok=True)
                    (dir_papel / "XML" / f"{arq}.xml").write_bytes(conteudo)
                if pdf:
                    (dir_papel / "PDF").mkdir(exist_ok=True)
                    destino = dir_papel / "PDF" / f"{arq}.pdf"
                    gerado = dir_papel / PASTA_GERADO / f"{arq}.pdf"
                    if not destino.exists():
                        oficial = None
                        if seguidas < LIMITE_FALHAS_DANFSE:
                            try:
                                oficial = client.baixar_danfse(s.nota.chave)
                                seguidas = 0
                            except ErroAdn:
                                seguidas += 1
                        if oficial is not None:
                            _gravar(destino, oficial)
                        else:  # modo híbrido: oficial pendente, gera o não oficial
                            out["falhas_pdf"].append(s.nota.chave)
                            try:
                                pdf_local = gerar_danfse(conteudo, s.nota.chave)
                            except Exception:  # sem PDF gerado; a nota segue pendente
                                pdf_local = None
                            if pdf_local is not None:
                                gerado.parent.mkdir(exist_ok=True)
                                _gravar(gerado, pdf_local)
                                out["pdf_gerados"] += 1
                    if destino.exists() and gerado.exists():  # oficial chegou: some o gerado
                        gerado.unlink()
                        if not any(gerado.parent.iterdir()):
                            gerado.parent.rmdir()
            gerar_relatorio(dir_papel / f"RELATORIO {papel} {mes}.pdf", razao or "", cnpj,
                            papel, mes, [s for s, _ in itens], gerado_em, ilegiveis)
    return out
