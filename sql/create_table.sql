-- Схема таблицы для очищенных товаров arbuz.kz (кондитерские изделия)
-- Колонки 1-в-1 совпадают с data/clean_products.csv, который пишет src/cleaner.py

CREATE TABLE IF NOT EXISTS products (
    product_id       INTEGER PRIMARY KEY,                 -- id из URL товара (/item/320531-...)
    name             TEXT    NOT NULL,                    -- название после нормализации пробелов
    name_lower       TEXT    NOT NULL,                    -- название в нижнем регистре (для поиска)
    url              TEXT    NOT NULL UNIQUE,             -- ссылка без ?ref=catalog
    price_kzt        REAL    NOT NULL CHECK (price_kzt > 0),
    sold_by          TEXT    NOT NULL CHECK (sold_by IN ('шт', 'кг')),
    rating           REAL             CHECK (rating BETWEEN 0 AND 5),  -- NULL = рейтинга нет
    discount_percent INTEGER NOT NULL DEFAULT 0 CHECK (discount_percent BETWEEN 0 AND 99),
    label            TEXT    NOT NULL DEFAULT 'Нет',      -- метка категории (Премиум и т.п.)
    is_premium       INTEGER NOT NULL DEFAULT 0 CHECK (is_premium IN (0, 1)),
    scraped_at       TEXT    NOT NULL                     -- дата/время сбора, ISO 'YYYY-MM-DD HH:MM:SS'
);

CREATE INDEX IF NOT EXISTS idx_products_price ON products (price_kzt);
