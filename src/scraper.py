import os
import time
import logging

import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

log = logging.getLogger(__name__)

site_url = "https://arbuz.kz/ru/almaty/catalog/cat/225166-konditerskie_izdeliya#/"
project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
raw_file = os.path.join(project_dir, "data", "raw_products.csv")


def get_text(card, css):
    elements = card.find_elements(By.CSS_SELECTOR, css)
    if len(elements) == 0:
        return None
    return elements[0].get_attribute("textContent")

def get_all_text(card, css):
    elements = card.find_elements(By.CSS_SELECTOR, css)
    if len(elements) == 0:
        return None
    texts = []
    for element in elements:
        texts.append(element.get_attribute("textContent").strip())
    return ", ".join(texts)


def scrape():
    options = Options()
    options.add_argument("--headless=new")
    driver = webdriver.Chrome(options=options)
    log.info("Open page: %s", site_url)
    driver.get(site_url)

    WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.CSS_SELECTOR, "article.product-card")))
    time.sleep(2)

    clicks = 0
    while True:
        buttons = driver.find_elements(By.CSS_SELECTOR, ".arbuz-pagination-show-more")
        if len(buttons) == 0:
            log.info("Button 'Показать еще' is gone, all products are loaded")
            break
        if clicks >= 10:
            log.info("Stop clicking after 10 clicks, enough products are loaded")
            break
        cards_before = len(driver.find_elements(By.CSS_SELECTOR, "article.product-card"))
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", buttons[0])
        driver.execute_script("arguments[0].click();", buttons[0])
        clicks = clicks + 1
        for i in range(15):
            time.sleep(1)
            cards_now = len(driver.find_elements(By.CSS_SELECTOR, "article.product-card"))
            if cards_now > cards_before:
                break
        log.info("Click %d: cards on page = %d", clicks, cards_now)
    cards = driver.find_elements(By.CSS_SELECTOR, "article.product-card")
    log.info("Total cards found: %d", len(cards))

    rows = []
    for card in cards:
        row = {}
        row["name"] = get_text(card, ".product-card__title")
        link = card.find_elements(By.CSS_SELECTOR, "a.product-card__title")
        if len(link) > 0:
            row["url"] = link[0].get_attribute("href")
        else:
            row["url"] = None
        row["rating"] = get_text(card, ".mini-rating span")
        row["price"] = get_text(card, ".quantity-price-wrapper > .price--wrapper:not(.product-card-old-price)")
        row["label"] = get_all_text(card, ".product-card__labels-item")
        rows.append(row)
    driver.quit()

    df = pd.DataFrame(rows)
    df["scraped_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(os.path.join(project_dir, "data"), exist_ok=True)
    df.to_csv(raw_file, index=False)
    log.info("Saved %d raw rows to %s", len(df), raw_file)
    return raw_file


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    scrape()


