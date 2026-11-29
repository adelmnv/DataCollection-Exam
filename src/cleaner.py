import os
import logging

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_FILE = os.path.join(PROJECT_DIR, "data", "raw_products.csv")
CLEAN_FILE = os.path.join(PROJECT_DIR, "data", "clean_products.csv")
REPORT_FILE = os.path.join(PROJECT_DIR, "data", "cleaning_report.csv")

MIN_ROWS = 200

report = []

def add_step(step, affected):
    report.append({"step": step, "affected_rows": int(affected)})
    log.info("%s: %d rows", step, affected)


def clean_text(series):
    return series.str.replace(r"\s+", " ", regex=True).str.strip()


def clean():
    report.clear()

    df = pd.read_csv(RAW_FILE)
    rows_before = len(df)
    log.info("Raw rows: %d", rows_before)

    raw_name = df["name"]
    df["name"] = clean_text(df["name"])
    add_step("Whitespace/line breaks removed in name", (raw_name != df["name"]).sum())

    raw_url = df["url"]
    df["url"] = clean_text(df["url"]).str.split("?").str[0]
    add_step("'?ref=catalog' removed from url", (raw_url != df["url"]).sum())

    df["name_lower"] = df["name"].str.lower()

    before = len(df)
    df = df.dropna(subset=["name", "url"])
    add_step("Rows without name/url dropped", before - len(df))

    df["product_id"] = pd.to_numeric(df["url"].str.extract(r"/item/(\d+)-")[0], errors="coerce")

    before = len(df)
    df = df.drop_duplicates(subset=["product_id"])
    add_step("Duplicates by product_id dropped", before - len(df))

    same_name = df.duplicated(subset=["name_lower"], keep=False)
    add_step("Rows with same name but different product_id (kept)", same_name.sum())


    df["price_kzt"] = pd.to_numeric(df["price"].str.replace(r"\D", "", regex=True),
                                    errors="coerce")
    add_step("price '2 169₸' -> number", df["price_kzt"].notna().sum())

    df["rating"] = pd.to_numeric(df["rating"].str.replace(",", "."), errors="coerce")
    add_step("rating '4,7' -> number", df["rating"].notna().sum())

    df["scraped_at"] = pd.to_datetime(df["scraped_at"], errors="coerce")

    is_by_kg = df["name"].str.contains(r"кг$", regex=True)
    df["sold_by"] = "шт"
    df.loc[is_by_kg, "sold_by"] = "кг"
    add_step("Products sold by kg (price per kg)", is_by_kg.sum())


    df["label"] = clean_text(df["label"])

    df["discount_percent"] = pd.to_numeric(df["label"].str.extract(r"(\d+)\s*%")[0],
                                           errors="coerce")
    add_step("Discount '−25%' -> discount_percent", df["discount_percent"].notna().sum())

    df["label"] = df["label"].str.replace(r"[−-]?\d+\s*%,?", "", regex=True).str.strip()
    df.loc[df["label"] == "", "label"] = np.nan

    both = df["discount_percent"].notna() & df["label"].notna()
    add_step("Labels with discount AND category split", both.sum())

    df["is_premium"] = df["label"].str.contains("Премиум", na=False).astype(int)
    add_step("Premium products (is_premium=1)", df["is_premium"].sum())


    add_step("No rating -> stays NULL", df["rating"].isna().sum())

    add_step("No category label -> 'Нет'", df["label"].isna().sum())
    df["label"] = df["label"].fillna("Нет")

    add_step("No discount -> 0", df["discount_percent"].isna().sum())
    df["discount_percent"] = df["discount_percent"].fillna(0).astype(int)

    bad_rating = df["rating"].notna() & ~df["rating"].between(0, 5)
    df.loc[bad_rating, "rating"] = np.nan
    add_step("Rating outside 0-5 -> NULL", bad_rating.sum())

    bad_price = df["price_kzt"].isna() | (df["price_kzt"] <= 0)
    df = df[~bad_price]
    add_step("Rows without valid price dropped", bad_price.sum())

    bad_discount = ~df["discount_percent"].between(0, 99)
    df.loc[bad_discount, "discount_percent"] = 0
    add_step("Discount outside 0-99 -> 0", bad_discount.sum())

    columns = ["product_id", "name", "name_lower", "url", "price_kzt", "sold_by",
               "rating", "discount_percent", "label", "is_premium", "scraped_at"]
    df = df[columns]

    add_step(f"TOTAL rows: {rows_before} -> {len(df)}", len(df))
    log.info("Missing values after cleaning:\n%s", df.isna().sum().to_string())
    log.info("Data types:\n%s", df.dtypes.to_string())

    if len(df) < MIN_ROWS:
        raise ValueError(f"Less than {MIN_ROWS} records after cleaning: {len(df)}")

    df.to_csv(CLEAN_FILE, index=False, encoding="utf-8")
    pd.DataFrame(report).to_csv(REPORT_FILE, index=False, encoding="utf-8")
    log.info("Saved %d clean rows to %s", len(df), CLEAN_FILE)
    log.info("Cleaning report saved to %s", REPORT_FILE)
    return CLEAN_FILE


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    clean()