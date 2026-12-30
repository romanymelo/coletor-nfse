"""Desenho do DANFSe v2.0 do Portal Nacional: mesmas medidas, fontes e logo do documento oficial.

As posições vêm da análise do PDF oficial (gerado pelo PDFsharp): página 595 x 842 pt, grade de 4
colunas iguais, linhas de 19,1 pt, rótulos em Arial Negrito 6 pt e valores em Microsoft Sans Serif 7 pt.
As duas fontes são lidas da pasta de fontes do Windows; em outro sistema cai para Helvetica.
"""
import io
import os
from pathlib import Path

from PIL import Image
from reportlab.graphics.barcode import qrencoder
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

LARGURA, ALTURA = 595.0, 842.0
X0, X1 = 8.5, 586.8
COL = (X1 - X0) / 4  # 144,575
PAD = 3.4  # recuo do texto dentro da célula
ALT = 19.1  # altura de uma linha de campos
ENTRELINHA = 7.925  # texto corrido (descrição, informações complementares); medido no oficial
FATOR = 0.79  # distância do topo do texto à linha-base, em múltiplos do corpo da fonte (medido no oficial)
CINZA = 0.949
LOGO = Path(__file__).resolve().parent / "assets" / "logo_nfse.png"


def _registrar_fontes():
    pasta = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    try:
        pdfmetrics.registerFont(TTFont("DANFSe-Arial-Bold", str(pasta / "arialbd.ttf")))
        pdfmetrics.registerFont(TTFont("DANFSe-MS-Sans-Serif", str(pasta / "micross.ttf")))
        return "DANFSe-Arial-Bold", "DANFSe-MS-Sans-Serif"
    except Exception:  # sem as fontes do Windows: a diagramação é a mesma, só muda a letra
        return "Helvetica-Bold", "Helvetica"


NEGRITO, NORMAL = _registrar_fontes()


def _largura(texto, fonte, tam):
    return pdfmetrics.stringWidth(texto, fonte, tam)


def _numa_linha(texto, fonte, tam, larg):
    """Valor de uma linha só: se não couber, corta por palavra e termina com ' ...' (como o oficial)."""
    t = " ".join(str(texto if texto not in (None, "") else "-").split())
    if _largura(t, fonte, tam) <= larg:
        return t
    palavras = t.split(" ")
    while palavras and _largura(" ".join(palavras) + " ...", fonte, tam) > larg:
        palavras.pop()
    return (" ".join(palavras) + " ...") if palavras else "..."


def quebrar(texto, fonte, tam, larg):
    """Texto corrido: quebra por palavra, respeitando as quebras de linha do XML."""
    linhas = []
    for paragrafo in str(texto).split("\n"):
        atual = ""
        for palavra in paragrafo.split():  # o oficial junta espaços repetidos num só
            teste = f"{atual} {palavra}" if atual else palavra
            if _largura(teste, fonte, tam) <= larg or not atual:
                atual = teste
            else:
                linhas.append(atual)
                atual = palavra
        linhas.append(atual)
    return linhas


