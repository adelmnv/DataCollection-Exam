# DataCollection-Exam: от сайта до базы данных

Мини-пайплайн: **scrape → clean → load**, запускается в Apache Airflow раз в сутки.

## Сайт

**[arbuz.kz](https://arbuz.kz/ru/almaty/catalog/cat/225166-konditerskie_izdeliya)** — онлайн-супермаркет в Алматы, категория «Кондитерские изделия».

Сайт динамический: карточки товаров рисует JavaScript уже после загрузки страницы, а следующие товары подгружаются кнопкой «Показать ещё». Если скачать страницу через `requests`, товаров в HTML не будет. Поэтому используется Selenium (headless Chrome) с явными ожиданиями `WebDriverWait`.

Собираемые поля: название, ссылка, цена, рейтинг, метка (скидка / «Премиум»), время сбора.

## Структура

```
├── README.md
├── requirements.txt
├── airflow_dag.py          # DAG: scrape >> clean >> load
├── src/
│   ├── scraper.py          # scrape()  -> data/raw_products.csv
│   ├── cleaner.py          # clean()   -> data/clean_products.csv, data/cleaning_report.csv
│   └── loader.py           # load()    -> data/output.db
├── sql/
│   ├── create_table.sql    # схема таблицы products
│   └── queries.sql         # запросы для проверки
└── data/
```

## Установка

Нужны Python 3.10+ и Google Chrome (Selenium 4 сам скачивает подходящий chromedriver).

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Запуск без Airflow (по шагам)

```bash
python src/scraper.py   # сбор данных  -> data/raw_products.csv
python src/cleaner.py   # очистка      -> data/clean_products.csv
python src/loader.py    # загрузка     -> data/output.db
```

## Запуск Airflow

Airflow не работает на Windows напрямую: используйте WSL или Docker.

**Локально (Linux / macOS / WSL):**

```bash
AIRFLOW_VERSION=3.4.0
PYTHON_VERSION="$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
pip install "apache-airflow==${AIRFLOW_VERSION}" \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"

export AIRFLOW_HOME=~/airflow
mkdir -p $AIRFLOW_HOME/dags
cp airflow_dag.py $AIRFLOW_HOME/dags/     # или симлинк на папку проекта
airflow standalone                        # веб-интерфейс: http://localhost:8080
```

Логин `admin` и пароль выводятся в консоль при первом запуске (пароль также сохраняется в `$AIRFLOW_HOME/simple_auth_manager_passwords.json.generated`). В интерфейсе включите DAG и нажмите **Trigger DAG**.

DAG запускается `@daily` (не чаще раза в сутки) с `catchup=False`, `retries` и `retry_delay`. Каждая задача пишет логи.

## Ожидаемый результат

- `data/raw_products.csv`: сырые карточки товаров (~1300 строк, включая повторы)
- `data/clean_products.csv`: **440** уникальных товаров после очистки (минимум 200, иначе `clean()` падает с ошибкой)
- `data/cleaning_report.csv`: таблица «шаг очистки → сколько записей затронуто»
- `data/output.db`: SQLite-база с таблицей `products` (440 строк)

Повторный запуск не создаёт дублей: загрузка сделана через UPSERT по `product_id`. Новые товары добавляются, у существующих обновляются цена, скидка и рейтинг.

## Схема таблицы `products`

| Колонка | Тип | Ограничения | Описание |
|---|---|---|---|
| product_id | INTEGER | PRIMARY KEY | id товара из URL |
| name | TEXT | NOT NULL | название |
| name_lower | TEXT | NOT NULL | название в нижнем регистре |
| url | TEXT | NOT NULL, UNIQUE | ссылка на товар |
| price_kzt | REAL | NOT NULL, > 0 | цена в тенге (за шт или за кг) |
| sold_by | TEXT | NOT NULL, 'шт'/'кг' | единица продажи |
| rating | REAL | 0–5, может быть NULL | рейтинг (NULL, если оценок нет) |
| discount_percent | INTEGER | NOT NULL, 0–99 | скидка в % |
| label | TEXT | NOT NULL | метка («Премиум» / «Нет» …) |
| is_premium | INTEGER | NOT NULL, 0/1 | премиум-товар |
| scraped_at | TEXT | NOT NULL | дата и время сбора |

## Проверка базы

```bash
sqlite3 data/output.db < sql/queries.sql
```

Без консольного `sqlite3` можно открыть `data/output.db` в [DB Browser for SQLite](https://sqlitebrowser.org/) и выполнить запросы из `sql/queries.sql`.
