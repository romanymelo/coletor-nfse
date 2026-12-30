from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app.py"


def test_app_renderiza_sem_excecoes(tmp_path, monkeypatch):
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not at.exception
    assert any(b.label == "Baixar notas" and b.disabled for b in at.button)
    assert (tmp_path / "dados" / "cache.sqlite").exists()


def test_adiciona_varios_cnpjs_colados(tmp_path, monkeypatch):
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    at.text_area(key="novo_cnpj").set_value("11.223.344/0001-86\n55667788000186\n11111111111111").run()
    [b for b in at.button if b.label == "Adicionar"][0].click().run()
    from nfse.cache import Cache
    cnpjs = [c for c, _ in Cache(tmp_path / "dados" / "cache.sqlite").listar_empresas()]
    assert sorted(cnpjs) == ["11223344000186", "55667788000186"]
    assert any("11111111111111" in e.value for e in at.error)
    assert any("2 empresa(s) adicionada(s)" in s.value for s in at.success)


def test_marcar_todas_e_remover_marcadas_limpa_tudo(tmp_path, monkeypatch):
    from nfse.cache import Cache
    dados = tmp_path / "dados"
    monkeypatch.setenv("NFSE_DADOS", str(dados))
    dados.mkdir()
    cache = Cache(dados / "cache.sqlite")
    cache.adicionar_empresa("11223344000186")
    cache.adicionar_empresa("55667788000186")
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    [b for b in at.button if b.label == "Marcar todas"][0].click().run()
    [b for b in at.button if b.label == "Remover marcadas"][0].click().run()
    assert len(cache.listar_empresas()) == 2  # ainda pede confirmação
    [b for b in at.button if b.label == "Confirmar remoção"][0].click().run()
    assert cache.listar_empresas() == []
    assert not at.exception


def test_so_relatorio_roda_sem_xml_e_pdf(tmp_path, monkeypatch):
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    chamadas = []

    def lote_falso(client, cache, cnpjs, meses, base, xml, pdf, papeis, progresso,
                   so_relatorio=False):
        chamadas.append((xml, pdf, so_relatorio))
        return []

    monkeypatch.setattr("nfse.lote.executar_lote", lote_falso)
    monkeypatch.setattr("nfse.adn.AdnClient", lambda cert: None)
    at = AppTest.from_file(str(APP), default_timeout=30)
    at.session_state["rodando"] = "relatorio"
    at.run()
    assert not at.exception
    assert chamadas == [(False, False, True)]
    assert at.session_state["rodando"] is False
    assert any(b.label == "Baixar só o relatório" for b in at.button)


def test_escolher_pasta_preenche_o_campo(tmp_path, monkeypatch):
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    monkeypatch.setattr("nfse.config.escolher_pasta", lambda inicial: r"D:\Clientes\NFSe")
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    [b for b in at.button if b.label == "Escolher pasta…"][0].click().run()
    assert not at.exception
    assert [t for t in at.text_input if t.label == "Pasta de saída"][0].value == r"D:\Clientes\NFSe"


def test_marcar_e_desmarcar_todas(tmp_path, monkeypatch):
    from nfse.cache import Cache
    dados = tmp_path / "dados"
    monkeypatch.setenv("NFSE_DADOS", str(dados))
    dados.mkdir()
    cache = Cache(dados / "cache.sqlite")
    cache.adicionar_empresa("11223344000186")
    cache.adicionar_empresa("55667788000186")
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    [b for b in at.button if b.label == "Marcar todas"][0].click().run()
    assert sorted(at.session_state["sel_empresas"]) == ["11223344000186", "55667788000186"]
    [b for b in at.button if b.label == "Desmarcar todas"][0].click().run()
    assert at.session_state["sel_empresas"] == []
    assert not at.exception


def test_empresas_em_ordem_alfabetica_e_remover_marcadas(tmp_path, monkeypatch):
    from nfse.cache import Cache
    dados = tmp_path / "dados"
    monkeypatch.setenv("NFSE_DADOS", str(dados))
    dados.mkdir()
    cache = Cache(dados / "cache.sqlite")
    cache.adicionar_empresa("11223344000186")
    cache.adicionar_empresa("55667788000186")
    cache.adicionar_empresa("11222333000181")
    with cache._tx() as con:
        con.execute("UPDATE empresas SET razao='Zeta Ltda' WHERE cnpj='11223344000186'")
        con.execute("UPDATE empresas SET razao='Álamo ME' WHERE cnpj='55667788000186'")
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    assert at.multiselect(key="sel_empresas").options[0].startswith("Álamo")  # sem acento no critério
    assert at.multiselect(key="sel_empresas").options[1].startswith("Zeta")
    assert "11.222.333" in at.multiselect(key="sel_empresas").options[2]  # sem razão vai para o fim
    at.multiselect(key="sel_empresas").set_value(["11223344000186"]).run()
    [b for b in at.button if b.label == "Remover marcadas"][0].click().run()
    assert len(cache.listar_empresas()) == 3  # ainda pede confirmação
    [b for b in at.button if b.label == "Confirmar remoção"][0].click().run()
    assert [c for c, _ in cache.listar_empresas()] == ["11222333000181", "55667788000186"]
    assert not at.exception


