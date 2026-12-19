# Parecer de Query Analítica

**Modo:** {GERAÇÃO | AUDITORIA}  ·  **Veredito do validador:** {APROVADO | APROVADO COM AVISOS | REPROVADO}

## 1. Pergunta interpretada
- **Pergunta original:** "{texto do usuário}"
- **Interpretação:** {métrica} por {dimensões}, no período {início} a {fim}.
- **Entidade contada:** {pedido | item | cliente real (customer_unique_id) | avaliação}

## 2. Premissas semânticas
| Item | Decisão | Fonte na ontologia |
|---|---|---|
| Métrica canônica | {M-GMV / M-RECEITA / M-PAGO / M-TICKET / M-ATRASO / ...} | {references/arquivo.md} |
| Filtro de status | {ex.: `order_status NOT IN ('canceled','unavailable')`} | {arquivo} |
| Âncora temporal | {ex.: `order_purchase_timestamp`} | ontologia-logistica.md |
| Termos desambiguados | {ex.: "faturamento" → GMV, confirmado pelo usuário} | glossario-desambiguacao.md |

## 3. Diagnóstico (somente modo AUDITORIA)
| # | Problema no SQL original | Regra | Impacto estimado |
|---|---|---|---|
| 1 | {ex.: JOIN cru entre order_items e order_payments} | FANOUT-01 | {ex.: GMV +4,6%} |

## 4. SQL final validado
```sql
-- grão de cada CTE declarado em comentário
{query}
```

## 5. Saída do validador
```text
{colar a saída de: python scripts/validar_sql.py query.sql --executar}
```
Justificativa de cada AVISO mantido: {ou "nenhum aviso"}

## 6. Resultado
{tabela de resultado ou número principal, com unidade (R$, %, pedidos)}

**Checagem de sanidade:** {comparação com o valor de referência da ontologia, ex.: "GMV total R$ 15,7 mi, coerente com a referência"}

## 7. Riscos residuais e limitações
- {ex.: pedidos em trânsito não entram em métricas ancoradas na entrega}
- {ex.: meses 2016-09..2016-12 e 2018-09..10 incompletos}
- {ex.: pedidos multi-categoria contam em mais de uma categoria (semi-aditivo)}
