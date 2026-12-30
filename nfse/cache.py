import re
import shutil
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from nfse.adn import DocDFe


def normalizar_cnpj(cnpj: str) -> str:
    """Tira a pontuação; o CNPJ pode ter letras (IN RFB 2.229/2024), então vai em maiúsculas."""
    return re.sub(r"[^0-9A-Za-z]", "", cnpj).upper()


def _cnpj_valido(c: str) -> bool:
    if not re.fullmatch(r"[0-9A-Z]{12}\d{2}", c) or c == c[0] * 14:
        return False
    for n in (12, 13):
        pesos = list(range(n - 7, 1, -1)) + list(range(9, 1, -1))
        soma = sum((ord(d) - 48) * p for d, p in zip(c[:n], pesos))  # letra vale ASCII - 48
        dv = 0 if soma % 11 < 2 else 11 - soma % 11
        if int(c[n]) != dv:
            return False
    return True


_CRIAR_DOCS = ("CREATE TABLE IF NOT EXISTS {} (chave TEXT NOT NULL, tipo TEXT NOT NULL, "
               "nsu INTEGER NOT NULL, cnpj TEXT NOT NULL, xml BLOB NOT NULL, "
               "PRIMARY KEY (cnpj, chave, tipo, nsu))")


class Cache:
    def __init__(self, caminho: Path):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with self._tx() as con:
            con.execute("CREATE TABLE IF NOT EXISTS empresas ("
                        "cnpj TEXT PRIMARY KEY, razao TEXT, ult_nsu INTEGER NOT NULL DEFAULT 0)")
            con.execute(_CRIAR_DOCS.format("docs"))
        self._migrar_docs()

    def _migrar_docs(self):
        """Bancos antigos tinham a chave (chave, tipo, nsu), sem o CNPJ: a mesma nota entregue a
        duas empresas com o mesmo NSU perdia a segunda cópia. Recria a tabela com o CNPJ na chave,
        guardando antes uma cópia do arquivo em cache.sqlite.bak."""
        with self._tx() as con:
            pk = {r[1] for r in con.execute("PRAGMA table_info(docs)") if r[5]}
        if "cnpj" in pk:
            return
        shutil.copy2(self.caminho, self.caminho.with_name(self.caminho.name + ".bak"))
        with self._tx() as con:
            con.execute(_CRIAR_DOCS.format("docs_novo"))
            con.execute("INSERT INTO docs_novo SELECT chave, tipo, nsu, cnpj, xml FROM docs")
            con.execute("DROP TABLE docs")
            con.execute("ALTER TABLE docs_novo RENAME TO docs")

    @contextmanager
    def _tx(self):
        with closing(sqlite3.connect(self.caminho)) as con:
            with con:
                yield con

    def listar_empresas(self) -> list[tuple[str, str | None]]:
        with self._tx() as con:
            return [(c, r) for c, r in con.execute("SELECT cnpj, razao FROM empresas ORDER BY cnpj")]

    def adicionar_empresa(self, cnpj: str):
        cnpj = normalizar_cnpj(cnpj)
        if not _cnpj_valido(cnpj):
            raise ValueError("CNPJ inválido")
        with self._tx() as con:
            con.execute("INSERT OR IGNORE INTO empresas (cnpj) VALUES (?)", (cnpj,))

    def remover_empresa(self, cnpj: str):
        cnpj = normalizar_cnpj(cnpj)
        with self._tx() as con:
            con.execute("DELETE FROM docs WHERE cnpj = ?", (cnpj,))
            con.execute("DELETE FROM empresas WHERE cnpj = ?", (cnpj,))

    def ult_nsu(self, cnpj: str) -> int:
        with self._tx() as con:
            r = con.execute("SELECT ult_nsu FROM empresas WHERE cnpj = ?",
                            (normalizar_cnpj(cnpj),)).fetchone()
        return r[0] if r else 0

    def definir_razao(self, cnpj: str, razao: str):
        with self._tx() as con:
            con.execute("UPDATE empresas SET razao = ? WHERE cnpj = ?",
                        (razao, normalizar_cnpj(cnpj)))

    def razao(self, cnpj: str) -> str | None:
        with self._tx() as con:
            r = con.execute("SELECT razao FROM empresas WHERE cnpj = ?",
                            (normalizar_cnpj(cnpj),)).fetchone()
        return r[0] if r else None

    def salvar_lote(self, cnpj: str, docs: list[DocDFe], novo_ult_nsu: int):
        cnpj = normalizar_cnpj(cnpj)
        with self._tx() as con:
            con.execute("INSERT OR IGNORE INTO empresas (cnpj) VALUES (?)", (cnpj,))
            con.executemany(
                "INSERT OR IGNORE INTO docs (chave, tipo, nsu, cnpj, xml) VALUES (?, ?, ?, ?, ?)",
                [(d.chave, d.tipo, d.nsu, cnpj, d.xml) for d in docs])
            con.execute("UPDATE empresas SET ult_nsu = ? WHERE cnpj = ?", (novo_ult_nsu, cnpj))

    def docs(self, cnpj: str, tipo: str) -> list[DocDFe]:
        with self._tx() as con:
            rows = con.execute("SELECT nsu, chave, tipo, xml FROM docs "
                               "WHERE cnpj = ? AND tipo = ? ORDER BY nsu",
                               (normalizar_cnpj(cnpj), tipo)).fetchall()
        return [DocDFe(nsu=n, chave=c, tipo=t, xml=bytes(x)) for n, c, t, x in rows]
