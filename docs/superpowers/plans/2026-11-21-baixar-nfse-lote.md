# Baixar NFS-e em lote — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** App local (Streamlit) que baixa em lote, via API do ADN NFS-e Nacional com o certificado do escritório (procuração), os XML/PDF das notas emitidas (PRESTADOR) e recebidas (TOMADOR) de empresas selecionadas e gera um relatório PDF por empresa/papel/competência.

**Architecture:** Pacote `nfse/` com módulos pequenos: certificado (pfx em memória) → cliente ADN (mTLS, NSU) → cache SQLite (histórico e último NSU por empresa) → parser XML → exportação para pastas + relatório ReportLab. `nfse/lote.py` orquestra várias empresas isolando erros; `app.py` é só a tela.

**Tech Stack:** Python 3.12, streamlit, requests, requests-pkcs12, cryptography, reportlab, pytest, pypdf (só testes).

**Spec:** `docs/superpowers/specs/2026-11-21-baixar-nfse-lote-design.md`

## Global Constraints

- Somente GET na API. Nada de emissão/cancelamento.
- URL distribuição: `https://adn.nfse.gov.br/contribuintes/DFe/{NSU}?cnpjConsulta={CNPJ}&lote=true`. Resposta: `StatusProcessamento`, `LoteDFe[]` (`NSU`, `ChaveAcesso`, `TipoDocumento`, `ArquivoXml` = base64+gzip), `Erros`, `Alertas`.
- Senha e .pfx nunca gravados em disco (nem config, nem temp persistente). Passados em memória (`requests_pkcs12`).
- Namespace XML: `http://www.sped.fazenda.gov.br/nfse`.
- Pastas: `<base>\<CNPJ> - <RAZÃO SOCIAL>\<AAAA-MM>\{PRESTADOR|TOMADOR}\{PDF|XML}\<nNFSe>_<chave>.{pdf|xml}` e `RELATORIO {PRESTADOR|TOMADOR} <AAAA-MM>.pdf` dentro da pasta do papel.
- Competência = `infDPS/dCompet`. Totais do relatório só de notas "Regular".
- Situações: `Regular`, `Cancelada`, `Substituída`.
- Dados de runtime em `dados\` (cache.sqlite, config.json) — fora do git, junto com `.env` e saídas.
- Textos da tela e do relatório em português.
- Antes de escrever `app.py`, carregar o skill `developing-with-streamlit`.
- Não commitar XMLs reais de clientes; fixtures de teste são sintéticas.

## Review Focus

1. Empresa sem procuração / rejeitada pela API → registrada como erro no resumo, demais empresas seguem (teste em Task 7).
2. Senha errada ou arquivo que não é .pfx → mensagem clara, lote não começa (teste em Task 2).
3. Nota com tomador CPF ou sem tomador (caso 1419 do modelo) → relatório mostra CPF formatado ou "-" sem quebrar (testes em Tasks 4 e 6).
4. DANFSe falha em uma nota → XML dessa nota é salvo, falha listada, demais seguem (teste em Task 6).
5. Execução interrompida no meio do histórico → próximo uso retoma do último NSU gravado, sem duplicar (teste em Task 5).

---

### Task 1: Base do projeto + validação do DANFSe (gate)

**Files:**
- Create: `.gitignore`, `requirements.txt`, `nfse/__init__.py`, `tests/__init__.py`, `scripts/validar_danfse.py`

- [x] **Step 1:** `git init`; `.gitignore` com `.env`, `dados/`, `saida/`, `__pycache__/`, `*.pfx`, `*.p12`, `.pytest_cache/`.
- [x] **Step 2:** `requirements.txt`: `streamlit`, `requests`, `requests-pkcs12`, `cryptography`, `reportlab`, `pytest`, `pypdf`. Rodar `pip install -r requirements.txt`. Expected: instala sem erro.
- [x] **Step 3:** `scripts/validar_danfse.py`: lê pfx (caminho via argumento) e senha da variável `senha` do `.env`; consulta `DFe/0` do CNPJ `11223344000186`; pega a 1ª `ChaveAcesso` e faz `GET https://adn.nfse.gov.br/danfse/{chave}` com o mesmo certificado; imprime status, content-type e se o corpo começa com `%PDF`. Não salva nada.
- [x] **Step 4:** Rodar. Expected: `200 application/pdf %PDF=True`. **Se falhar, PARAR e reportar ao usuário** (a spec exige decisão dele). Registrar URL e status confirmados no topo de `nfse/adn.py` (Task 3).
- [x] **Step 5:** Commit `chore: estrutura inicial e validação do DANFSe`.

