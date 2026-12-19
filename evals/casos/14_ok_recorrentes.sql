-- esperado: OK
WITH pedidos_por_cliente AS (   -- grão: 1 linha por cliente real
    SELECT c.customer_unique_id, COUNT(DISTINCT o.order_id) AS qtd_pedidos
    FROM orders o JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY c.customer_unique_id
)
SELECT COUNT(*) FILTER (WHERE qtd_pedidos >= 2) AS clientes_recorrentes
FROM pedidos_por_cliente;
