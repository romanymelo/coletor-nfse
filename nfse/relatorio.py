"""Relatório PDF de conferência das NFS-e (A4 paisagem), no layout do modelo do usuário."""
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import (BaseDocTemplate, Frame, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Table, TableStyle)

from nfse.exportar import NotaSit, resumo, retencoes
from nfse.formato import fmt_competencia, fmt_data, fmt_doc, fmt_pct, fmt_valor

__all__ = ["gerar_relatorio", "fmt_valor", "fmt_doc"]

VERMELHO, CINZA, CLARO = "#D32F2F", "#777777", "#BBBBBB"
ZEBRA = colors.HexColor("#F2F2F2")
LARG, ALT = landscape(A4)
MARGEM, TOPO, BASE = 20, 56, 26

_ALINHA = {"e": TA_LEFT, "d": TA_RIGHT, "c": TA_CENTER}
_EST = {k: ParagraphStyle(k, fontName="Helvetica", fontSize=7, leading=8.6, alignment=a)
        for k, a in _ALINHA.items()}
_EST_CAB = {k: ParagraphStyle("c" + k, parent=s, leading=7.6) for k, s in _EST.items()}


class _Canvas(canvas.Canvas):
    """Adia o desenho das páginas para escrever 'Página X de Y'."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._paginas = []

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            self.setFont("Helvetica", 6)
            self.setFillColor(colors.HexColor(CINZA))
            self.drawRightString(LARG - MARGEM, 12, f"Página {self._pageNumber} de {total}")
            super().showPage()
        super().save()


# --- células das linhas: cada função devolve linhas (texto, cor) com cor None/"g"/"r" ---

def _v(valor, vermelho=False):
    t = fmt_valor(valor)
    return (t, "r" if vermelho and t != "-" else None)


def _parte(n, papel):
    nome, doc = (n.toma_nome, n.toma_doc) if papel == "PRESTADOR" else (n.emit_nome, n.emit_doc)
    if not nome and not doc:
        return [("-", None)]
    return [(nome or "-", None), (fmt_doc(doc), "g")]


def _datas(n):
    linhas = [(fmt_data(n.dCompet), None)]
    if n.dhEmi.date() != n.dCompet:
        linhas.append((fmt_data(n.dhEmi.date()), None))
    return linhas


def _issqn(n):
    if n.tpRetISSQN is None:
        return [("-", None)]
    ret = n.tpRetISSQN in (2, 3)
    return [("Retido", "r") if ret else ("Não retido", None),
            (fmt_pct(n.pAliqAplic), None), _v(n.vISSQN, ret)]


def _servico(n):
    linhas = [_v(n.vServ)]
    if retencoes(n) > 0 or (n.vTotalRet or 0) > 0:
        linhas.append(_v(n.vLiq, True))
    return linhas


COLUNAS = [  # (rótulo, sub-rótulos, largura, alinhamento, conteúdo)
    ("NOTA", ["nNFSe"], 54, "e", lambda n, p: [(n.nNFSe, None)]),
    ("DATAS", ["dCompet", "dhEmi"], 50, "e", lambda n, p: _datas(n)),
    (None, ["xNome", "CNPJ/CPF"], 184, "e", _parte),
    ("LOCAL / SERVIÇO", ["xLocIncid", "cTribNac", "cNBS"], 78, "e",
     lambda n, p: [((n.xLocIncid or "-").upper(), None), (n.cTribNac or "-", "g"),
                   (n.cNBS or "-", "g")]),
    ("ISSQN", ["tpRetISSQN", "pAliqAplic", "vISSQN"], 56, "d", lambda n, p: _issqn(n)),
    ("TPRET", ["PisCofins"], 34, "c", lambda n, p: [(n.tpRetPisCofins or "-", None)]),
    ("PIS/COFINS", ["CST", "vPis", "vCofins"], 50, "d",
     lambda n, p: [(n.CST or "-", None), _v(n.vPis), _v(n.vCofins)]),
    ("IBS/CBS", ["vIBSUF", "vIBSMun", "vCBS"], 46, "d",
     lambda n, p: [_v(n.vIBSUF), _v(n.vIBSMun), _v(n.vCBS)]),
    ("CP", ["vRetCP"], 44, "d", lambda n, p: [_v(n.vRetCP, True)]),
    ("IRRF", ["vRetIRRF"], 44, "d", lambda n, p: [_v(n.vRetIRRF, True)]),
    ("PIS/COFINS/ CSLL", ["vRetCSLL"], 50, "d", lambda n, p: [_v(n.vRetCSLL, True)]),
    ("DESC/DED", ["vDescIncond", "vDescCond", "vDR"], 50, "d",
     lambda n, p: [_v(n.vDescIncond), _v(n.vDescCond), _v(n.vDR)]),
    ("SERVIÇO", ["vServ", "vLiq"], 62, "d", lambda n, p: _servico(n)),
]


def _markup(linhas, regular):
    out = []
    for texto, cor in linhas:
        t = escape(str(texto))
        if not regular:
            out.append(f'<font color="{CLARO}"><strike>{t}</strike></font>')
        elif cor:
            out.append(f'<font color="{VERMELHO if cor == "r" else CINZA}">{t}</font>')
        else:
            out.append(t)
    return "<br/>".join(out)


def _cab(rotulo, subs, alinha):
    sub = "".join(f'<br/><font size="5.5" color="{CINZA}">{s}</font>' for s in subs)
    return Paragraph(f"<b>{escape(rotulo)}</b>{sub}", _EST_CAB[alinha])


def _tabela_notas(notas: list[NotaSit], papel: str, res: dict) -> Table:
    outro = "TOMADOR" if papel == "PRESTADOR" else "PRESTADOR"
    dados = [[_cab(r or outro, s, a) for r, s, _, a, _ in COLUNAS]]
    for s in notas:
        regular = s.situacao == "Regular"
        linha = [Paragraph(_markup(f(s.nota, papel), regular), _EST[a])
                 for _, _, _, a, f in COLUNAS]
        if not regular:
            rot = f'<font color="{VERMELHO}"><b>{escape(s.situacao)}</b></font>'
            linha[0] = Paragraph(_markup([(s.nota.nNFSe, None)], False) + "<br/>" + rot, _EST["e"])
        dados.append(linha)
    total = [Paragraph("<b>Total (só Regular)</b>", _EST["e"])] + [""] * (len(COLUNAS) - 2)
    total.append(Paragraph(f"<b>{fmt_valor(res['vServ'], '0,00')}<br/>"
                           f"{fmt_valor(res['vLiq'], '0,00')}</b>", _EST["d"]))
    dados.append(total)
    t = Table(dados, colWidths=[c[2] for c in COLUNAS], repeatRows=1)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.black),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, ZEBRA]),
        ("LINEABOVE", (0, -1), (-1, -1), 1.2, colors.black),
        ("SPAN", (0, -1), (-2, -1)),
    ]))
    return t


# --- página de resumo ---

def _bloco(titulo, itens, total=None, vermelho=False):
    est_e = ParagraphStyle("re", parent=_EST["e"], fontSize=7, leading=9)
    est_d = ParagraphStyle("rd", parent=est_e, alignment=TA_RIGHT)

    def val(v, negrito=False):
        t = str(v) if isinstance(v, int) else fmt_valor(v, "0,00")
        cor = CLARO if not v else VERMELHO if vermelho else None
        t = f"<b>{t}</b>" if negrito else t
        return Paragraph(f'<font color="{cor}">{t}</font>' if cor else t, est_d)

    dados = [[Paragraph(f"<b>{escape(titulo)}</b>", est_e), ""]]
    dados += [[Paragraph(escape(rot), est_e), val(v)] for rot, v in itens]
    estilo = [("SPAN", (0, 0), (1, 0)), ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
              ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    fim = len(dados)
    if total is not None:
        dados.append([Paragraph("<b>Total</b>", est_e), val(total, True)])
        estilo.append(("LINEABOVE", (0, -1), (-1, -1), 1, colors.black))
    estilo.append(("ROWBACKGROUNDS", (0, 1), (-1, fim - 1), [colors.white, ZEBRA]))
    t = Table(dados, colWidths=[108, 50])
    t.setStyle(TableStyle(estilo))
    return t


def _resumo(r: dict) -> Table:
    blocos = [
        _bloco("DOCUMENTOS", [("Regular", r["regular"]), ("Cancelada", r["cancelada"]),
                              ("Substituída", r["substituida"])], r["total"]),
        _bloco("TOTAIS (SÓ REGULAR)", [(k, r[k]) for k in
                                        ("vServ", "vDescIncond", "vDescCond", "vDR",
                                         "vTotalRet", "vLiq")]),
        _bloco("RETENÇÕES (SÓ REGULAR)",
               [("vISSQN retido", r["vISSQN_retido"]), ("vRetCP", r["vRetCP"]),
                ("vRetIRRF", r["vRetIRRF"]), ("vRetCSLL (PIS+COFINS+CSLL)", r["vRetCSLL"])],
               r["total_retencoes"], vermelho=True),
        _bloco("IMPOSTOS (SÓ REGULAR)", [(k, r[k]) for k in ("vISSQN", "vPis", "vCofins")],
               r["total_impostos"]),
        _bloco("IBS/CBS (SÓ REGULAR)", [(k, r[k]) for k in
                                         ("vIBSUF", "vIBSMun", "vCBS", "vIBSSN", "vCBSSN")],
               r["total_ibscbs"]),
    ]
    t = Table([blocos], colWidths=[160] * 5)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 1),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 1)]))
    return t


def _cabecalho(linha1, periodo, titulo, gerado_em):
    def desenhar(c, doc):
        c.saveState()
        c.setFont("Helvetica-Bold", 11)
        c.drawString(MARGEM, ALT - MARGEM - 9, linha1)
        c.setFont("Helvetica", 10)
        c.drawString(MARGEM, ALT - MARGEM - 23, periodo)
        c.setFont("Helvetica-Bold", 10)
        c.drawCentredString(LARG / 2, ALT - MARGEM - 40, titulo)
        c.setFont("Helvetica", 6)
        c.setFillColor(colors.HexColor(CINZA))
        c.drawString(MARGEM, 12, gerado_em.strftime("Gerado pelo Coletor NFS-e em %d/%m/%Y às %H:%M"))
        c.restoreState()
    return desenhar


def gerar_relatorio(destino: Path, razao: str, cnpj: str, papel: str, competencia: str,
                    notas: list[NotaSit], gerado_em: datetime, ilegiveis: int = 0) -> None:
    titulo = "NFS-e EMITIDAS" if papel == "PRESTADOR" else "NFS-e RECEBIDAS"
    linha1 = f"{razao} — {fmt_doc(cnpj)}" if razao else fmt_doc(cnpj)
    mes = fmt_competencia(competencia)
    periodo = f"Período: {mes} a {mes} (por data de competência) · Situação: Todas"
    res = resumo(notas)

    def frame():
        return Frame(MARGEM, BASE, LARG - 2 * MARGEM, ALT - MARGEM - TOPO - BASE,
                     leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

    doc = BaseDocTemplate(str(destino), pagesize=(LARG, ALT), title=f"{titulo} {competencia}")
    doc.addPageTemplates([
        PageTemplate("notas", [frame()], onPage=_cabecalho(linha1, periodo, titulo, gerado_em)),
        PageTemplate("resumo", [frame()],
                     onPage=_cabecalho(linha1, periodo, f"RESUMO — {titulo}", gerado_em)),
    ])
    aviso = []
    if ilegiveis:  # nota que não foi lida não entra na tabela nem nos totais: o relatório avisa
        s = "s" if ilegiveis > 1 else ""
        aviso = [Paragraph(
            f"<b>ATENÇÃO:</b> {ilegiveis} nota{s} desta empresa não {'puderam' if s else 'pôde'} ser "
            f"lida{s} (XML inválido) e não consta{'m' if s else ''} nesta tabela nem nos totais.",
            ParagraphStyle("aviso", parent=_EST["e"], fontSize=9, leading=11,
                           textColor=colors.HexColor(VERMELHO), spaceAfter=8))]
    doc.build([_tabela_notas(notas, papel, res), NextPageTemplate("resumo"), PageBreak(),
               *aviso, _resumo(res)], canvasmaker=_Canvas)
