# Ficha do projeto

| Campo | Valor |
|---|---|
| Nome | Coletor NFS-e |
| Endereço publicado | a definir (uso local, `dist\ColetorNFSe.exe`) |
| Hospedagem | nenhuma; roda no computador do usuário |
| Banco de dados | SQLite local (`dados\cache.sqlite`); conta/serviço: não se aplica |
| Repositório GitHub | https://github.com/romanymelo/coletor-nfse (público) |
| Serviços ligados | API ADN / Padrão Nacional da NFS-e (certificado A1 do escritório, só em memória) |
| Observação | Streamlit + pywebview empacotado com PyInstaller. Certificados e dados de clientes nunca vão para o Git. |
