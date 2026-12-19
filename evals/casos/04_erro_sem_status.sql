-- esperado: STATUS-01
SELECT SUM(price + freight_value) AS gmv FROM order_items;
