-- esperado: FANOUT-01
-- GMV e valor pago no mesmo JOIN cru: itens x pagamentos multiplicam
SELECT SUM(i.price + i.freight_value) AS gmv, SUM(p.payment_value) AS pago
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
JOIN order_payments p ON p.order_id = o.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable');
