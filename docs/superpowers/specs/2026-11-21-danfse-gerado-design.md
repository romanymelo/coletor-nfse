# DANFSe gerado a partir do XML (modo híbrido) — Design curto

Data: 2026-11-21

**Por quê:** o serviço oficial de DANFSe do ADN responde 503 de forma persistente; o usuário precisa do PDF das notas mesmo assim.

**Decidido com o usuário:**
- Modo híbrido: tenta o DANFSe oficial; se falhar (ou disjuntor aberto após 3 falhas seguidas), gera o PDF a partir do XML.
- Gerados ficam separados, em `PDF (gerado - não oficial)\<nNFSe>_<chave>.pdf`, ao lado de `PDF\` e `XML\`.
- Quando o oficial é baixado depois ("Baixar PDFs pendentes"), a cópia gerada daquela nota é apagada.

**Abordagens consideradas:** (1) gerar localmente — escolhida no modo híbrido; (2) automatizar o site do Emissor Nacional — frágil, exige login, provavelmente o mesmo backend fora do ar.

**PDF gerado:** faixa em toda página "Gerado a partir do XML — não é o DANFSe oficial do Portal Nacional"; campos do DANFSe: chave de acesso, número, competência, emissão, QR Code `https://www.nfse.gov.br/ConsultaPublica/?tpc=1&chave=<chave>`, prestador, tomador, serviço (cTribNac/xTribNac, local, descrição), ISSQN, tributação federal e retenções, valores (serviço, descontos, deduções, total retido, líquido), informações complementares. ReportLab (já usado), sem dependências novas.

**Tela:** colunas "PDFs oficiais pendentes" (antes "PDFs com falha") e "PDFs gerados (não oficiais)".

**Não-objetivo:** reproduzir pixel a pixel o PDF oficial.

**Chamadas minhas:** a nota continua contando como pendente do oficial mesmo tendo o gerado; se o XML não puder ser lido para gerar, a nota fica só como pendente.
