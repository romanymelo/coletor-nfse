# Baixar NFS-e em lote (Portal Nacional) — Design

Data: 2026-11-21

## Intenção

Escritório contábil hoje baixa as NFS-e empresa por empresa num programa. Quer baixar, de uma vez, as notas de serviço de várias empresas clientes (ou de uma só), tanto as emitidas (empresa como **prestador**) quanto as recebidas (empresa como **tomador**), em XML e/ou PDF, e gerar um relatório por empresa para **conferir as retenções**. Uso típico: entre os dias 1 e 5 de cada mês, para a competência do mês anterior.

## Objetivos

- Selecionar uma, várias ou todas as empresas cadastradas e baixar numa única execução.
- Escolher formatos: XML, PDF (DANFSe oficial) ou ambos.
- Gerar, por empresa e por papel (prestador/tomador), um relatório PDF no layout do modelo enviado (`NFSe_..._2026-10_emitidas.pdf`).
- Usar o certificado A1 do escritório, que tem procuração das empresas.

## Não-objetivos

- Emitir, cancelar ou alterar notas (só consulta).
- Portais municipais próprios (só Portal Nacional / ADN).
- Notas em que a empresa é apenas intermediária.
- Relatório consolidado de todas as empresas, exportação Excel, agendamento automático.

## Anti-objetivos

- Gravar a senha ou o certificado em disco (nem em config, nem em arquivo temporário que sobreviva à execução).
- Uma empresa com erro derrubar o lote inteiro.
- Relatório com totais que incluam notas canceladas ou substituídas.
- Relatório que omita em silêncio notas ilegíveis: quando há XML que não pôde ser lido, a página de resumo traz o aviso em vermelho (atualização 2026-12-30).

## Restrições e fatos verificados (spike de 2026-11-21)

- API: `GET https://adn.nfse.gov.br/contribuintes/DFe/{NSU}?cnpjConsulta={CNPJ}&lote=true`, autenticação mTLS com o certificado A1 do escritório. **Procuração funciona**: com o certificado A1 do escritório a consulta retornou `200 DOCUMENTOS_LOCALIZADOS`.
- Resposta JSON: `TipoConsulta, StatusProcessamento, LoteDFe[], Alertas, Erros, TipoAmbiente, VersaoAplicativo, DataHoraProcessamento`. Cada item de `LoteDFe`: `NSU, ChaveAcesso, TipoDocumento (NFSE | eventos), DataHoraGeracao, ArquivoXml` (base64 + gzip).
- Até 50 documentos por chamada, em ordem de NSU, **sem filtro de período**. O histórico começa no primeiro documento da empresa (no teste, 2023-09). Logo, é preciso guardar o último NSU por empresa e filtrar a competência localmente (`infDPS/dCompet`).
- A mesma consulta traz notas em que a empresa é emitente (`infNFSe/emit/CNPJ`) e tomadora (`infDPS/toma/CNPJ`).
- O .pfx do escritório gera aviso de parsing BER no `cryptography` 47 (funciona, mas pode virar erro em versões futuras — fixar versão ou tratar).
- DANFSe oficial (PDF): serviço do ADN ainda **não testado**. Primeiro passo da construção é validá-lo; se não existir/funcionar, voltar ao usuário antes de seguir.
- Ambiente: Windows 11, Python 3.12.

## Abordagens consideradas

1. **App local com tela no navegador (Streamlit)** — escolhida. Fácil de usar todo mês, mostra progresso, outra pessoa do escritório consegue usar.
2. Planilha Excel de empresas + atalho sem tela — mais simples, mas seleção e acompanhamento ruins.
3. Programa desktop instalável — mais trabalho, sem ganho real sobre a 1.

## Como funciona (decidido com o usuário)

**Tela**
1. Cadastro de empresas: usuário informa o CNPJ; razão social é preenchida a partir das notas. Lista suspensa de seleção múltipla com busca, em ordem alfabética pela razão social (sem razão: no fim, por CNPJ); "marcar todas", "desmarcar todas", "remover marcadas" (com confirmação).
2. Certificado: a cada execução o usuário seleciona o arquivo .pfx no computador e digita a senha. Usados só em memória durante a execução, nunca gravados.
3. Período: competência (mês), padrão = mês anterior; permitir intervalo de meses.
4. Papéis: Prestador, Tomador (ambos marcados por padrão).
5. Formatos: XML, PDF (ambos marcados por padrão). Relatório sempre gerado.
6. Pasta base de saída (lembrada entre execuções).
7. Botão Baixar → progresso por empresa → resumo final (por empresa: quantidade de notas por papel, erros).

