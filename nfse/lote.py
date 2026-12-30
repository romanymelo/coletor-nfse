from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from nfse.adn import ErroAdn
from nfse.cache import Cache, normalizar_cnpj
from nfse.exportar import exportar
from nfse.sincronizar import sincronizar


@dataclass
class ResultadoEmpresa:
    cnpj: str
    razao: str | None = None
    prestador: int = 0
    tomador: int = 0
    falhas_pdf: list[str] = field(default_factory=list)
    erro: str | None = None
    ilegiveis: int = 0
    pdf_gerados: int = 0


def executar_lote(client, cache: Cache, cnpjs: list[str], meses: list[str], base: Path,
                  xml: bool, pdf: bool, papeis: set[str],
                  progresso: Callable[[str, str], None],
                  so_relatorio: bool = False) -> list[ResultadoEmpresa]:
    resultados = []
    for bruto in cnpjs:
        cnpj = normalizar_cnpj(bruto)
        res = ResultadoEmpresa(cnpj=cnpj)
        try:
            progresso(cnpj, "Sincronizando…")
            novos = sincronizar(client, cache, cnpj,
                                lambda n, c=cnpj: progresso(c, f"{n} documentos novos"))
            if novos == 0:
                progresso(cnpj, "0 documentos novos")
            progresso(cnpj, "Exportando…")
            out = exportar(cache, client, cnpj, meses, base, xml, pdf, papeis, so_relatorio)
            res.prestador = out.get("PRESTADOR", 0)
            res.tomador = out.get("TOMADOR", 0)
            res.falhas_pdf = list(out.get("falhas_pdf", []))
            res.ilegiveis = out.get("ilegiveis", 0)
            res.pdf_gerados = out.get("pdf_gerados", 0)
            progresso(cnpj, "Concluído")
        except Exception as exc:
            res.erro = str(exc) if isinstance(exc, ErroAdn) else f"{type(exc).__name__}: {exc}"
            progresso(cnpj, f"Erro: {res.erro}")
        res.razao = cache.razao(cnpj)
        resultados.append(res)
    return resultados
