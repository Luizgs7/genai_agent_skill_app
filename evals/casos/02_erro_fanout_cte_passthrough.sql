-- esperado: FANOUT-01
-- CTE sem agregação não protege: só "renomeia" a tabela N
WITH r AS (SELECT order_id, review_score FROM order_reviews)
SELECT SUM(i.price) AS receita, AVG(r.review_score) AS nota
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
JOIN r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered';
