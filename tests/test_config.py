from datetime import date

import pytest

from nfse.config import (escolher_pasta, ler_config, mes_anterior, meses_entre, salvar_config,
                         selecionar_mes)


def test_calendario_primeiro_clique_escolhe_um_mes_e_espera_o_final():
    assert selecionar_mes("2026-10", "2026-10", False, "2026-03") == ("2026-03", "2026-03", True)


def test_calendario_segundo_clique_depois_fecha_o_periodo():
    assert selecionar_mes("2026-03", "2026-03", True, "2026-06") == ("2026-03", "2026-06", False)


def test_calendario_segundo_clique_antes_inverte_o_periodo():
    assert selecionar_mes("2026-06", "2026-06", True, "2026-03") == ("2026-03", "2026-06", False)


def test_calendario_segundo_clique_no_mesmo_mes_fica_com_um_mes_so():
    assert selecionar_mes("2026-03", "2026-03", True, "2026-03") == ("2026-03", "2026-03", False)


class _Proc:
    def __init__(self, stdout):
        self.stdout = stdout


def test_escolher_pasta_retorna_caminho_escolhido(monkeypatch):
    visto = {}

    def run(cmd, **kw):
        visto["cmd"] = cmd
        return _Proc("C:/Clientes/NFSe\n")

    monkeypatch.setattr("nfse.config.subprocess.run", run)
    assert escolher_pasta(r"C:\inicial") == r"C:\Clientes\NFSe"
    assert visto["cmd"][-1] == r"C:\inicial"


def test_escolher_pasta_usa_dialogo_da_janela_quando_existe(monkeypatch):
    def run(*a, **k):
        raise AssertionError("não deve abrir subprocesso dentro do .exe")

    monkeypatch.setattr("nfse.config.subprocess.run", run)
    monkeypatch.setattr("nfse.config.DIALOGO_PASTA", lambda inicial: "E:/Saida")
    assert escolher_pasta("C:/x") == r"E:\Saida"


def test_escolher_pasta_cancelada_retorna_none(monkeypatch):
    monkeypatch.setattr("nfse.config.subprocess.run", lambda cmd, **kw: _Proc(""))
    assert escolher_pasta("") is None


def test_config_ida_e_volta(tmp_path):
    p = tmp_path / "dados" / "config.json"
    assert ler_config(p) == {}
    salvar_config({"pasta_base": "C:/saida"}, p)
    assert ler_config(p) == {"pasta_base": "C:/saida"}


def test_config_nunca_grava_senha_nem_pfx(tmp_path):
    p = tmp_path / "config.json"
    salvar_config({"pasta_base": "x", "senha": "segredo", "pfx": "abc"}, p)
    texto = p.read_text(encoding="utf-8")
    assert "segredo" not in texto and "pfx" not in texto and "senha" not in texto


def test_config_corrompida_vira_vazia(tmp_path):
    p = tmp_path / "config.json"
    p.write_text("{nao json", encoding="utf-8")
    assert ler_config(p) == {}


def test_mes_anterior():
    assert mes_anterior(date(2026, 11, 21)) == "2026-10"
    assert mes_anterior(date(2026, 1, 5)) == "2025-12"


def test_meses_entre():
    assert meses_entre("2026-10", "2026-10") == ["2026-10"]
    assert meses_entre("2025-11", "2026-02") == ["2025-11", "2025-12", "2026-01", "2026-02"]
    with pytest.raises(ValueError):
        meses_entre("2026-10", "2026-09")
