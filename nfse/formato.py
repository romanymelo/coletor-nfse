"""Formatação de valores, documentos e datas no padrão brasileiro."""
import re
from datetime import date
from decimal import Decimal


def separar_cnpjs(texto: str) -> list[str]:
    """Separa CNPJs colados (um por linha, ou separados por vírgula, ponto e vírgula ou espaço)."""
    return [t for t in re.split(r"[\s,;]+", texto) if t]


def fmt_valor(v: Decimal | None, zero: str = "-") -> str:
    if v is None or v == 0:
        return zero
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(v: Decimal | None) -> str:
    return "-" if v is None or v == 0 else fmt_valor(v) + "%"


def fmt_doc(doc: str | None) -> str:
    if not doc:
        return "-"
    if re.fullmatch(r"[0-9A-Z]{12}\d{2}", doc):  # CNPJ, numérico ou alfanumérico
        return f"{doc[:2]}.{doc[2:5]}.{doc[5:8]}/{doc[8:12]}-{doc[12:]}"
    if len(doc) == 11 and doc.isdigit():
        return f"{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}"
    return doc


def fmt_data(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def fmt_competencia(mes: str) -> str:
    """'2026-10' -> '10/2026'."""
    ano, m = mes.split("-")
    return f"{m}/{ano}"
