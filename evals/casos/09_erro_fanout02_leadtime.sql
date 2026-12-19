-- esperado: FANOUT-02, CONTAGEM-01
-- tempo de entrega por categoria ponderado por itens + COUNT(*) de linhas
SELECT pr.product_category_name,
       AVG(DATE_DIFF('day', o.order_purchase_timestamp, o.order_delivered_customer_date)) AS dias,
       COUNT(*) AS pedidos
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
JOIN products pr ON pr.product_id = i.product_id
WHERE o.order_status = 'delivered'
GROUP BY 1;
