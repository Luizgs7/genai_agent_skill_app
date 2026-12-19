# Domínio: Logística e Âncoras Temporais

> Bounded context: ciclo de vida temporal do pedido (compra → aprovação → despacho → entrega). Tabela: `orders`.
> **Obrigatório** para qualquer pergunta com período, mês, ano, tendência, prazo ou atraso.

## 1. Linha do tempo do pedido (colunas de `orders`)

| Ordem | Coluna | Evento de negócio | Nulos (motivo) |
|---|---|---|---|
| 1 | `order_purchase_timestamp` | Compra/captação | 0 (sempre preenchida) |
| 2 | `order_approved_at` | Aprovação do pagamento | 160 (`created` e parte dos `canceled`) |
| 3 | `order_delivered_carrier_date` | Entrega à transportadora | 1.783 (ainda não despachado) |
| 4 | `order_delivered_customer_date` | Entrega ao cliente | 2.965 (em trânsito, cancelado, indisponível) |
| - | `order_estimated_delivery_date` | Prazo prometido | 0. **Sempre à meia-noite** (`00:00:00`): é uma data, não um instante |

## 2. Âncoras temporais: qual data usar

| Intenção da pergunta | Âncora | Exemplo |
|---|---|---|
| Vendas/GMV/pedidos/ticket "do mês", demanda, sazonalidade, comportamento de compra | `order_purchase_timestamp` (**padrão**) | "Qual foi o GMV de nov/2017?" |
| Valor pago, conciliação financeira, aprovação | `order_approved_at` | "Quanto foi aprovado em janeiro?" |
| Receita reconhecida, entregas realizadas, SLA, tempo de entrega | `order_delivered_customer_date` | "Quanto entregamos em março?" |
| Desempenho da transportadora | `order_delivered_carrier_date` → `order_delivered_customer_date` | "Tempo médio de transporte" |
| Avaliações por data | `order_reviews.review_creation_date` | "Nota média de julho" |

Se a pergunta não deixar claro e a métrica for de **receita reconhecida**, PERGUNTE: "por data da compra ou por data da entrega?". Para GMV/pedidos, assuma a compra e declare a premissa.

## 3. Tratamento de nulos
- Ao ancorar em `order_approved_at` ou `order_delivered_customer_date`, os pedidos com a data nula **somem do período**. Isso é correto (o evento ainda não aconteceu), mas **declare no parecer** que pedidos em trânsito/não aprovados ficaram de fora.
- Inconsistências conhecidas: 8 pedidos `delivered` sem `order_delivered_customer_date` e 6 `canceled` com data de entrega preenchida. Para métricas de entrega, filtre **ambos**: `order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL`.
- Nunca use `COALESCE` para preencher data de entrega nula com a data estimada ou com a data atual.

## 4. Cobertura temporal do dataset
- Compras de **2016-09-04 a 2018-10-17**.
- **Meses incompletos ou anômalos:** 2016-09 (4 pedidos), 2016-10 (324), **2016-11 (0, buraco)**, 2016-12 (1), 2018-09 (16), 2018-10 (4).
- **Janela confiável para tendências:** `2017-01-01 <= order_purchase_timestamp < 2018-09-01`. Ao mostrar série mensal ou comparar crescimento, alerte se a janela incluir meses fora dela.
- Pedidos comprados no fim do período ainda estavam em trânsito no corte, então métricas de entrega de 2018-08 em diante estão **viesadas** (censura à direita).

## 5. Métricas canônicas

### M-ATRASO: Taxa de Atraso Logístico
- **Definição:** % de pedidos entregues após a data prometida.
- **Fórmula:** `COUNT(*) FILTER (WHERE CAST(order_delivered_customer_date AS DATE) > CAST(order_estimated_delivery_date AS DATE)) / COUNT(*)`
- **Universo (denominador):** `order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL`.
- **Comparar em grão de DATA**, não de timestamp: como o prazo é sempre `00:00`, comparar timestamps marca como atrasada toda entrega feita **no próprio dia do prazo**. Medido: 8,11% (timestamp, errado) vs **6,77% (data, canônico)**.
- **Aditividade:** não aditiva (razão). Recalcule por recorte.
- **Âncora padrão:** `order_estimated_delivery_date` ou `order_delivered_customer_date` (pergunte se a análise for mensal e a intenção for ambígua; padrão = mês da entrega).

```sql
-- grão: 1 linha por pedido entregue
SELECT
    100.0 * COUNT(*) FILTER (
        WHERE CAST(order_delivered_customer_date AS DATE) > CAST(order_estimated_delivery_date AS DATE)
    ) / COUNT(*) AS taxa_atraso_pct
FROM orders
WHERE order_status = 'delivered'
  AND order_delivered_customer_date IS NOT NULL;
```

### M-LEADTIME: Tempo Médio de Entrega (dias)
- **Fórmula:** `AVG(DATE_DIFF('day', order_purchase_timestamp, order_delivered_customer_date))`, no mesmo universo da M-ATRASO.
- `AVG` aqui é correto porque o grão já é 1 linha por pedido (`orders`). Se houver JOIN com `order_items`, pré-agregue primeiro.
