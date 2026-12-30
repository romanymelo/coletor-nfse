# Coletor NFS-e

[![Testes](https://github.com/romanymelo/coletor-nfse/actions/workflows/tests.yml/badge.svg)](https://github.com/romanymelo/coletor-nfse/actions/workflows/tests.yml)

Aplicativo para Windows que baixa, em lote, as NFS-e do **Padrão Nacional (ADN)** de várias empresas de uma vez, tanto as **emitidas** (empresa como prestadora) quanto as **recebidas** (empresa como tomadora), em XML e PDF, e gera por empresa um relatório em PDF para conferir retenções e totais.

Nasceu de uma rotina de escritório contábil: baixar as notas empresa por empresa, uma a uma, em um programa. Aqui o usuário escolhe quantas empresas quiser, o período e os formatos, e o app faz o resto.

> Projeto independente, sem vínculo com a Receita Federal ou com o Portal Nacional da NFS-e. A logo no PDF gerado segue o modelo do DANFSe oficial.

## Capturas de tela

Dados fictícios (empresas, CNPJs e notas sintéticos).

![Tela principal](docs/img/01-tela-principal.png)

![Lista suspensa de empresas, com busca](docs/img/02-lista-suspensa.png)

![DANFSe gerado pelo app a partir do XML](docs/img/03-danfse-gerado.png)

## O que faz

- Cadastro de empresas por CNPJ (cole vários, um por linha), com validação do dígito verificador, inclusive o **CNPJ alfanumérico** (IN RFB 2.229/2024).
- Seleção das empresas numa lista suspensa com busca, em ordem alfabética pela razão social.
- Escolha do período por calendário de meses (de um mês a vários).
- Baixa as notas via API do ADN (autenticação mTLS com certificado A1) e guarda o último NSU por empresa, então a segunda execução só busca o que é novo.
- Baixa o DANFSe oficial em PDF; quando o serviço do governo está fora do ar, gera um DANFSe equivalente no layout do Portal Nacional a partir do XML (marcado como não oficial).
- Gera o relatório mensal por empresa e papel (prestador/tomador), sem contar notas canceladas ou substituídas; se alguma nota não puder ser lida, o relatório avisa.
- Uma empresa com erro não derruba o lote; o resultado mostra o que falhou e permite refazer só os PDFs pendentes.

## Contato

Tem dúvida ou quer algo parecido para o seu escritório? O botão "Falar no WhatsApp" no canto da tela abre uma conversa comigo.

## Segurança e LGPD

- O certificado e a senha ficam **só em memória** durante o uso; nunca são gravados em disco.
- Os dados (cache SQLite, XMLs, PDFs) ficam na máquina do usuário, em `dados\` e `saida\`. Nada é enviado a terceiros além das consultas ao ADN.
- O repositório não contém certificados, senhas nem dados de clientes: os testes usam CNPJs e notas sintéticos. `dados\`, `saida\`, `.env`, `*.pfx` e `*.p12` estão no `.gitignore`.

## Tecnologias

Python 3.12, Streamlit (interface), pywebview (janela do `.exe`), requests com mTLS (`requests-pkcs12`), cryptography, ReportLab (PDFs), SQLite, pytest, PyInstaller e GitHub Actions.

## Usar

- **Executável:** gere com `gerar_exe.bat` e abra `dist\ColetorNFSe.exe` (dados em `dados\` e saída em `saida\`, ao lado do `.exe`). Requer o WebView2 do Windows.
- **Com Python 3.12:** `pip install -r requirements.txt` e depois `iniciar.bat` (ou `python -m streamlit run app.py`).

O PDF do DANFSe usa fontes do Windows (`C:\Windows\Fonts`), então o app é voltado ao Windows.

### Empresas

"Marcar todas" e "Desmarcar todas" agem sobre a lista. "Remover marcadas" apaga do cadastro, com confirmação, as empresas marcadas e o histórico baixado delas; os arquivos já salvos na pasta de saída ficam. Para apagar todas: "Marcar todas" e "Remover marcadas".

### Cache e atualização do banco

O histórico baixado fica em `dados\cache.sqlite`. Quando uma versão nova muda a estrutura do banco, o app migra sozinho na primeira abertura e guarda antes uma cópia em `dados\cache.sqlite.bak`. Para desfazer, feche o app e substitua o `cache.sqlite` pela cópia `.bak`.

## Gerar o .exe

`gerar_exe.bat` (PyInstaller, arquivo único, cerca de 100 MB) gera `dist\ColetorNFSe.exe`. Compila num ambiente virtual `.venv` criado na primeira vez só com o `requirements.txt`, para não embutir pacotes alheios (ex.: PyTorch, que chegou a triplicar o tamanho). Para refazer o ambiente, apague a pasta `.venv`. Para voltar a uma versão anterior, use `git checkout <commit>` e gere de novo.

## Testes

`python -m pytest -q` (de preferência com o `.venv\Scripts\python`). Rodam também no GitHub Actions a cada push e pull request.

## Estrutura

- `app.py`: tela (Streamlit). `launcher.py`: janela do `.exe`.
- `nfse/`: cliente ADN, cache SQLite, parser, exportação, relatório, DANFSe gerado.
- `tests/`: testes automáticos, com notas sintéticas em `tests/fixtures/`.
- `scripts/`: utilitário manual para validar o DANFSe oficial (precisa de certificado; não faz parte do app).
- `docs/superpowers/`: specs de design e plano de implementação.

## Licença

MIT. Veja [LICENSE](LICENSE).
