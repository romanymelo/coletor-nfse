import io

from pypdf import PdfReader

from nfse.danfse import AVISO, gerar_danfse
from tests.helpers_nfse import xml_nota

CHAVE = "27043022211223344000186000000000006526117284046644"
NS = "http://www.sped.fazenda.gov.br/nfse"


def _texto(pdf: bytes) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)


def _paginas(pdf: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf)).pages)


def xml_completo(ibs: bool = False, toma: bool = True, subst: str | None = None) -> bytes:
    """NFS-e sintética com a mesma estrutura de uma nota real (nenhum dado de cliente)."""
    toma_xml = """<toma><CNPJ>33445566000186</CNPJ><IM>0900000000</IM><xNome>TOMADOR EXEMPLO LTDA</xNome>
      <end><endNac><cMun>2704302</cMun><CEP>57000000</CEP></endNac><xLgr>RUA DO TOMADOR</xLgr>
      <nro>143</nro><xBairro>CENTRO</xBairro></end><fone>8233330002</fone>
      <email>TOMADOR@EXEMPLO.COM.BR</email></toma>""" if toma else ""
    ibs_nf = """<IBSCBS><cLocalidadeIncid>4106902</cLocalidadeIncid><xLocalidadeIncid>Curitiba</xLocalidadeIncid>
      <valores><vBC>1864.32</vBC><uf><pIBSUF>0.10</pIBSUF><pRedAliqUF>60.00</pRedAliqUF>
      <pAliqEfetUF>0.04</pAliqEfetUF></uf><mun><pIBSMun>0.00</pIBSMun><pRedAliqMun>60.00</pRedAliqMun>
      <pAliqEfetMun>0.00</pAliqEfetMun></mun>
      <fed><pCBS>0.90</pCBS><pRedAliqCBS>60.00</pRedAliqCBS><pAliqEfetCBS>0.36</pAliqEfetCBS></fed></valores>
      <totCIBS><vTotNF>1990.00</vTotNF><gIBS><vIBSTot>0.05</vIBSTot><gIBSUFTot><vIBSUF>0.05</vIBSUF></gIBSUFTot>
      <gIBSMunTot><vIBSMun>0.00</vIBSMun></gIBSMunTot></gIBS><gCBS><vCBS>0.42</vCBS></gCBS></totCIBS></IBSCBS>""" if ibs else ""
    ibs_dps = """<IBSCBS><finNFSe>0</finNFSe><cIndOp>050101</cIndOp><valores><trib><gIBSCBS><CST>000</CST>
      <cClassTrib>000001</cClassTrib></gIBSCBS></trib></valores></IBSCBS>""" if ibs else ""
    subst_xml = f"<subst><chSubstda>{subst}</chSubstda></subst>" if subst else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<NFSe xmlns="{NS}"><infNFSe Id="NFS{CHAVE}"><xLocEmi>Maceió</xLocEmi><xLocPrestacao>Maceió</xLocPrestacao>
  <nNFSe>65</nNFSe><cLocIncid>2704302</cLocIncid><xLocIncid>Maceió</xLocIncid>
  <xTribNac>Perícias, laudos, exames técnicos e análises técnicas.</xTribNac>
  <xTribMun>Serviços De Perícia Técnica Relacionados À Segurança Do Trabalho
