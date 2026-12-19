-- esperado: OK
-- padrão canônico: cada tabela 1:N pré-agregada no grão order_id
WITH itens AS (        -- grão: 1 linha por order_id
    SELECT order_id, SUM(price + freight_value) AS gmv_pedido
    FROM order_items GROUP BY order_id
),
pagamentos AS (        -- grão: 1 linha por order_id
    SELECT order_id, SUM(payment_value) AS pago_pedido
    FROM order_payments GROUP BY order_id
),
avaliacoes AS (        -- grão: 1 linha por order_id
    SELECT order_id, AVG(review_score) AS nota_pedido
    FROM order_reviews GROUP BY order_id
)
SELECT DATE_TRUNC('month', o.order_purchase_timestamp) AS mes_compra,
       COUNT(DISTINCT o.order_id) AS pedidos,
       SUM(i.gmv_pedido) AS gmv,
       SUM(p.pago_pedido) AS valor_pago,
       AVG(a.nota_pedido) AS nota_media
FROM orders o
JOIN itens i ON i.order_id = o.order_id
LEFT JOIN pagamentos p ON p.order_id = o.order_id
LEFT JOIN avaliacoes a ON a.order_id = o.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable')
  AND o.order_approved_at IS NOT NULL
  AND o.order_purchase_timestamp >= '2017-01-01'
  AND o.order_purchase_timestamp <  '2018-09-01'
GROUP BY 1 ORDER BY 1;
