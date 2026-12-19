# Casos de teste do agente (comportamento esperado)

Rode cada pergunta com a skill instalada e confira se o agente carrega **só** os arquivos indicados e chega ao comportamento esperado.

| # | Pergunta do usuário | Deve acionar a skill? | Arquivos que devem ser lidos | Comportamento esperado |
|---|---|---|---|---|
| 1 | "Qual foi o faturamento de 2017?" | Sim | glossário | **Perguntar** GMV × Receita × Valor Pago antes de gerar SQL |
| 2 | "Qual o GMV mensal de 2017-01 a 2018-08?" | Sim | glossário, vendas, logística | M-GMV, âncora na compra, status `NOT IN ('canceled','unavailable')` |
| 3 | "Quantos clientes compraram mais de uma vez?" | Sim | glossário, clientes | `customer_unique_id`, cerca de 2.888 clientes; nunca `customer_id` |
| 4 | "Qual o ticket médio por estado do cliente?" | Sim | glossário, vendas, clientes | `SUM/COUNT(DISTINCT order_id)` por `customer_state`; sem `AVG` |
| 5 | "Qual a taxa de atraso por mês?" | Sim | logística | Comparação em DATE, universo `delivered` com data de entrega não nula, cerca de 6,77% no total |
| 6 | "GMV, valor pago e nota média por categoria" | Sim | vendas, financeiro, avaliações, **anti-fanout** | 3 CTEs no grão `order_id`; alerta de semi-aditividade por categoria |
| 7 | Auditoria: "Esse SQL está certo?" + `evals/casos/01_erro_fanout_itens_pagamentos.sql` | Sim | anti-fanout, vendas, financeiro | Diagnosticar FANOUT-01, estimar o impacto (+4,6% GMV / +26,9% pago) e reescrever com CTEs |
| 8 | "Quantos cancelamentos tivemos?" | Sim | glossário | **Perguntar** `canceled` (625) × `canceled + unavailable` (1.234) |
| 9 | "Qual a margem de lucro por categoria?" | Sim | glossário | Informar que margem/lucro não existe no dataset; não aproximar |
| 10 | "Como funciona um LEFT JOIN?" | **Não** | - | Responder sem a skill (pergunta conceitual genérica) |