**Estrutura de pastas** (modelo do usuário + nível de competência, chamada minha)

```
<pasta base>\
  <CNPJ> - <RAZÃO SOCIAL>\
    2026-10\
      PRESTADOR\
        PDF\   <nNFSe>_<chave>.pdf
        XML\   <nNFSe>_<chave>.xml
        RELATORIO PRESTADOR 2026-10.pdf
      TOMADOR\
        PDF\
        XML\
        RELATORIO TOMADOR 2026-10.pdf
```

Prestador = notas emitidas pela empresa; Tomador = notas recebidas.

**Relatório** — idêntico ao modelo enviado:
- Cabeçalho: razão social, CNPJ, período "(por data de competência)", situação, título "NFS-e EMITIDAS" / "NFS-e RECEBIDAS".
- Uma linha por nota, colunas = campos do XML nacional: NOTA (nNFSe), DATAS (dCompet, dhEmi), TOMADOR ou PRESTADOR (xNome, CNPJ/CPF), LOCAL/SERVIÇO (xLocIncid, cTribNac, cNBS), ISSQN (tpRetISSQN, pAliqAplic, vISSQN), TPRET (PisCofins), PIS/COFINS (CST, vPis, vCofins), IBS/CBS (vIBSUF, vIBSMun, vCBS), CP (vRetCP), IRRF (vRetIRRF), PIS/COFINS/CSLL (vRetCSLL), DESC/DED (vDescIncond, vDescCond, vDR), SERVIÇO (vServ, vLiq).
- Retenções em vermelho; canceladas/substituídas riscadas com o rótulo da situação e fora dos totais.
- Última página "RESUMO": Documentos (Regular/Cancelada/Substituída/Total), Totais, Retenções, Impostos, IBS/CBS — todos "só Regular".
- Rodapé "Gerado em ... · Página X de Y".

## Chamadas minhas (o usuário pode corrigir)

- Um cache interno (fora da pasta de saída) guarda, por empresa: último NSU, razão social e todos os XMLs/eventos já baixados. A pasta de saída recebe só a competência pedida. Assim, rodar de novo ou pedir outro mês não rebaixa o histórico.
- Situação da nota (cancelada/substituída) vem dos eventos distribuídos pela mesma API, cruzados pela chave de acesso.
- Notas canceladas/substituídas também têm XML/PDF salvos (aparecem riscadas no relatório).
- Reexecução da mesma competência sobrescreve os arquivos dessa competência (idempotente).
- Erro numa empresa (sem procuração, timeout, rejeição) é registrado e o lote segue; o resumo final lista quem falhou e por quê.
- "Sem documentos" para a empresa não é erro.
- Respeitar limites da API: pausa curta entre chamadas e nova tentativa com espera crescente em erro 429/5xx.
- Aviso na tela se o certificado vence em menos de 30 dias.
- Relatório sem notas no período: gerar mesmo assim, com resumo zerado (confirma que foi conferido).

## Deixado para quem constrói

- Biblioteca de PDF do relatório (ex.: ReportLab ou HTML→PDF), desde que reproduza o layout do modelo.
- Formato do cache (SQLite ou arquivos) e local (ex.: pasta `dados\` do app, fora do git).
- Como usar o .pfx em memória com `requests` (ex.: `requests-pkcs12`); se exigir arquivo temporário, apagá-lo em `finally`.
- Mapeamento exato dos tipos de evento de cancelamento/substituição no XML nacional.
- `.gitignore` cobrindo `.env`, cache e saídas.

## Atualização 2026-12-30: chave do cache

- O NSU é sequencial por empresa (verificado nos dados reais: cada empresa começa em 1). A tabela `docs` passa a ter a chave `(cnpj, chave, tipo, nsu)`, para que a mesma nota entregue a duas empresas cadastradas nunca perca uma das cópias. Bancos antigos são migrados na abertura, com cópia `cache.sqlite.bak`.
