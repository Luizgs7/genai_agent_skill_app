# Regras Anti-Fan-out: Grafo de Relacionamentos e Armadilhas Estruturais

> **Obrigatório** sempre que a query juntar 2 ou mais tabelas, ou contar/somar algo depois de um JOIN.
> Os IDs de regra (`FANOUT-01`...) são os mesmos que `scripts/validar_sql.py` reporta.

## 1. Grafo de relacionamentos (verificado nos dados)

```text
                    customers
                        │ 1:1  (customer_id; 1 customer_id por pedido)
                        │
 order_reviews ─N:1─── orders ───1:N─ order_payments
   (0..N por pedido)    │              (1..N por pedido)
                        │ 1:N
                        │ (0..N por pedido)
                   order_items ───N:1─── products
```

| De → Para | Chave | Cardinalidade | Direção segura para somar |
|---|---|---|---|
| `orders` → `customers` | `customer_id` | 1:1 | Qualquer |
| `orders` → `order_items` | `order_id` | 1 : 0..N | Somar colunas de `order_items`; **não** somar colunas de `orders` |
| `orders` → `order_payments` | `order_id` | 1 : 0..N (1 pedido sem pagamento) | Somar colunas de `order_payments` |
| `orders` → `order_reviews` | `order_id` | 1 : 0..N (**não é 1:1**) | Agregar reviews por pedido antes |
| `order_items` → `products` | `product_id` | N:1 | Qualquer (enriquecimento) |
| `customers` → pessoa | `customer_unique_id` | N:1 | Nunca contar `customer_id` como pessoa |

**Regra do grão:** um JOIN só preserva a soma de uma métrica se o lado da métrica estiver no lado **N** (ou 1:1). Juntar um lado 1 a um lado N **repete** os valores do lado 1.

## 2. Catálogo de armadilhas

### FANOUT-01: Chasm trap (duas tabelas 1:N sob o mesmo pai) · severidade ERRO
- **Quando:** `order_items`, `order_payments` e/ou `order_reviews` (2 ou mais delas) no **mesmo nível de FROM/JOIN**, ligadas por `order_id`.
- **Efeito:** produto cartesiano por pedido. Um pedido com 3 itens e 2 pagamentos gera 6 linhas, então itens contam 2x e pagamentos 3x.
- **Impacto medido (base inteira):**

| Query ingênua | Correto | Com fan-out | Erro |
|---|---|---|---|
| `SUM(price+freight)` com JOIN `order_payments` | 15.843.553 | 16.566.544 | **+4,6%** |
| `SUM(payment_value)` com JOIN `order_items` | 16.008.872 | 20.308.135 | **+26,9%** |
| `SUM(price+freight)` com JOIN `order_reviews` | 15.843.553 | 15.772.165 | **−0,4%** (perdas e duplicações se compensam, o que deixa o erro invisível) |

- **Correção obrigatória:** pré-agregar **cada** tabela 1:N em sua própria CTE no grão `order_id` e só então juntar as CTEs (1:1 entre si) via `orders`.

### FANOUT-02: Fan-out simples (somar coluna do lado 1 após JOIN com lado N) · severidade ERRO
- **Quando:** somar ou fazer média de uma coluna de `orders` (ou de uma CTE já no grão de pedido) depois de juntar `order_items`/`order_payments`/`order_reviews` crus.
- **Exemplo:** `AVG(DATE_DIFF('day', purchase, delivered))` após `JOIN order_items` pondera o pedido pelo nº de itens.
- **Correção:** agregue o lado N ao grão do lado 1 antes do JOIN, ou calcule a métrica do lado 1 em CTE separada.

### CONTAGEM-01: Contagem de pedidos com linhas multiplicadas · severidade AVISO
- **Quando:** `COUNT(*)` ou `COUNT(order_id)` sem `DISTINCT` em uma query que tem tabela 1:N no FROM.
- **Efeito:** conta itens, pagamentos ou reviews, e não pedidos.
- **Correção:** `COUNT(DISTINCT o.order_id)`. Se a intenção for de fato contar itens, declare isso.

### INNER-01: JOIN interno que filtra silenciosamente · severidade ALERTA DE PARECER
- `JOIN order_reviews` (inner) descarta os 768 pedidos sem avaliação; `JOIN order_items` descarta os 775 pedidos sem item; `JOIN order_payments` descarta 1 pedido.
- Se a métrica é do pedido (contagem, status, atraso), use `LEFT JOIN` ou não junte a tabela.

## 3. Padrão obrigatório: pré-agregação em CTE

```sql
-- Pergunta: GMV, valor pago e nota média por mês de compra
WITH itens AS (            -- grão: 1 linha por order_id
    SELECT order_id,
           SUM(price + freight_value) AS gmv_pedido,
           COUNT(*)                   AS qtd_itens
    FROM order_items
    GROUP BY order_id
),
pagamentos AS (            -- grão: 1 linha por order_id
    SELECT order_id, SUM(payment_value) AS pago_pedido
    FROM order_payments
    GROUP BY order_id
),
avaliacoes AS (            -- grão: 1 linha por order_id
    SELECT order_id, AVG(review_score) AS nota_pedido
    FROM order_reviews
    GROUP BY order_id
)
SELECT DATE_TRUNC('month', o.order_purchase_timestamp) AS mes_compra,
       COUNT(DISTINCT o.order_id)                       AS pedidos,
       SUM(i.gmv_pedido)                                AS gmv,
       SUM(p.pago_pedido)                               AS valor_pago,
       AVG(a.nota_pedido)                               AS nota_media
FROM orders o                                          -- grão final: 1 linha por pedido antes do GROUP BY
JOIN      itens      i ON i.order_id = o.order_id
LEFT JOIN pagamentos p ON p.order_id = o.order_id
LEFT JOIN avaliacoes a ON a.order_id = o.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable')
  AND o.order_approved_at IS NOT NULL                  -- exigido por M-PAGO; declare no parecer
  AND o.order_purchase_timestamp >= '2017-01-01'
  AND o.order_purchase_timestamp <  '2018-09-01'
GROUP BY 1
ORDER BY 1;
```

Por que funciona: depois das CTEs, `orders`, `itens`, `pagamentos` e `avaliacoes` estão **todas no grão `order_id`** (1:1 entre si), então nenhum valor se repete.

## 4. Checklist de grão (rode mentalmente antes do validador)
1. Qual é o grão de **cada** CTE/subquery? Está escrito em comentário?
2. Há duas tabelas 1:N no mesmo FROM? Se sim, pré-agregue.
3. A métrica somada está no lado N do JOIN (ou o JOIN é 1:1)?
4. Toda contagem de pedido/cliente usa `DISTINCT` sobre a chave certa?
5. Um JOIN interno removeu entidades que deveriam ser contadas?
