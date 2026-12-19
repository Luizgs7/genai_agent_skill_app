-- esperado: BINDING-01
SELECT SUM(valor_total) FROM orders WHERE order_status = 'delivered';
