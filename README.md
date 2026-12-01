# DataCollection-Exam: from a website to a database

A small data pipeline with three steps:

1. **Scrape**: collect products from a website
2. **Clean**: fix and prepare the data
3. **Load**: save the data into a SQLite database

Apache Airflow runs all three steps automatically once a day.

## Website

We use **[arbuz.kz](https://arbuz.kz/ru/almaty/catalog/cat/225166-konditerskie_izdeliya)**, an online grocery store in Almaty. We take products from the "Кондитерские изделия" (sweets) category.

The site is dynamic. Products are shown by JavaScript after the page loads, and more products appear only when you click the "Показать ещё" ("Show more") button. A simple `requests` call would get a page with no products. That's why we use **Selenium** with a headless Chrome browser: it waits for the products to appear and clicks the button.

For each product we collect: name, link, price, rating, label (discount or "Премиум") and scraping time.

## Project structure

```
├── README.md
├── requirements.txt
├── airflow_dag.py          # Airflow DAG: scrape >> clean >> load
├── src/
│   ├── scraper.py          # scrape() -> data/raw_products.csv
│   ├── cleaner.py          # clean()  -> data/clean_products.csv
│   └── loader.py           # load()   -> data/output.db
├── sql/
│   ├── create_table.sql    # table schema
│   └── queries.sql         # queries to check the data
└── data/
```

## Installation

You need Python 3.10+ and Google Chrome.

```bash
git clone https://github.com/adelmnv/DataCollection-Exam
cd DataCollection-Exam
pip install -r requirements.txt
```

## How to run the steps without Airflow

```bash
python src/scraper.py   # -> data/raw_products.csv
python src/cleaner.py   # -> data/clean_products.csv
python src/loader.py    # -> data/output.db
```

Or all three steps at once (each step starts only if the previous one worked):

```bash
python src/scraper.py && python src/cleaner.py && python src/loader.py
```

The scraper takes about 1–2 minutes. No browser window opens, because Chrome runs in the background.

## How to run Airflow

Airflow works on Linux and macOS. On Windows, use WSL or Docker.

```bash
AIRFLOW_VERSION=3.4.0
PYTHON_VERSION="$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
pip install "apache-airflow==${AIRFLOW_VERSION}" \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"

export AIRFLOW_HOME=~/airflow
mkdir -p $AIRFLOW_HOME/dags
cp airflow_dag.py $AIRFLOW_HOME/dags/
airflow standalone
```

Then:
1. Open http://localhost:8080 in your browser.
2. Log in as `admin`. The password is printed in the terminal.
3. Find the DAG, turn it on and click **Trigger**.

The DAG runs once a day (`@daily`), retries a failed task, and writes logs for every step.

## Expected output

- `data/raw_products.csv`: about 440 raw products
- `data/clean_products.csv`: about 440 clean products. The minimum is 200; if fewer remain, the cleaning step stops with an error.
- `data/cleaning_report.csv`: each cleaning step and how many rows it changed
- `data/output.db`: SQLite database with the table `products`

If you run the pipeline again, no duplicates are created. New products are added, and existing products get their price, discount and rating updated.

## Table `products`

| Column | Type | Rules | Meaning |
|---|---|---|---|
| product_id | INTEGER | PRIMARY KEY | product id from the link |
| name | TEXT | NOT NULL | product name |
| name_lower | TEXT | NOT NULL | name in lowercase |
| url | TEXT | NOT NULL, UNIQUE | product link |
| price_kzt | REAL | NOT NULL, > 0 | price in tenge |
| sold_by | TEXT | NOT NULL, 'шт' or 'кг' | sold per piece or per kg |
| rating | REAL | 0–5, can be empty | rating (empty if no reviews) |
| discount_percent | INTEGER | NOT NULL, 0–99 | discount in % |
| label | TEXT | NOT NULL | "Премиум" or "Нет" |
| is_premium | INTEGER | NOT NULL, 0 or 1 | premium product or not |
| scraped_at | TEXT | NOT NULL | when the data was collected |

## How to check the database

In the terminal:

```bash
sqlite3 data/output.db < sql/queries.sql
```

Or open `data/output.db` in [DB Browser for SQLite](https://sqlitebrowser.org/) and look at the **Browse Data** tab.