</xTribMun><ambGer>2</ambGer><cStat>100</cStat><dhProc>2026-11-20T02:41:45-03:00</dhProc>
  <emit><CNPJ>11223344000186</CNPJ><IM>12345</IM><xNome>PRESTADOR EXEMPLO LTDA</xNome>
    <enderNac><xLgr>RUA EXEMPLO</xLgr><nro>2</nro><xBairro>CENTRO</xBairro><cMun>2704302</cMun>
    <UF>AL</UF><CEP>57000000</CEP></enderNac><fone>8233330003</fone><email>EMIT@EXEMPLO.COM.BR</email></emit>
  <valores><vBC>1942.00</vBC><pAliqAplic>4.00</pAliqAplic><vISSQN>77.68</vISSQN><vTotalRet>10.00</vTotalRet>
    <vLiq>1932.00</vLiq></valores>{ibs_nf}
  <DPS><infDPS><tpAmb>1</tpAmb><dhEmi>2026-11-20T02:41:28-03:00</dhEmi><serie>900</serie><nDPS>57</nDPS>
    <dCompet>2026-11-20</dCompet><tpEmit>1</tpEmit><cLocEmi>2704302</cLocEmi>{subst_xml}
    <prest><CNPJ>11223344000186</CNPJ><fone>8233330001</fone><email>prest@exemplo.com.br</email>
    <regTrib><opSimpNac>3</opSimpNac><regApTribSN>1</regApTribSN></regTrib></prest>
    {toma_xml}
    <serv><locPrest><cLocPrestacao>2704302</cLocPrestacao></locPrest>
      <cServ><cTribNac>170901</cTribNac><cTribMun>001</cTribMun><xDescServ>1 CONSULTORIA TÉCNICA. 1.900,00</xDescServ>
      <cNBS>114150000</cNBS></cServ><infoCompl><xInfComp>Trib aprox R$: 261,20 Federal</xInfComp></infoCompl></serv>
    <valores><vServPrest><vServ>1942.00</vServ></vServPrest>
      <trib><tribMun><tribISSQN>1</tribISSQN><tpRetISSQN>1</tpRetISSQN></tribMun>
      <tribFed><piscofins><CST>01</CST><vPis>12.00</vPis><vCofins>55.00</vCofins><tpRetPisCofins>0</tpRetPisCofins></piscofins>
      <vRetCP>5.00</vRetCP><vRetIRRF>3.00</vRetIRRF><vRetCSLL>2.00</vRetCSLL></tribFed>
      <totTrib><pTotTrib><pTotTribFed>13.45</pTotTribFed><pTotTribEst>0.00</pTotTribEst>
      <pTotTribMun>4.00</pTotTribMun></pTotTrib></totTrib></trib></valores>
    {ibs_dps}</infDPS></DPS></infNFSe></NFSe>""".encode()


def test_danfse_gerado_tem_aviso_e_campos():
    pdf = gerar_danfse(xml_nota("1408"), CHAVE)
    assert pdf.startswith(b"%PDF")
    t = _texto(pdf)
    assert AVISO not in t and "não oficial" not in t  # a página é igual à do oficial, sem faixa
    assert PdfReader(io.BytesIO(pdf)).metadata.subject == AVISO  # a origem fica nas propriedades do arquivo
    assert CHAVE in t
    assert "1408" in t
    assert "4.435,20" in t and "3.953,98" in t
    assert "77.889.900/0001-66" in t
    assert "11.222.333/0001-81" in t
    assert "06/10/2026" in t


def test_danfse_sem_tomador_nao_quebra():
    t = _texto(gerar_danfse(xml_nota("1419", sem_toma=True), CHAVE))
    assert "1419" in t
    assert "TOMADOR NÃO IDENTIFICADO NA NFS-e" in t


def test_layout_do_danfse_v2_do_portal_nacional():
    pdf = gerar_danfse(xml_completo(), CHAVE)
    assert _paginas(pdf) == 1
    t = _texto(pdf)
    for esperado in [
        "DANFSe v2.0", "Documento Auxiliar da NFS-e", "Município: Maceió - AL",
        "Ambiente Gerador: 2", "Tipo de Ambiente: 1", "CHAVE DE ACESSO DA NFS-e", CHAVE,
        "NÚMERO DA NFS-e", "COMPETÊNCIA DA NFS-e", "20/11/2026", "DATA E HORA DA EMISSÃO DA NFS-e",
        "20/11/2026 02:41:45",  # emissão da NFS-e = dhProc (a da DPS é a outra, 02:41:28)
        "NÚMERO DA DPS", "SÉRIE DA DPS", "20/11/2026 02:41:28", "EMITENTE DA NFS-e", "Prestador",
        "SITUAÇÃO DA NFS-e", "NFS-e Gerada", "FINALIDADE",
        "PRESTADOR / FORNECEDOR", "11.223.344/0001-86", "(82) 3333-0001", "PRESTADOR EXEMPLO LTDA",
        "Maceió / AL", "27.04302 / 57.000-000", "RUA EXEMPLO, 2, CENTRO",
        "Optante - Microempresa", "Regime de apuração dos tributos federais e municipal pelo Simples Nacional",
        "TOMADOR / ADQUIRENTE", "33.445.566/0001-86", "0900000000", "(82) 3333-0002", "TOMADOR EXEMPLO LTDA",
        "27.04302 / 57.000-000", "RUA DO TOMADOR, 143, CENTRO",
        "DESTINATÁRIO DA OPERAÇÃO NÃO IDENTIFICADO NA NFS-e",
        "INTERMEDIÁRIO DA OPERAÇÃO NÃO IDENTIFICADO NA NFS-e",
        "SERVIÇO PRESTADO", "17.09.01 / 001", "1.1415.00.00", "Maceió / AL / -",
        "Serviços De Perícia Técnica Relacionados À Segurança Do Trabalho",
        "1 CONSULTORIA TÉCNICA. 1.900,00",
        "TRIBUTAÇÃO MUNICIPAL (ISSQN)", "Operação Tributável", "Não Retido", "R$ 1.942,00", "4,00 %",
        "R$ 77,68",
        "TRIBUTAÇÃO FEDERAL (EXCETO CBS)", "R$ 3,00", "R$ 5,00", "R$ 2,00", "R$ 12,00", "R$ 55,00",
        "0 - PIS/COFINS/CSLL Não Retidos",
        "TRIBUTAÇÃO IBS/CBS", "Alíq. Efetiva Municipal - IBS", "Alíq. Efetiva Estadual - IBS",
        "VALOR TOTAL DA NFS-e", "VALOR DA OPERAÇÃO / SERVIÇO",
        "Total das Retenções (ISSQN / Federais)", "R$ 10,00", "VALOR LÍQUIDO DA NFS-e", "R$ 1.932,00",
        "INFORMAÇÕES COMPLEMENTARES", "Inf. Cont.: Trib aprox R$: 261,20 Federal",
        "Totais aproximados dos Tributos cfe. Lei n° 12.741/2012: Federais: 13,45 %; "
        "Estaduais: 0,00 %; Municipais: 4,00 %;",
        "DATA CIENTIFICAÇÃO:", "IDENTIFICAÇÃO E ASSINATURA", "N° NFS-e / CHAVE NFS-e", f"65 / {CHAVE}",
    ]:
        assert esperado in t, esperado


def _y_do_texto(pdf: bytes, trecho: str) -> float:
    achados = []

    def visitor(texto, cm, tm, fonte, tamanho):
        if trecho in texto:
            achados.append(round(tm[5], 1))

    PdfReader(io.BytesIO(pdf)).pages[0].extract_text(visitor_text=visitor)
    return achados[0]


def test_linha_dos_totais_aproximados_fica_sempre_na_mesma_altura_como_no_oficial():
    # sem texto complementar o oficial deixa a 1ª linha em branco: "Totais aproximados" não sobe
    com = gerar_danfse(xml_completo(), CHAVE)
    sem = gerar_danfse(xml_completo().replace(
        b"<infoCompl><xInfComp>Trib aprox R$: 261,20 Federal</xInfComp></infoCompl>", b""), CHAVE)
    assert "Inf. Cont." in _texto(com) and "Inf. Cont." not in _texto(sem)
    assert _y_do_texto(com, "Totais aproximados") == _y_do_texto(sem, "Totais aproximados")


def test_qr_code_igual_ao_do_oficial_nivel_m_e_url_sem_barra():
    from nfse.danfse import URL_CONSULTA
    from nfse.danfse_pdf import _qr_imagem
    assert URL_CONSULTA.format(CHAVE) == "https://www.nfse.gov.br/ConsultaPublica?tpc=1&chave=" + CHAVE
    img = _qr_imagem(URL_CONSULTA.format(CHAVE))
    assert img.size == (450, 450)  # versão 6 (41 módulos) + 2 de margem, 10 px por módulo: como o do oficial


def test_usa_as_fontes_do_oficial_quando_o_windows_as_tem():
    from pathlib import Path

    import pytest
    if not (Path(r"C:\Windows\Fonts\arialbd.ttf").exists() and Path(r"C:\Windows\Fonts\micross.ttf").exists()):
        pytest.skip("fontes do Windows indisponíveis")
    fontes = set()
    for f in PdfReader(io.BytesIO(gerar_danfse(xml_completo(), CHAVE))).pages[0]["/Resources"]["/Font"].values():
        fontes.add(f.get_object()["/BaseFont"])
    assert any("Arial" in x for x in fontes) and any("MicrosoftSansSerif" in x for x in fontes)


def test_valor_comprido_e_cortado_com_reticencias_como_no_oficial():
    # o oficial corta por palavra e termina com " ..." quando o valor não cabe na célula
    xml = xml_completo().replace(b"<opSimpNac>3</opSimpNac>", b"<opSimpNac>3</opSimpNac>")
    assert "Optante - Microempresa ou Empresa de ..." in _texto(gerar_danfse(xml, CHAVE))


def test_espacos_repetidos_viram_um_so_como_no_oficial():
    xml = xml_completo().replace(b"Federal</xInfComp>", b"Federal   AA45DF</xInfComp>")
    assert "Federal AA45DF" in _texto(gerar_danfse(xml, CHAVE))


def test_descricao_gigante_continua_numa_pagina_so():
    longa = " ".join(f"sessão{i} de fisioterapia" for i in range(400)).encode()
    xml = xml_completo().replace("1 CONSULTORIA TÉCNICA. 1.900,00".encode(), longa)
    pdf = gerar_danfse(xml, CHAVE)
    assert _paginas(pdf) == 1
    t = _texto(pdf)
    assert "..." in t and "DATA CIENTIFICAÇÃO:" in t and "INFORMAÇÕES COMPLEMENTARES" in t


def test_descricao_do_servico_usa_a_do_municipio_e_cai_na_nacional():
    t = _texto(gerar_danfse(xml_completo(), CHAVE))
    assert "Serviços De Perícia Técnica Relacionados À Segurança Do Trabalho" in t
    sem_mun = xml_completo().replace(
        "<xTribMun>Serviços De Perícia Técnica Relacionados À Segurança Do Trabalho\n</xTribMun>".encode(), b"")
    assert "Perícias, laudos, exames técnicos e análises técnicas." in _texto(gerar_danfse(sem_mun, CHAVE))


def test_ibs_cbs_preenchido_quando_a_nota_tem_o_bloco():
    t = _texto(gerar_danfse(xml_completo(ibs=True), CHAVE))
    for esperado in ["000 / 000001", "050101 / 4106902 / Curitiba / PR", "R$ 1.864,32",
                     "0,10 % / 0,00 %", "R$ 0,05", "R$ 0,42", "0,90 %", "0,36 %", "R$ 1.990,00",
                     "60,00 % / 60,00 % / 60,00 %",
                     "NFS-e regular"]:  # finNFSe = 0 (no oficial, a "Finalidade" da nota)
        assert esperado in t, esperado
    # Exclusões e Reduções = valor do serviço - base do IBS/CBS (1.942,00 - 1.864,32 = 77,68):
    # o mesmo valor do ISSQN, então "R$ 77,68" aparece duas vezes (ISSQN apurado + exclusões)
    assert t.count("R$ 77,68") == 2


def test_nao_optante_do_simples_fica_com_o_o_minusculo_como_no_oficial():
    xml = xml_completo().replace(b"<opSimpNac>3</opSimpNac><regApTribSN>1</regApTribSN>",
                                 b"<opSimpNac>1</opSimpNac>")
    t = _texto(gerar_danfse(xml, CHAVE))
    assert "Não optante" in t and "Não Optante" not in t


def test_telefone_e_email_do_prestador_vem_da_dps_como_no_oficial():
    # emit e prest trazem contatos diferentes; o DANFSe oficial usa os de prest (DPS)
    t = _texto(gerar_danfse(xml_completo(), CHAVE))
    assert "(82) 3333-0001" in t and "prest@exemplo.com.br" in t
    assert "(82) 3333-0003" not in t and "EMIT@EXEMPLO.COM.BR" not in t


def test_municipio_de_prestador_e_tomador_em_nome_proprio_e_o_resto_como_no_xml():
    # XML da Gurian: municípios em caixa alta. O oficial escreve "Maceió / AL" nos endereços
    # (vem da tabela do IBGE) e mantém "MACEIÓ" no cabeçalho, no local da prestação e na incidência.
    xml = (xml_completo().replace("<xLocEmi>Maceió</xLocEmi>".encode(), "<xLocEmi>MACEIÓ</xLocEmi>".encode())
           .replace("<xLocPrestacao>Maceió</xLocPrestacao>".encode(), "<xLocPrestacao>MACEIÓ</xLocPrestacao>".encode())
           .replace("<xLocIncid>Maceió</xLocIncid>".encode(), "<xLocIncid>MACEIÓ</xLocIncid>".encode()))
    t = _texto(gerar_danfse(xml, CHAVE))
    assert "Município: MACEIÓ - AL" in t
    assert "MACEIÓ / AL / -" in t
    assert t.count("Maceió / AL") >= 2  # prestador e tomador


def test_prestador_sem_contato_na_dps_fica_sem_contato_mesmo_que_o_emit_tenha():
    # nota da Gurian: contatos só no emit; o oficial mostra "-" (não cai no cadastro do emit)
    xml = xml_completo().replace(b"<fone>8233330001</fone><email>prest@exemplo.com.br</email>", b"")
    t = _texto(gerar_danfse(xml, CHAVE))
    for ausente in ("(82) 3333-0001", "prest@exemplo.com.br", "(82) 3333-0003", "EMIT@EXEMPLO.COM.BR"):
        assert ausente not in t, ausente


def test_nota_substituta_informa_a_chave_substituida():
    t = _texto(gerar_danfse(xml_completo(subst="CHAVEANTIGA123"), CHAVE))
    assert "CHAVEANTIGA123" in t


def test_sem_bloco_ibs_cbs_segue_o_oficial():
    # o DANFSe oficial mostra "R$ 0,00" nos totais de IBS/CBS quando a nota não tem o bloco
    t = _texto(gerar_danfse(xml_completo(ibs=False), CHAVE))
    assert t.count("R$ 0,00") >= 3
