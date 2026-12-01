-- Запросы для защиты: sqlite3 data/output.db < sql/queries.sql
.headers on
.mode column

-- 1. Сколько записей в таблице (должно быть >= 200)
SELECT COUNT(*) AS total_products FROM products;

-- 2. Примеры строк
SELECT product_id, name, price_kzt, sold_by, rating, discount_percent, label
FROM products
LIMIT 5;

-- 3. Агрегация: средняя цена и рейтинг по типу продажи (шт / кг)
SELECT sold_by,
       COUNT(*)                 AS products,
       ROUND(AVG(price_kzt), 0) AS avg_price_kzt,
       ROUND(AVG(rating), 2)    AS avg_rating
FROM products
GROUP BY sold_by;

-- 4. Топ-5 самых больших скидок
SELECT name, price_kzt, discount_percent
FROM products
WHERE discount_percent > 0
ORDER BY discount_percent DESC
LIMIT 5;

-- 5. Премиум против обычных
SELECT is_premium,
       COUNT(*)                 AS products,
       ROUND(AVG(price_kzt), 0) AS avg_price_kzt
FROM products
GROUP BY is_premium;

-- 6. Пропуски: у скольких товаров нет рейтинга
SELECT COUNT(*) AS without_rating FROM products WHERE rating IS NULL;
