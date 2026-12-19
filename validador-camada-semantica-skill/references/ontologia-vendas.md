# Domínio: Vendas e Produto

> Bounded context: captação comercial de pedidos e seus itens. Tabelas: `orders`, `order_items`, `products`.
> Ler junto: `regras-anti-fanout.md` se cruzar com pagamentos/avaliações; `ontologia-logistica.md` se houver período.

## 1. Entidades, grão e identidade

| Entidade | Tabela | Grão (1 linha =) | Chave primária | Linhas |
|---|---|---|---|---|
| Pedido | `orders` | 1 pedido | `order_id` | 99.441 |
| Item de pedido | `order_items` | 1 unidade vendida (linha de pedido) | (`order_id`, `order_item_id`) | 112.650 |
| Produto | `products` | 1 produto do catálogo | `product_id` | 32.951 |

Regras de identidade:
- `order_item_id` é um **sequencial dentro do pedido** (1, 2, 3...), não um ID global. Um pedido com 3 unidades do mesmo produto tem 3 linhas. Portanto `COUNT(*)` em `order_items` = **unidades/itens**, não pedidos nem produtos distintos.
- Um pedido pode ter itens de **vendedores diferentes** (1.278 pedidos são multi-vendedor).
- `orders` não tem valor monetário. **Todo valor de venda vem de `order_items`** (`price`, `freight_value`).
- 775 pedidos não têm nenhum item (quase todos `unavailable`/`canceled`/`created`). `JOIN` interno com `order_items` os elimina, o que é correto para métricas monetárias e errado para contagem de pedidos por status.
- `products.product_category_name` é nula em 610 produtos: agrupe como `COALESCE(product_category_name, 'sem_categoria')`. As colunas `product_name_lenght`/`product_description_lenght` têm o erro de grafia original do dataset; use o nome como está.

## 2. Colunas semânticas

| Coluna | Significado | Tipo semântico |
|---|---|---|
| `order_items.price` | Preço do item (sem frete) | Monetário, aditivo |
| `order_items.freight_value` | Frete rateado para o item | Monetário, aditivo |
| `orders.order_status` | Estado do ciclo de vida do pedido | Dimensão / filtro obrigatório |

### Domínio de `order_status`

| Status | Pedidos | Significado | Entra no GMV? | Conta como "concluído"? |
|---|---|---|---|---|
| `delivered` | 96.478 | Entregue ao cliente | Sim | **Sim** |
| `shipped` | 1.107 | Em trânsito | Sim | Não |
| `invoiced` | 314 | Faturado, aguardando envio | Sim | Não |
| `processing` | 301 | Em separação | Sim | Não |
| `approved` | 2 | Pagamento aprovado | Sim | Não |
| `created` | 5 | Criado, sem aprovação | Sim (sem itens, valor 0) | Não |
| `canceled` | 625 | Cancelado | **Não** | Não |
| `unavailable` | 609 | Indisponível (não atendido) | **Não** | Não |

## 3. Métricas canônicas

### M-GMV: GMV (Gross Merchandise Value)
- **Definição:** valor bruto transacionado em produtos + frete, de pedidos não cancelados.
- **Fórmula:** `SUM(order_items.price + order_items.freight_value)`
- **Filtro obrigatório:** `orders.order_status NOT IN ('canceled', 'unavailable')`
- **Aditividade:** aditiva em todas as dimensões (pode somar por mês, categoria, estado).
- **Âncora temporal padrão:** `order_purchase_timestamp`.
- **Valor de referência (base inteira):** R$ 15.735.527,03 em 98.199 pedidos.

```sql
-- grão: 1 linha por item; soma direta é segura porque não há outra tabela 1:N no JOIN
SELECT SUM(i.price + i.freight_value) AS gmv
FROM order_items i
JOIN orders o ON o.order_id = i.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable');
```

### M-RECEITA: Receita Líquida de Produto
- **Definição:** valor de produto (sem frete) de pedidos efetivamente entregues. "Líquida" aqui significa *sem frete e sem pedidos não concluídos*; o dataset não tem comissão, impostos nem devoluções.
- **Fórmula:** `SUM(order_items.price)`
- **Filtro obrigatório:** `orders.order_status = 'delivered'`
- **Aditividade:** aditiva.
- **Âncora temporal padrão:** `order_purchase_timestamp` (visão comercial). Se a pergunta for sobre **reconhecimento de receita**, use `order_delivered_customer_date` (ver ontologia-logistica.md).
- **Valor de referência:** R$ 13.221.498,11.

### M-TICKET: Ticket Médio
- **Definição:** GMV médio por pedido.
- **Fórmula:** `SUM(price + freight_value) / COUNT(DISTINCT order_id)`, com o mesmo filtro do GMV.
- **Aditividade:** **não aditiva** (razão). Nunca some nem tire média de tickets mensais; recalcule a partir de numerador e denominador.
- **Proibido:** `AVG(price)` ou `AVG(price + freight_value)` sobre `order_items`. Isso é o valor médio **por item** (R$ 120,65 só em `price`), não por pedido.
- **Valor de referência:** R$ 160,24.

```sql
SELECT SUM(i.price + i.freight_value) / COUNT(DISTINCT i.order_id) AS ticket_medio
FROM order_items i
JOIN orders o ON o.order_id = i.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable');
```

### M-PEDIDOS: Quantidade de Pedidos
- **Fórmula:** `COUNT(DISTINCT orders.order_id)`. Se a query tiver qualquer tabela 1:N no FROM, `DISTINCT` é obrigatório.
- **Filtro:** depende da intenção (ver glossário: "pedidos", "pedidos concluídos"). Padrão: `NOT IN ('canceled','unavailable')`.
- **Aditividade:** aditiva por tempo e status; **semi-aditiva por categoria/vendedor** (um pedido com itens de 2 categorias aparece nas duas; a soma das categorias é maior que o total).

### M-ITENS: Itens Vendidos
- **Fórmula:** `COUNT(*)` em `order_items` (ou `COUNT(order_item_id)`), com o filtro do GMV.
- **Aditividade:** aditiva.

## 4. Armadilhas do domínio
- **V-01:** somar `price` sem juntar `orders` = ignorar status, o que inclui cancelados.
- **V-02:** GMV por categoria + "total de pedidos" por categoria: o total de pedidos **não fecha** com a soma das linhas (semi-aditividade). Informe isso no parecer.
- **V-03:** "Produtos vendidos" pode ser unidades (`COUNT(*)`) ou SKUs distintos (`COUNT(DISTINCT product_id)`). Declare qual foi usado.
