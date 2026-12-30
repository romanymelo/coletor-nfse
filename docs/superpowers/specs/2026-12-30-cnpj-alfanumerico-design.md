# CNPJ alfanumérico — Design

Data: 2026-12-30

## Base legal e vigência

- Instrução Normativa RFB nº 2.229/2024: o CNPJ passa a ter letras e números. Vale para os CNPJs **inscritos a partir de julho de 2026**; os CNPJs numéricos já existentes não mudam.
- A conferir na legislação vigente antes de cada release (a regra pode ser atualizada por novo ato da RFB).

## Regra do documento

- 14 posições: 12 alfanuméricas (raiz de 8 + ordem de 4; letras A–Z maiúsculas e dígitos) e 2 dígitos verificadores, sempre numéricos.
- Máscara: `AA.AAA.AAA/AAAA-DD` (ex.: `12.ABC.345/01DE-35`).
- Dígitos verificadores: módulo 11, como antes, mas cada caractere vale `código ASCII - 48` (0–9 valem 0–9; A=17, B=18, … Z=42). Pesos de 2 a 9, da direita para a esquerda, reiniciando em 2. Resto 0 ou 1 resulta em DV 0; senão, DV = 11 − resto. Para CNPJs só numéricos o resultado é idêntico ao cálculo anterior.
- Caso conferido: `12ABC34501DE35` é válido (exemplo oficial da RFB); `12ABC34501DE34` é inválido.

## Comportamento no app

- Ao adicionar CNPJs, aceitar letras (qualquer caixa, normalizada para maiúsculas), ignorando pontuação.
- Validar o dígito verificador pela regra acima; CNPJ de 14 dígitos numéricos continua validando como antes.
- Exibir com a máscara acima, na lista de empresas, no resultado, nos relatórios e no DANFSe.
- CPF e demais documentos: sem mudança.

## Fora do escopo

- Chave de acesso da NFS-e (não é tratada por este app como CNPJ).
- Máscara de campos que não sejam CNPJ.
