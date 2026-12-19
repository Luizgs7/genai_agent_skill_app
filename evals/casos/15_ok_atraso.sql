-- esperado: OK
SELECT 100.0 * COUNT(*) FILTER (
         WHERE CAST(order_delivered_customer_date AS DATE) > CAST(order_estimated_delivery_date AS DATE)
       ) / COUNT(*) AS taxa_atraso_pct
FROM orders
WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL;