### Task 2: Certificado em memória

**Files:** Create `nfse/certificado.py`; Test `tests/test_certificado.py`

**Interfaces — Produces:**
- `@dataclass(frozen=True) Certificado: pfx: bytes; senha: str; titular: str; validade: datetime`
- `carregar_certificado(pfx: bytes, senha: str) -> Certificado` — levanta `CertificadoInvalido(Exception)` com mensagem `"Senha incorreta ou arquivo não é um certificado .pfx válido."`
- `dias_para_vencer(cert: Certificado, hoje: datetime) -> int`

- [x] **Step 1: Testes** (gerar pfx autoassinado no próprio teste com `cryptography`, CN `"EMPRESA TESTE:12345678000199"`, validade de 20 dias):
  - `test_carrega_pfx_valido`: `titular == "EMPRESA TESTE:12345678000199"`.
  - `test_senha_errada_levanta`: `pytest.raises(CertificadoInvalido)`.
  - `test_bytes_invalidos_levanta`: `carregar_certificado(b"lixo", "x")` levanta `CertificadoInvalido`.
  - `test_dias_para_vencer`: retorna 20 (±1).
- [x] **Step 2:** `pytest tests/test_certificado.py -v` → FAIL (import).
- [x] **Step 3:** Implementar com `pkcs12.load_key_and_certificates` (suprimir o `UserWarning` de BER via `warnings.catch_warnings`); qualquer exceção → `CertificadoInvalido`.
- [x] **Step 4:** Rodar → PASS.
- [x] **Step 5:** Commit `feat: carregamento do certificado em memória`.

### Task 3: Cliente ADN

**Files:** Create `nfse/adn.py`; Test `tests/test_adn.py`

**Interfaces:**
- Consumes: `Certificado` (Task 2).
- Produces:
  - `@dataclass DocDFe: nsu: int; chave: str; tipo: str; xml: bytes` (`tipo` = `TipoDocumento` cru, ex. `"NFSE"`, `"EVENTO"`)
  - `@dataclass Lote: status: str; docs: list[DocDFe]; erros: list[str]`
  - `class ErroAdn(Exception)`
  - `class AdnClient(cert: Certificado, base: str = "https://adn.nfse.gov.br", pausa: float = 0.5, tentativas: int = 4, sessao: requests.Session | None = None)`
    - `baixar_lote(cnpj: str, ult_nsu: int) -> Lote`
    - `baixar_danfse(chave: str) -> bytes`

- [x] **Step 1: Testes** (sessão falsa injetada via `sessao`, sem rede; montar `ArquivoXml` com `base64(gzip(b"<x/>"))`):
  - `test_lote_decodifica_xml`: resposta 200 `DOCUMENTOS_LOCALIZADOS` com 2 docs → `len(docs)==2`, `docs[0].xml == b"<x/>"`, `docs[0].nsu==1`; URL chamada contém `/contribuintes/DFe/0`, `cnpjConsulta=11223344000186`, `lote=true`.
  - `test_nenhum_documento_retorna_lote_vazio`: status 200 ou 400 com `StatusProcessamento="NENHUM_DOCUMENTO_LOCALIZADO"` → `docs == []`, sem exceção.
  - `test_rejeicao_levanta_erro_com_mensagem`: 400 `REJEICAO` com `Erros=[{"Codigo":"E1","Descricao":"Sem procuração"}]` → `ErroAdn` cuja mensagem contém `"Sem procuração"`.
  - `test_429_tenta_de_novo`: 429, 429, 200 → sucesso após 3 chamadas (`pausa=0`).
  - `test_5xx_esgota_tentativas`: sempre 503 → `ErroAdn`.
  - `test_danfse_retorna_pdf`: 200 com corpo `%PDF-1.4...` → bytes; corpo não-PDF → `ErroAdn`.
- [x] **Step 2:** Rodar → FAIL.
- [x] **Step 3:** Implementar. Sessão padrão = `requests.Session()` com `requests_pkcs12.Pkcs12Adapter(pkcs12_data=cert.pfx, pkcs12_password=cert.senha)` montado em `https://`. Espera exponencial (`pausa * 2**i`) em 429/5xx/timeout; `pausa` entre chamadas bem-sucedidas. URL do DANFSe = a confirmada na Task 1.
- [x] **Step 4:** Rodar → PASS.
- [x] **Step 5:** Commit `feat: cliente da API ADN`.

