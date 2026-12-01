import os
import sqlite3
import logging

import pandas as pd

log = logging.getLogger(__name__)

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLEAN_FILE = os.path.join(PROJECT_DIR, "data", "clean_products.csv")
DB_FILE = os.path.join(PROJECT_DIR, "data", "output.db")
SCHEMA_FILE = os.path.join(PROJECT_DIR, "sql", "create_table.sql")

COLUMNS = ["product_id", "name", "name_lower", "url", "price_kzt", "sold_by",
           "rating", "discount_percent", "label", "is_premium", "scraped_at"]

# UPSERT: новый товар вставляется, уже существующий (тот же product_id) обновляется.
# Повторный запуск не создаёт дублей, а цены/скидки/рейтинг становятся актуальными.
UPSERT_SQL = f"""
INSERT INTO products ({", ".join(COLUMNS)})
VALUES ({", ".join("?" for _ in COLUMNS)})
ON CONFLICT(product_id) DO UPDATE SET
    name             = excluded.name,
    name_lower       = excluded.name_lower,
    url              = excluded.url,
    price_kzt        = excluded.price_kzt,
    sold_by          = excluded.sold_by,
    rating           = excluded.rating,
    discount_percent = excluded.discount_percent,
    label            = excluded.label,
    is_premium       = excluded.is_premium,
    scraped_at       = excluded.scraped_at
"""


def create_table(conn):
    with open(SCHEMA_FILE, encoding="utf-8") as f:
        conn.executescript(f.read())
    log.info("Table 'products' is ready (schema: %s)", SCHEMA_FILE)


def load():
    if not os.path.exists(CLEAN_FILE):
        raise FileNotFoundError(f"Clean file not found: {CLEAN_FILE}")

    df = pd.read_csv(CLEAN_FILE)
    log.info("Read %d rows from %s", len(df), CLEAN_FILE)

    missing = set(COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Columns missing in clean file: {sorted(missing)}")

    df = df[COLUMNS]
    df["product_id"] = df["product_id"].astype(int)
    df["scraped_at"] = pd.to_datetime(df["scraped_at"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    # NaN -> None, чтобы в SQLite попал настоящий NULL (например, rating)
    rows = df.astype(object).where(df.notna(), None).values.tolist()

    os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    try:
        create_table(conn)
        count_before = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]

        with conn:  # одна транзакция: либо всё, либо ничего
            conn.executemany(UPSERT_SQL, rows)

        count_after = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    finally:
        conn.close()

    inserted = count_after - count_before
    log.info("Rows in table: %d -> %d (new: %d, updated: %d)",
             count_before, count_after, inserted, len(rows) - inserted)
    log.info("Database saved to %s", DB_FILE)
    return DB_FILE


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    load()
