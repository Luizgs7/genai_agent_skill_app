-- esperado: CLIENTE-01
SELECT COUNT(DISTINCT customer_id) AS clientes
FROM orders
WHERE order_status NOT IN ('canceled', 'unavailable');