class _Folha:
    def __init__(self, c):
        self.c = c

    def texto(self, x, top, s, fonte, tam, centro=False):
        if not s:
            return
        self.c.setFillGray(0)
        self.c.setFont(fonte, tam)
        base = ALTURA - top - FATOR * tam
        (self.c.drawCentredString if centro else self.c.drawString)(x, base, s)

    def linha(self, x0, y, x1, espessura=0.5):
        self.c.setStrokeGray(0)
        self.c.setLineWidth(espessura)
        self.c.line(x0, ALTURA - y, x1, ALTURA - y)

    def fundo(self, x0, top, x1, bottom):
        self.c.setFillGray(CINZA)
        self.c.rect(x0, ALTURA - bottom, x1 - x0, bottom - top, stroke=0, fill=1)

    def secao(self, y_t, linhas, titulo=None):
        """Linha de abertura + linhas de campos. Devolve o y da abertura da próxima seção."""
        self.linha(X0, y_t, X1)
        top0 = y_t + 0.2
        for i, linha in enumerate(linhas):  # primeiro os fundos cinza, depois o texto
            top, col = top0 + i * ALT, 0
            if i == 0 and titulo:
                self.fundo(X0, top, X0 + COL, top + ALT)
                col = 1
            for cel in linha:
                span = cel[2] if len(cel) > 2 else 1
                if len(cel) > 3 and cel[3]:
                    self.fundo(X0 + col * COL, top, X0 + (col + span) * COL, top + ALT)
                col += span
        for i, linha in enumerate(linhas):
            top, col = top0 + i * ALT, 0
            if i == 0 and titulo:
                self.texto(X0 + PAD, top + 1.1, titulo, NEGRITO, 7)
                col = 1
            for cel in linha:
                rotulo, valor = cel[0], cel[1]
                span = cel[2] if len(cel) > 2 else 1
                x = X0 + col * COL + PAD
                self.texto(x, top + 0.9, rotulo, NEGRITO, 6)
                self.texto(x, top + 7.9, _numa_linha(valor, NORMAL, 7, span * COL - 2 * PAD), NORMAL, 7)
                col += span
        return y_t + 0.4 + len(linhas) * ALT

    def central(self, y, texto):
        self.linha(X0, y, X1)
        self.texto((X0 + X1) / 2, y + 1.2, texto, NORMAL, 7, centro=True)
        return y + 8.4

    def servico(self, y_t, linha1, trib, descricao, limite):
        """Serviço prestado: a descrição cresce conforme o texto; `limite` é até onde ela pode ir."""
        self.linha(X0, y_t, X1)
        top = y_t + 0.2
        self.fundo(X0, top, X0 + COL, top + ALT)
        self.texto(X0 + PAD, top + 1.1, "SERVIÇO PRESTADO", NEGRITO, 7)
        for i, (rotulo, valor) in enumerate(linha1, start=1):
            x = X0 + i * COL + PAD
            self.texto(x, top + 0.9, rotulo, NEGRITO, 6)
            self.texto(x, top + 7.9, _numa_linha(valor, NORMAL, 7, COL - 2 * PAD), NORMAL, 7)
        top += ALT
        self.texto(X0 + PAD, top + 1.0, _numa_linha(trib, NORMAL, 7, X1 - X0 - 2 * PAD), NORMAL, 7)
        top += 12.0
        self.texto(X0 + PAD, top + 1.1, "Descrição do Serviço", NEGRITO, 6)
        linhas = quebrar(descricao or "-", NORMAL, 7, X1 - X0 - 2 * PAD)
        maximo = max(int((limite - top - 11.6) / ENTRELINHA), 1)
        if len(linhas) > maximo:  # texto gigante: corta para o quadro caber na folha
            linhas = linhas[:maximo]
            linhas[-1] = _numa_linha(linhas[-1] + " ...", NORMAL, 7, 1e9)
        for k, s in enumerate(linhas):
            self.texto(X0 + PAD, top + 8.1 + k * ENTRELINHA, s, NORMAL, 7)
        return top + 11.6 + ENTRELINHA * len(linhas) + 0.1


def _qr_imagem(url):
    """QR Code como o do oficial: correção de erro M, 2 módulos de margem, 10 px por módulo."""
    for versao in range(1, 41):
        qr = qrencoder.QRCode(versao, qrencoder.QRErrorCorrectLevel.M)
        qr.addData(url)
        try:
            qr.make()
            break
        except Exception:  # texto grande demais para esta versão: tenta a próxima
            continue
    n, modulo, margem = qr.getModuleCount(), 10, 2
    lado = (n + 2 * margem) * modulo
    img = Image.new("L", (lado, lado), 255)
    for r in range(n):
        for col in range(n):
            if qr.isDark(r, col):
                x, y = (col + margem) * modulo, (r + margem) * modulo
                img.paste(0, (x, y, x + modulo, y + modulo))
    return img


def _info_linhas(info):
    return [s for texto in info for s in quebrar(texto, NORMAL, 7, X1 - X0 - 2 * PAD)]