### Task 4: Parser de NFS-e e eventos

**Files:** Create `nfse/parser.py`, `tests/fixtures/nfse_prestador.xml`, `tests/fixtures/nfse_tomador_cpf.xml`, `tests/fixtures/nfse_sem_tomador.xml`, `tests/fixtures/evento_cancelamento.xml`, `tests/fixtures/nfse_substituta.xml`; Test `tests/test_parser.py`

**Interfaces — Produces:**
- `@dataclass Nota` com: `chave: str, nNFSe: str, dCompet: date, dhEmi: datetime, emit_doc: str, emit_nome: str, toma_doc: str | None, toma_nome: str | None, xLocIncid, cTribNac, cNBS: str | None, tpRetISSQN: int | None, pAliqAplic, vISSQN, vPis, vCofins, vIBSUF, vIBSMun, vCBS, vIBSSN, vCBSSN, vRetCP, vRetIRRF, vRetCSLL, vDescIncond, vDescCond, vDR, vServ, vLiq, vTotalRet: Decimal | None, CST: str | None, tpRetPisCofins: str | None, chave_substituida: str | None`
- `parse_nfse(xml: bytes, chave: str) -> Nota`
- `@dataclass Evento: chave: str; tipo: str` (`"cancelamento"` | `"substituicao"` | `"outro"`)
- `parse_evento(xml: bytes) -> Evento`

Regras de extração (por nome local, ignorando namespace):
- Dentro de `infNFSe`: `nNFSe`, `xLocIncid`, `emit/(CNPJ|CPF)`, `emit/xNome`, `valores/vISSQN`, `valores/pAliqAplic`, `valores/vTotalRet`, `valores/vLiq`.
- Dentro de `infDPS`: `dhEmi`, `dCompet`, `toma/(CNPJ|CPF|NIF)`, `toma/xNome`, `serv/cServ/cTribNac`, `serv/cServ/cNBS`, `valores/vServPrest/vServ`, `trib/tribMun/tpRetISSQN`, `tribFed/piscofins/{CST,vPis,vCofins,tpRetPisCofins}`, `tribFed/{vRetCP,vRetIRRF,vRetCSLL}`, `vDescCondIncond/{vDescIncond,vDescCond}`, `vDedRed/vDR`, `subst/chSubstda` → `chave_substituida`.
- IBS/CBS: primeiro descendente de `infNFSe` com nome local `vIBSUF`, `vIBSMun`, `vCBS`, `vIBSSN`, `vCBSSN` (layout da reforma varia; busca por nome é deliberada).
- Evento: chave = primeiro `chNFSe` do XML; `tipo="cancelamento"` se existir elemento `e101101`; `"substituicao"` se existir `e105102`; senão `"outro"`.
- Campo ausente → `None`.

- [x] **Step 1: Fixtures sintéticas** com os valores da linha 1408 do modelo para `nfse_prestador.xml`: emit CNPJ `11222333000181`, toma CNPJ `77889900000166` xNome `PROGRAMA DE SAÚDE`, dCompet `2026-10-06`, xLocIncid `Maceió`, cTribNac `040801`, cNBS `123019900`, tpRetISSQN `1`, pAliqAplic `3.00`, vISSQN `133.06`, CST `01`, tpRetPisCofins `3`, vIBSUF `1.72`, vCBS `15.49`, vRetCP `221.76`, vRetIRRF `53.22`, vRetCSLL `206.24`, vServ `4435.20`, vLiq `3953.98`. `nfse_tomador_cpf.xml`: toma CPF `52998224725`. `nfse_sem_tomador.xml`: sem `toma`. `nfse_substituta.xml`: com `subst/chSubstda` = `"CHAVEANTIGA"`. `evento_cancelamento.xml`: `chNFSe` = `"CHAVE1"` e elemento `e101101`.
- [x] **Step 2: Testes:**
  - `test_parse_prestador_valores`: `nNFSe`, `dCompet == date(2026,10,6)`, `vServ == Decimal("4435.20")`, `vRetIRRF == Decimal("53.22")`, `vIBSUF == Decimal("1.72")`, `tpRetISSQN == 1`, `toma_doc == "77889900000166"`.
  - `test_parse_tomador_cpf`: `toma_doc == "52998224725"`.
  - `test_parse_sem_tomador`: `toma_doc is None and toma_nome is None`.
  - `test_parse_substituta`: `chave_substituida == "CHAVEANTIGA"`.
  - `test_parse_evento_cancelamento`: `Evento("CHAVE1","cancelamento")`.
