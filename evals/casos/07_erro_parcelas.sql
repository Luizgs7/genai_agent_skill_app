-- esperado: PAGTO-01
SELECT SUM(p.payment_value * p.payment_installments) AS total
FROM order_payments p JOIN orders o ON o.order_id = p.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable');
