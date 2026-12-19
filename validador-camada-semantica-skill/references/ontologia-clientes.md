# Domínio: Clientes (Identidade)

> Bounded context: quem compra. Tabela: `customers` (+ `orders`).
> Ponto mais perigoso da ontologia: **a chave "óbvia" não identifica a pessoa.**

## 1. Entidade, grão e identidade

| Entidade | Tabela | Grão (1 linha =) | Chave | Linhas |
|---|---|---|---|---|
| Registro de cliente **por pedido** | `customers` | 1 `customer_id` | `customer_id` | 99.441 |
| **Cliente (pessoa real)** | `customers` | - | `customer_unique_id` | 96.096 distintos |

Regras de identidade (verificadas nos dados):
- `customer_id` é uma **chave transacional**: a Olist gera um `customer_id` novo **a cada pedido**. Verificado: nenhum `customer_id` aparece em mais de 1 pedido, então `orders` ↔ `customers` é **1:1** por `customer_id`.
- A pessoa real é `customer_unique_id`. 2.997 pessoas fizeram mais de um pedido, cada um com um `customer_id` diferente.
- Consequência: `COUNT(DISTINCT customer_id)` = nº de **pedidos**, não de clientes. Medido: 98.207 vs **94.990** clientes reais em pedidos válidos (+3,4% de inflação).
- O endereço (`customer_city`, `customer_state`, `customer_zip_code_prefix`) é o **endereço de entrega daquele pedido**. A mesma pessoa pode ter estados diferentes em pedidos diferentes, então "clientes por estado" pode contar a mesma pessoa em mais de um estado.

## 2. Métricas canônicas

### M-CLIENTES: Clientes Únicos (compradores)
- **Fórmula:** `COUNT(DISTINCT customers.customer_unique_id)`
- **Filtro padrão:** `orders.order_status NOT IN ('canceled','unavailable')`
- **Aditividade:** **não aditiva** no tempo e nas dimensões. Clientes de jan + clientes de fev ≠ clientes do bimestre. Recalcule para cada janela.
- **Valor de referência:** 94.990.

### M-RECORRENTES: Clientes Recorrentes
- **Definição:** clientes (`customer_unique_id`) com **2 ou mais pedidos válidos distintos** na janela analisada.
- **Filtro:** `order_status NOT IN ('canceled','unavailable')`.
- **Aditividade:** não aditiva. A janela precisa ser declarada.
- **Valor de referência (base inteira):** 2.888 clientes (3,04% da base).

```sql
-- grão da CTE: 1 linha por cliente real
WITH pedidos_por_cliente AS (
    SELECT c.customer_unique_id,
           COUNT(DISTINCT o.order_id) AS qtd_pedidos
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY c.customer_unique_id
)
SELECT COUNT(*) FILTER (WHERE qtd_pedidos >= 2)              AS clientes_recorrentes,
       100.0 * COUNT(*) FILTER (WHERE qtd_pedidos >= 2) / COUNT(*) AS pct_recorrentes
FROM pedidos_por_cliente;
```

Variante "**recompra** no período X" (cliente que já tinha comprado antes e voltou em X): definição diferente, então PERGUNTE (ver glossário).

## 3. Armadilhas do domínio
- **CLIENTE-01:** `COUNT(DISTINCT customer_id)` como "clientes". O validador bloqueia.
- **C-02:** recorrência calculada com `GROUP BY customer_id HAVING COUNT(*) > 1` retorna **zero** sempre, porque cada `customer_id` tem exatamente 1 pedido.
- **C-03:** taxa de recorrência é muito baixa (~3%). Um resultado de 30% indica erro de grão.