- [x] **Step 3:** Rodar → FAIL. **Step 4:** Implementar com `xml.etree.ElementTree`. **Step 5:** Rodar → PASS.
- [x] **Step 6:** Commit `feat: parser de NFS-e e eventos`.

### Task 5: Cache e sincronização por NSU

**Files:** Create `nfse/cache.py`, `nfse/sincronizar.py`; Test `tests/test_sincronizar.py`

**Interfaces:**
- Consumes: `AdnClient.baixar_lote`, `DocDFe`, `Lote` (Task 3); `parse_nfse` (Task 4).
- Produces:
  - `class Cache(caminho: Path)` (SQLite; tabelas `empresas(cnpj PK, razao, ult_nsu)`, `docs(chave+tipo+nsu PK, cnpj, nsu, tipo, xml BLOB)`)
    - `listar_empresas() -> list[tuple[str, str | None]]`, `adicionar_empresa(cnpj: str)`, `remover_empresa(cnpj: str)`
    - `ult_nsu(cnpj) -> int`, `definir_razao(cnpj, razao)`, `razao(cnpj) -> str | None`
    - `salvar_lote(cnpj: str, docs: list[DocDFe], novo_ult_nsu: int)` — docs e NSU na **mesma transação**
    - `docs(cnpj: str, tipo: str) -> list[DocDFe]`
  - `sincronizar(client, cache: Cache, cnpj: str, progresso: Callable[[int], None] = lambda n: None) -> int` (nº de docs novos)

- [x] **Step 1: Testes** (client falso que devolve lotes por NSU; cache em `tmp_path`):
  - `test_sincroniza_ate_esgotar`: lotes de 50, 50, 3 e depois vazio → retorna 103, `ult_nsu == 103`.
  - `test_retoma_do_ultimo_nsu`: client falha (`ErroAdn`) no 2º lote → exceção propaga, `ult_nsu == 50`; nova chamada pede a partir de 50 e termina sem duplicar (`len(docs) == 103`).
  - `test_razao_social_preenchida`: após sincronizar com uma NFS-e em que a empresa é emitente, `razao(cnpj) == emit_nome`; se só tomadora, usa `toma_nome`.
  - `test_cnpj_normalizado`: `adicionar_empresa("11.223.344/0001-86")` guarda `"11223344000186"`; CNPJ com dígito verificador errado levanta `ValueError("CNPJ inválido")`.
- [x] **Step 2:** Rodar → FAIL. **Step 3:** Implementar; loop termina quando o lote vem vazio ou com menos de 50 docs. **Step 4:** Rodar → PASS.
- [x] **Step 5:** Commit `feat: cache SQLite e sincronização por NSU`.

### Task 6: Seleção da competência, exportação e relatório

**Files:** Create `nfse/exportar.py`, `nfse/relatorio.py`; Test `tests/test_exportar.py`, `tests/test_relatorio.py`

**Interfaces:**
- Consumes: `Cache.docs`, `Cache.razao` (Task 5); `parse_nfse`, `parse_evento`, `Nota` (Task 4); `AdnClient.baixar_danfse` (Task 3).
- Produces:
  - `@dataclass NotaSit: nota: Nota; situacao: str`
  - `notas_do_periodo(cache, cnpj: str, meses: list[str]) -> dict[str, dict[str, list[NotaSit]]]` — `{"2026-10": {"PRESTADOR": [...], "TOMADOR": [...]}}`, ordenado por `nNFSe` numérico. Papel: `emit_doc == cnpj` → PRESTADOR; `toma_doc == cnpj` → TOMADOR; senão ignora. Situação: evento cancelamento → `Cancelada`; evento substituição ou chave presente em `chave_substituida` de outra nota → `Substituída`; senão `Regular`.
  - `resumo(notas: list[NotaSit]) -> dict` com chaves: `regular, cancelada, substituida, total, vServ, vDescIncond, vDescCond, vDR, vTotalRet, vLiq, vISSQN_retido, vRetCP, vRetIRRF, vRetCSLL, total_retencoes, vISSQN, vPis, vCofins, total_impostos, vIBSUF, vIBSMun, vCBS, vIBSSN, vCBSSN, total_ibscbs` (Decimal; valores só de Regular; `vISSQN_retido` = soma de `vISSQN` com `tpRetISSQN in (2,3)`; `total_retencoes = vISSQN_retido + vRetCP + vRetIRRF + vRetCSLL`).
  - `gerar_relatorio(destino: Path, razao: str, cnpj: str, papel: str, competencia: str, notas: list[NotaSit], gerado_em: datetime) -> None`
  - `exportar(cache, client, cnpj: str, meses: list[str], base: Path, xml: bool, pdf: bool, papeis: set[str]) -> dict` → `{"PRESTADOR": n, "TOMADOR": n, "falhas_pdf": [chave, ...]}`

