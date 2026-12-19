---
name: documentacao-schema-skill
description: Documenta a estrutura do banco olist.duckdb: lista tabelas, colunas, tipos e número de linhas, e gera um dicionário de dados em Markdown. Use quando o usuário pedir para listar ou descrever tabelas e colunas, mostrar tipos, ou gerar dicionário de dados ou documentação do schema.
---

# Documentação de Schema

1. Consulte `information_schema.tables` e `information_schema.columns` no DuckDB.
2. Para cada tabela, conte as linhas e liste colunas com tipo.
3. Entregue um dicionário de dados em Markdown: uma seção por tabela, com uma tabela `coluna | tipo | descrição`.