def desenhar(spec: dict) -> bytes:
    """Desenha o DANFSe a partir do dicionário montado em nfse.danfse e devolve os bytes do PDF."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(LARGURA, ALTURA))
    c.setTitle(f"DANFSe {spec['numero']}")
    c.setSubject(spec["aviso"])
    c.setCreator("Coletor NFS-e")
    c.setKeywords("DANFSe; gerado a partir do XML; não oficial")
    f = _Folha(c)

    c.setStrokeGray(0)
    c.setLineWidth(1)
    c.rect(5, ALTURA - 837, 585, 832)  # moldura da página

    # Cabeçalho
    cab = spec["cabecalho"]
    for a, b in ((X0, 153.1), (153.1, 442.2), (442.2, X1)):
        f.fundo(a, 5.7, b, 39.7)
    f.linha(X0, 39.9, X1)
    c.drawImage(str(LOGO), 11.9, ALTURA - 33.2, width=115.7, height=22.9, mask="auto")
    f.texto(297.6, 13.7, "DANFSe v2.0", NEGRITO, 9, centro=True)
    f.texto(297.6, 24.0, "Documento Auxiliar da NFS-e", NEGRITO, 9, centro=True)
    f.texto(445.6, 12.4, f"Município: {cab['municipio']}", NORMAL, 8)
    f.texto(445.6, 21.2, f"Ambiente Gerador: {cab['amb_ger'] or '-'}", NORMAL, 6)
    f.texto(445.6, 28.0, f"Tipo de Ambiente: {cab['tp_amb'] or '-'}", NORMAL, 6)

    # Identificação, QR Code e texto de autenticidade
    f.fundo(X0, 105.1, X0 + COL, 125.3)  # célula "Emitente" em cinza
    for k, linha in enumerate(spec["ident"]):
        top = 44.9 + k * 20.24
        span = 3 if len(linha) == 1 else 1
        for i, (rotulo, valor) in enumerate(linha):
            x = X0 + PAD + i * COL
            f.texto(x, top + 0.6, rotulo, NEGRITO, 7)
            f.texto(x, top + 8.5, _numa_linha(valor, NORMAL, 7, span * COL - 2 * PAD), NORMAL, 7)
    c.drawImage(ImageReader(_qr_imagem(spec["url_qr"])), 492.0, ALTURA - 89.8, width=45, height=45)
    for k, s in enumerate(("A autenticidade desta NFS-e pode ser verificada",
                           "pela leitura deste código QR ou pela consulta da",
                           "chave de acesso no portal nacional da NFS-e")):
        f.texto(445.6, 92.7 + k * 6.8, s, NORMAL, 6)

    # Blocos: prestador, tomador, serviço, tributos e valores
    info = _info_linhas(spec["info"])
    altura_info = 13.5 + ENTRELINHA * len(info) + 4
    y = 125.6
    blocos = spec["blocos"]
    for i, bloco in enumerate(blocos):
        if bloco[0] == "secao":
            y = f.secao(y, bloco[2], bloco[1])
        elif bloco[0] == "central":
            y = f.central(y, bloco[1])
        else:  # serviço: a descrição pode ocupar até onde as seções seguintes e o rodapé deixarem
            depois = sum(0.4 + ALT * len(b[2]) if b[0] == "secao" else 8.4 for b in blocos[i + 1:])
            y = f.servico(y, bloco[1], bloco[2], bloco[3], 790 - altura_info - depois)

    # Informações complementares
    f.linha(X0, y, X1)
    f.texto(X0 + PAD, y + 1.3, "INFORMAÇÕES COMPLEMENTARES", NEGRITO, 7)
    for k, s in enumerate(info):
        f.texto(X0 + PAD, y + 13.5 + k * ENTRELINHA, s, NORMAL, 7)

    # Quadro de ciência/assinatura, fixo no pé da página
    c.setLineWidth(1)
    for a, b in ((9.0, 153.6), (153.6, 298.1), (298.1, 587.3)):  # cada célula tem as 4 bordas, como no oficial
        f.linha(a - 0.5, 795.8, b + 0.5, 1.0)
        f.linha(a - 0.5, 815.9, b + 0.5, 1.0)
        c.line(a, ALTURA - 796.3, a, ALTURA - 816.4)
        c.line(b, ALTURA - 796.3, b, ALTURA - 816.4)
    f.texto(12.9, 797.2, "DATA CIENTIFICAÇÃO:", NEGRITO, 6)
    f.texto(157.5, 797.2, "IDENTIFICAÇÃO E ASSINATURA", NEGRITO, 6)
    f.texto(302.0, 797.2, "N° NFS-e / CHAVE NFS-e", NEGRITO, 6)
    f.texto(302.0, 804.1, f"{spec['numero']} / {spec['chave']}", NORMAL, 7)

    c.showPage()
    c.save()
    return buf.getvalue()
