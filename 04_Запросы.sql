-- День 6. Напишите SELECT для каждого задания. Перед каждым запросом укажите номер задания в комментарии.
-- Здесь ваше решение.

SELECT
pr.product_id,
SUM(pr.norm * r.price) AS unit_cost
FROM product_resources pr
JOIN resources r ON r.id = pr.resource_id
GROUP BY pr.product_id
ORDER BY pr.product_id;

SELECT
oi.order_id,
SUM(oi.quantity * pr.norm * r.price) AS order_total
FROM order_items oi
JOIN product_resources pr ON pr.product_id = oi.product_id
JOIN resources r  ON r.id = pr.resource_id
GROUP BY oi.order_id
ORDER BY oi.order_id;

SELECT
r.kind,
SUM(oi.quantity * pr.norm * r.price) AS kind_total
FROM order_items oi
JOIN product_resources pr ON pr.product_id = oi.product_id
JOIN resources r  ON r.id = pr.resource_id
WHERE oi.order_id = 1
GROUP BY r.kind
ORDER BY r.kind;

