from nfse.formato import separar_cnpjs


def test_separa_cnpjs_colados_de_planilha_e_texto():
    texto = "11.223.344/0001-86\n55667788000186; 11.222.333/0001-81,\t\n\n 11223344000186 "
    assert separar_cnpjs(texto) == ["11.223.344/0001-86", "55667788000186", "11.222.333/0001-81",
                                    "11223344000186"]


def test_separar_vazio():
    assert separar_cnpjs("  \n ") == []
