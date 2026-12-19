-- esperado: TEMPO-01
SELECT 100.0 * COUNT(*) FILTER (WHERE order_delivered_customer_date > order_estimated_delivery_date) / COUNT(*) AS taxa
FROM orders
WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL;
