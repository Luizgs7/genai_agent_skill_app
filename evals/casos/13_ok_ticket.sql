-- esperado: OK
SELECT SUM(i.price + i.freight_value) / COUNT(DISTINCT i.order_id) AS ticket_medio
FROM order_items i
JOIN orders o ON o.order_id = i.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable');
