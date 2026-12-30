from nfse.formato import fmt_doc, separar_cnpjs


def test_separa_cnpjs_colados_de_planilha_e_texto():
    texto = "11.223.344/0001-86\n55667788000186; 11.222.333/0001-81,\t\n\n 11223344000186 "
    assert separar_cnpjs(texto) == ["11.223.344/0001-86", "55667788000186", "11.222.333/0001-81",
                                    "11223344000186"]


def test_separar_vazio():
    assert separar_cnpjs("  \n ") == []


def test_fmt_doc_cnpj_numerico_alfanumerico_e_cpf():
    assert fmt_doc("11222333000181") == "11.222.333/0001-81"
    assert fmt_doc("12ABC34501DE35") == "12.ABC.345/01DE-35"
    assert fmt_doc("52998224725") == "529.982.247-25"
    assert fmt_doc("12ABC34501DE3") == "12ABC34501DE3"  # incompleto: devolve como veio