Layout do relatório = modelo do usuário (A4 paisagem): cabeçalho `"<RAZÃO> — <CNPJ formatado>"`, `"Período: MM/AAAA a MM/AAAA (por data de competência) · Situação: Todas"`, título `"NFS-e EMITIDAS"` (PRESTADOR) / `"NFS-e RECEBIDAS"` (TOMADOR, coluna `PRESTADOR` no lugar de `TOMADOR`, mostrando `emit_*`). Colunas e sub-rótulos exatamente como na spec. Valores `1.570,20`; ausente/zero → `-`; `tpRetISSQN` 1 → `Não retido`, 2/3 → `Retido` (vermelho); retenções em vermelho; Cancelada/Substituída riscadas com o rótulo em vermelho; linha `"Total (só Regular)"` com vServ e vLiq; última página `"RESUMO — NFS-e EMITIDAS|RECEBIDAS"` com os 5 blocos; rodapé `"Gerado em dd/mm/aaaa às HH:MM"` e `"Página X de Y"`. CPF/CNPJ com máscara; tomador ausente → `-`.

- [x] **Step 1: Testes de `notas_do_periodo` e `resumo`** (cache populado com fixtures da Task 4 + variações de dCompet/chave):
  - `test_separa_papeis_e_mes`: nota de setembro não aparece em `"2026-10"`; prestador e tomador nas listas certas.
  - `test_situacoes`: cancelada via evento → `Cancelada`; nota cuja chave aparece em `chave_substituida` → `Substituída`.
  - `test_resumo_so_regular`: duas regulares (linha 1408 e uma com `tpRetISSQN=2`, `vISSQN=1570.20`) + uma cancelada de `vServ=450` → `vServ` = soma só das regulares, `vISSQN_retido == Decimal("1570.20")`, `cancelada == 1`, `total == 3`.
- [x] **Step 2: Testes do relatório** (`pypdf` extrai texto):
  - `test_relatorio_contem_linha_e_totais`: texto contém `"NFS-e EMITIDAS"`, `"4.435,20"`, `"3.953,98"`, `"Total (só Regular)"`, `"RESUMO — NFS-e EMITIDAS"`, `"Página 1 de"`.
  - `test_relatorio_tomador_sem_tomador`: papel TOMADOR → contém `"NFS-e RECEBIDAS"`; nota sem tomador não quebra.
  - `test_relatorio_vazio`: lista vazia gera PDF com `"Total"` igual a `0` no resumo (`"0,00"`).
- [x] **Step 3: Testes de `exportar`** (client falso, `tmp_path`):
  - `test_estrutura_de_pastas`: cria `<base>/11222333000181 - EMPRESA X/2026-10/PRESTADOR/XML/<nNFSe>_<chave>.xml`, `.../PDF/...pdf` e `RELATORIO PRESTADOR 2026-10.pdf`.
  - `test_razao_com_caracteres_invalidos`: razão `"A/B: C*"` vira nome de pasta sem `\/:*?"<>|`.
  - `test_falha_danfse_nao_para`: `baixar_danfse` levanta `ErroAdn` para uma chave → XML dela existe, PDF não, chave em `falhas_pdf`, demais PDFs gerados.
  - `test_reexecucao_sobrescreve`: rodar 2x → mesma quantidade de arquivos.
  - `test_somente_xml`: `pdf=False` → pasta PDF não criada; relatório gerado mesmo assim.
  - `test_pdf_existente_nao_rebaixa`: PDF já existente no destino → `baixar_danfse` não é chamado para essa chave (é assim que "PDFs pendentes" são retentados).