def test_calendario_escolhe_mes_e_periodo(tmp_path, monkeypatch):
    from datetime import date
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not at.exception
    ano = at.session_state["cal_ano"]
    assert at.session_state["mes_ini"] == at.session_state["mes_fim"]  # começa no mês anterior
    pode = [m for m in range(1, 13) if f"{ano}-{m:02d}" <= f"{date.today().year}-{date.today().month:02d}"]
    primeiro, ultimo = pode[0], pode[-1] if len(pode) > 1 else pode[0]
    at.button(key=f"mes_{ano}-{primeiro:02d}").click().run()
    assert at.session_state["mes_ini"] == at.session_state["mes_fim"] == f"{ano}-{primeiro:02d}"
    assert at.session_state["cal_esperando_fim"] is True
    at.button(key=f"mes_{ano}-{ultimo:02d}").click().run()
    assert (at.session_state["mes_ini"], at.session_state["mes_fim"]) == (
        f"{ano}-{primeiro:02d}", f"{ano}-{ultimo:02d}")
    assert at.session_state["cal_esperando_fim"] is False
    antes = at.session_state["cal_ano"]
    at.button(key="ano_menos").click().run()
    assert at.session_state["cal_ano"] == antes - 1  # navega entre os anos


def test_resultado_abre_em_janela_e_nao_aumenta_a_pagina(tmp_path, monkeypatch):
    from nfse.lote import ResultadoEmpresa
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    at = AppTest.from_file(str(APP), default_timeout=30)
    at.session_state["resultados"] = [ResultadoEmpresa("11223344000186", "X", 5, 1, [], None)]
    at.session_state["abrir_resultado"] = True
    at.run()
    assert not at.exception
    assert len(at.dataframe) == 1  # a tabela do resultado aparece (dentro da janela)
    assert "abrir_resultado" not in at.session_state  # abre uma vez, não a cada interação
    assert any(b.key == "ver_resultado" for b in at.button)  # reabrir o último resultado
    assert not any("card_resultado" in str(e) for e in at.main)  # sem cartão embaixo da página


def test_andamento_do_download_aparece_no_cartao_das_empresas(tmp_path, monkeypatch):
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    vistos = []

    def lote_falso(client, cache, cnpjs, meses, base, xml, pdf, papeis, progresso, so_relatorio=False):
        for c in cnpjs:
            progresso(c, "Concluído")
        vistos.append(len(cnpjs))
        return []

    monkeypatch.setattr("nfse.lote.executar_lote", lote_falso)
    monkeypatch.setattr("nfse.adn.AdnClient", lambda cert: None)
    from nfse.cache import Cache
    dados = tmp_path / "dados"
    dados.mkdir()
    Cache(dados / "cache.sqlite").adicionar_empresa("11223344000186")
    at = AppTest.from_file(str(APP), default_timeout=30)
    at.session_state["sel_empresas"] = ["11223344000186"]
    at.session_state["rodando"] = True
    at.run()
    assert not at.exception
    assert vistos == [1]
    assert at.session_state["rodando"] is False


def test_pasta_vazia_desabilita_baixar(tmp_path, monkeypatch):
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    campo = [t for t in at.text_input if t.label == "Pasta de saída"][0]
    campo.set_value("  ").run()
    assert any("Informe a pasta de saída." in c.value for c in at.caption)


def test_lote_trava_widgets_e_destrava_no_fim(tmp_path, monkeypatch):
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    chamadas = []

    def lote_falso(*a, **k):
        chamadas.append(1)
        return []

    monkeypatch.setattr("nfse.lote.executar_lote", lote_falso)
    monkeypatch.setattr("nfse.adn.AdnClient", lambda cert: None)
    at = AppTest.from_file(str(APP), default_timeout=30)
    at.session_state["rodando"] = True
    at.run()
    assert not at.exception
    assert chamadas == [1]
    assert at.session_state["rodando"] is False
    assert not any("Não mexa na tela" in w.value for w in at.warning)


def test_pdfs_pendentes_rodam_com_tela_travada(tmp_path, monkeypatch):
    from nfse.cache import Cache
    from nfse.lote import ResultadoEmpresa

    dados = tmp_path / "dados"
    monkeypatch.setenv("NFSE_DADOS", str(dados))
    dados.mkdir()
    Cache(dados / "cache.sqlite").adicionar_empresa("11223344000186")
    chamadas = []

    def lote_falso(client, cache, cnpjs, meses, base, xml, pdf, papeis, progresso):
        chamadas.append((cnpjs, xml, pdf))
        return [ResultadoEmpresa("11223344000186", None, 0, 0, [], None)]

    monkeypatch.setattr("nfse.lote.executar_lote", lote_falso)
    monkeypatch.setattr("nfse.adn.AdnClient", lambda cert: None)
    at = AppTest.from_file(str(APP), default_timeout=30)
    at.session_state["resultados"] = [ResultadoEmpresa("11223344000186", "X", 5, 0, ["CH1"], None)]
    at.session_state["params"] = dict(meses=["2026-10"], base=str(tmp_path), papeis={"PRESTADOR"})
    at.session_state["rodando"] = "pendentes"
    at.run()
    assert not at.exception
    assert chamadas == [(["11223344000186"], False, True)]
    assert at.session_state["rodando"] is False
    assert at.session_state["resultados"][0].falhas_pdf == []
    assert at.session_state["resultados"][0].prestador == 5


def test_botao_do_whatsapp_abre_o_link(tmp_path, monkeypatch):
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    abertos = []
    monkeypatch.setattr("webbrowser.open", abertos.append)
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    at.button(key="whatsapp").click().run()
    assert abertos == ["https://wa.me/5582998017293?text=Ol%C3%A1%21%20Vim%20pelo%20programa%20Coletor%20NFS-e."]
    assert not at.exception


def test_pasta_relativa_e_recusada(tmp_path, monkeypatch):
    monkeypatch.setenv("NFSE_DADOS", str(tmp_path / "dados"))
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    at.text_input(key="pasta_base").set_value("saida").run()
    assert any("caminho completo" in c.value for c in at.caption)
