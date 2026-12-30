from typing import Callable

from nfse.cache import Cache, normalizar_cnpj
from nfse.parser import parse_nfse

TAMANHO_LOTE = 50


def _preencher_razao(cache: Cache, cnpj: str, docs) -> None:
    if cache.razao(cnpj):
        return
    for d in docs:
        if d.tipo != "NFSE":
            continue
        try:
            nota = parse_nfse(d.xml, d.chave)
        except Exception:
            continue
        if nota.emit_doc == cnpj and nota.emit_nome:
            cache.definir_razao(cnpj, nota.emit_nome)
            return
        if nota.toma_doc == cnpj and nota.toma_nome:
            cache.definir_razao(cnpj, nota.toma_nome)
            return


def sincronizar(client, cache: Cache, cnpj: str,
                progresso: Callable[[int], None] = lambda n: None) -> int:
    cnpj = normalizar_cnpj(cnpj)
    total = 0
    while True:
        ult = cache.ult_nsu(cnpj)
        lote = client.baixar_lote(cnpj, ult)
        novos = [d for d in lote.docs if d.nsu > ult]
        if not novos:
            break
        cache.salvar_lote(cnpj, novos, max(d.nsu for d in novos))
        _preencher_razao(cache, cnpj, novos)
        total += len(novos)
        progresso(total)
        if len(lote.docs) < TAMANHO_LOTE:
            break
    return total