- [x] **Step 4:** Rodar → FAIL. **Step 5:** Implementar (ReportLab `platypus.Table`). **Step 6:** Rodar → PASS.
- [x] **Step 7:** Gerar um relatório com as fixtures em `saida/` e comparar visualmente com o modelo do usuário (abrir o PDF); ajustar até bater.
- [x] **Step 8:** Commit `feat: exportação por competência e relatório PDF`.

### Task 7: Lote de várias empresas

**Files:** Create `nfse/lote.py`; Test `tests/test_lote.py`

**Interfaces:**
- Consumes: `sincronizar` (Task 5), `exportar` (Task 6).
- Produces:
  - `@dataclass ResultadoEmpresa: cnpj: str; razao: str | None; prestador: int; tomador: int; falhas_pdf: list[str]; erro: str | None`
  - `executar_lote(client, cache, cnpjs: list[str], meses: list[str], base: Path, xml: bool, pdf: bool, papeis: set[str], progresso: Callable[[str, str], None]) -> list[ResultadoEmpresa]` (`progresso(cnpj, mensagem)`)

- [x] **Step 1: Testes:**
  - `test_erro_em_uma_empresa_nao_para_lote`: 3 empresas, a 2ª com `ErroAdn("Sem procuração")` → 3 resultados; 2ª com `erro` contendo `"Sem procuração"`; 1ª e 3ª com contagens.
  - `test_empresa_sem_documentos_nao_e_erro`: lote vazio → `erro is None`, contagens 0, relatórios gerados.
- [x] **Step 2:** Rodar → FAIL. **Step 3:** Implementar. **Step 4:** Rodar → PASS.
- [x] **Step 5:** Commit `feat: execução em lote isolando erros`.

### Task 8: Tela Streamlit

**Files:** Create `app.py`, `nfse/config.py`, `iniciar.bat`

**Interfaces:**
- Consumes: `carregar_certificado`, `dias_para_vencer` (Task 2); `AdnClient` (Task 3); `Cache` (Task 5); `executar_lote` (Task 7).
- Produces: `nfse/config.py`: `ler_config() -> dict`, `salvar_config(d: dict)` em `dados/config.json` (só `pasta_base`; nunca senha/pfx).

- [x] **Step 1:** Carregar skill `developing-with-streamlit`.
- [x] **Step 2:** Implementar `app.py`, nesta ordem na tela:
  1. Cadastro: campo CNPJ + "Adicionar"; lista de empresas (CNPJ – razão ou "(razão após 1º download)") com checkbox, "Marcar todas", remover.
  2. Certificado: `st.file_uploader` (.pfx/.p12) + `st.text_input(type="password")`. Ao carregar, mostrar titular e validade; aviso se `dias_para_vencer < 30`; erro `CertificadoInvalido` exibido e botão desabilitado.
  3. Competência: mês inicial/final (padrão = mês anterior a hoje).
  4. Papéis: Prestador, Tomador. Formatos: XML, PDF.
  5. Pasta base (texto, lembrada via config).
  6. Botão "Baixar" → `st.status`/barra de progresso alimentada por `progresso`; ao final, tabela de `ResultadoEmpresa` (empresa, prestador, tomador, PDFs com falha, erro) e aviso na 1ª execução: "Primeira vez de uma empresa baixa todo o histórico; pode demorar."
  7. Se houver PDFs com falha, botão "Baixar PDFs pendentes": chama `executar_lote` para as empresas com falha, mesmo período, `xml=False, pdf=True` (o DANFSe oficial costuma ficar fora do ar — 503).
  - Certificado e senha só em `st.session_state`/variáveis locais.
- [x] **Step 3:** `iniciar.bat`: `cd /d %~dp0 && python -m streamlit run app.py`.
- [x] **Step 4: Verificação real:** usar o app com o pfx do escritório e o CNPJ `11223344000186`, competência `2026-10`, ambos papéis e formatos. Expected: pastas criadas conforme a spec, relatórios abrem, resumo sem erro. Mostrar contagens ao usuário.
- [x] **Step 5:** Rodar `pytest -q` → tudo PASS.
- [x] **Step 6:** Commit `feat: tela Streamlit`.
- [x] **Step 7:** Avisar o usuário que o `.env` com a senha pode ser apagado.
