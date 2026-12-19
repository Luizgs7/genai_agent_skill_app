---
name: perfil-qualidade-dados-skill
description: Faz o perfil técnico e a auditoria de qualidade de tabelas do banco olist.duckdb, sem calcular métricas de negócio. Use quando o usuário pedir contagem de nulos, duplicatas, chaves órfãs, tipos de dados, distribuição de uma coluna (mínimo, máximo, quartis, outliers) ou "verificar a qualidade" de uma tabela.
---

# Perfil e Qualidade de Dados

1. Identifique a(s) tabela(s) e coluna(s) pedidas.
2. Para cada coluna, calcule com DuckDB: `COUNT(*)`, nulos, distintos, mínimo, máximo e, se numérica, quartis (`quantile_cont`).
3. Para chaves, verifique duplicatas (`GROUP BY chave HAVING COUNT(*) > 1`) e órfãos (`LEFT JOIN ... WHERE pai IS NULL`).
4. Entregue uma tabela por coluna com os achados e destaque os problemas encontrados.
