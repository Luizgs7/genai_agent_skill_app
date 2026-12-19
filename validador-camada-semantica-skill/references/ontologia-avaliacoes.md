# Domínio: Experiência do Cliente (Avaliações)

> Bounded context: satisfação pós-compra. Tabela: `order_reviews`.
> Ler junto: `regras-anti-fanout.md` se cruzar com `order_items` (nota por produto/categoria/vendedor).

## 1. Entidade, grão e identidade

| Entidade | Tabela | Grão (1 linha =) | Chave primária | Linhas |
|---|---|---|---|---|
| Avaliação | `order_reviews` | 1 avaliação vinculada a 1 pedido | (`review_id`, `order_id`), **composta** | 99.224 |

**Correção da premissa "1 pedido = 1 avaliação" (verificado nos dados):**
- `review_id` **não é único**: 789 `review_id` aparecem ligados a mais de um pedido (a mesma resposta foi replicada para pedidos da mesma compra).
- **547 pedidos têm 2 ou mais avaliações**, às vezes com notas diferentes (ex.: `[4, 5]`).
- **768 pedidos não têm avaliação.**
- Portanto `orders` → `order_reviews` é **1 : 0..N**, e não 1:1. JOIN interno com reviews **descarta** pedidos sem nota e **duplica** pedidos com várias.

## 2. Colunas semânticas

| Coluna | Significado | Tipo |
|---|---|---|
| `review_score` | Nota 1 a 5 | Ordinal; média é aceitável como indicador, **não aditiva** |
| `review_creation_date` | Data do envio da pesquisa | Âncora temporal de avaliação |
| `review_answer_timestamp` | Data da resposta | Atributo |
| `review_comment_message` | Texto livre (maioria nula) | Atributo |

## 3. Métricas canônicas

### M-NOTA: Nota Média de Avaliação
- **Definição:** média de nota **por pedido** (cada pedido pesa 1, mesmo com avaliação duplicada).
- **Fórmula:** primeiro `AVG(review_score)` por `order_id` (CTE), depois `AVG` dessa média sobre os pedidos.
- **Aditividade:** não aditiva.
- **Valor de referência:** 4,087 por pedido (média simples por linha: 4,086; a diferença é pequena na base inteira, mas cresce em recortes com muitas duplicatas).

### M-NPS-PROXY: % de Avaliações Negativas
- `COUNT(DISTINCT order_id) FILTER (WHERE nota_pedido <= 2) / COUNT(DISTINCT order_id)`, sobre a CTE no grão de pedido.

```sql
-- grão da CTE: 1 linha por pedido avaliado
WITH nota_pedido AS (
    SELECT order_id, AVG(review_score) AS nota
    FROM order_reviews
    GROUP BY order_id
)
SELECT AVG(nota)                                          AS nota_media,
       100.0 * COUNT(*) FILTER (WHERE nota <= 2) / COUNT(*) AS pct_negativas
FROM nota_pedido;
```

## 4. Nota por produto, categoria ou vendedor (caso perigoso)
A nota é do **pedido**, não do item. Ao cruzar com `order_items`:
1. Pré-agregue reviews em `nota_pedido` (grão `order_id`).
2. Para não ponderar pedidos com muitos itens, reduza os itens ao grão (`order_id`, dimensão) com `SELECT DISTINCT order_id, categoria` antes do JOIN.
3. Declare no parecer que pedidos multi-categoria atribuem a mesma nota a cada categoria.

## 5. Armadilhas do domínio
- **R-01:** `JOIN order_items ... JOIN order_reviews` direto → chasm trap (FANOUT-01). Medido: GMV cai de R$ 15,84 mi para R$ 15,77 mi. O valor parece "plausível", mas é a soma de dois erros: pedidos sem review foram descartados e pedidos com 2 reviews foram duplicados.
- **R-02:** `COUNT(review_id)` ≠ nº de pedidos avaliados. Use `COUNT(DISTINCT order_id)`.
