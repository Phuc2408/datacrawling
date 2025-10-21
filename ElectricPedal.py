import json
import time
import random
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.edge.service import Service
from bs4 import BeautifulSoup

# --- CONFIGURATION ---
BASE_URL = "https://www.sweelee.com.vn"
COLLECTION_PATH = "/en/collections/electric-guitar-pedals"
PAGES_TO_SCRAPE = 14
CHUNK_SIZE = 20
OUTPUT_FILE = 'sweelee_electric_pedal_products_data.jsonl'

# Định nghĩa các giá trị cố định cho các trường mới
FIXED_CATEGORY = "Pedals"
FIXED_COLLECTION = "Electric Pedals"
BRANDS = [
    "electro-harmonix", "boss", "tc electronic",
    "walrus audio", "mxr", "jim dunlop",
    "fender", "strymon", "jhs",
    "digitech", "keeley", "behringer",
    "hotone", "ibanez", "teisco",
    "eventide", "lehle", "meris",
    "neunaber", "ernie ball", "marshall",
    "pigtronix", "ik multimedia", "positive grid",
    "headrush", "prs", "ross", 
    "supro", "fishman", "neural", 
    "tc-helicon", "victory", "d'addario", 
    "lr baggs"
]


def initialize_driver():
    """Initializes and returns an instance of the Edge WebDriver."""
    print("🚀 Initializing new browser session...")
    options = webdriver.EdgeOptions()
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('log-level=3')
    options.add_argument('--disable-gpu')
    options.add_argument(
        'user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/91.0.4472.124 Safari/537.36 Edg/91.0.864.59'
    )

    try:
        service = Service(executable_path="./msedgedriver.exe")
        driver = webdriver.Edge(service=service, options=options)
        driver.set_page_load_timeout(90)
        print("✅ Browser is ready.")
        return driver
    except Exception as e:
        print(f"❌ Error initializing Edge WebDriver: {e}")
        return None


def extract_brand(product_name, brands_list):
    """Trích xuất tên thương hiệu từ tên sản phẩm."""
    if not product_name:
        return "N/A"

    lower_name = product_name.lower()
    for brand in brands_list:
        if brand in lower_name:
            return brand.title()
    return "N/A"


# --- MAIN PROGRAM ---
if __name__ == "__main__":
    # Clear old file on start
    try:
        open(OUTPUT_FILE, 'w').close()
        print(f"Cleared old content from '{OUTPUT_FILE}'.")
    except Exception:
        pass

    # --- PHASE 1: COLLECT ALL PRODUCT LINKS ---
    product_urls = []
    print("--- PHASE 1: COLLECTING ALL PRODUCT LINKS ---")
    driver_for_links = initialize_driver()
    if driver_for_links:
        try:
            for page in range(1, PAGES_TO_SCRAPE + 1):
                list_page_url = f"{BASE_URL}{COLLECTION_PATH}?page={page}"
                print(f"\n📄 Processing page {page}: {list_page_url}")
                driver_for_links.get(list_page_url)

                product_selector_css = "li.ais-Hits-item a"
                TIMEOUT_ELEMENT_LOCATOR = 60
                print(f"   -> Waiting for product elements (Max {TIMEOUT_ELEMENT_LOCATOR}s)...")

                WebDriverWait(driver_for_links, TIMEOUT_ELEMENT_LOCATOR).until(
                    EC.visibility_of_element_located((By.CSS_SELECTOR, product_selector_css))
                )

                soup = BeautifulSoup(driver_for_links.page_source, 'html.parser')
                product_cards = soup.select(product_selector_css)
                found_on_page = 0

                for card in product_cards:
                    relative_link = card.get('href')
                    if relative_link and '/products/' in relative_link:
                        if relative_link.startswith('/'):
                            full_url = BASE_URL + relative_link
                        else:
                            full_url = relative_link
                        if full_url not in product_urls:
                            product_urls.append(full_url)
                            found_on_page += 1

                print(f"   -> Found {found_on_page} new product links.")

                if found_on_page == 0 and page > 1:
                    print("   -> Found 0 links on this page, stopping (Assumption: last page).")
                    break

                time.sleep(random.uniform(3, 5))

        except Exception as e:
            print(f"❌ An error occurred while fetching product links: {e}")
        finally:
            driver_for_links.quit()
            print("\n✅ Closed the link-gathering browser.")

    print(f"\n>>> ✅ Collected a total of {len(product_urls)} product links.\n")

    # --- PHASE 2: FETCHING PRODUCT DETAILS ---
    total_products_saved = 0
    print("--- PHASE 2: FETCHING PRODUCT DETAILS ---")

    if product_urls:
        for i in range(0, len(product_urls), CHUNK_SIZE):
            chunk = product_urls[i:i + CHUNK_SIZE]
            driver = initialize_driver()
            if not driver:
                print("Could not initialize driver, skipping this chunk.")
                continue

            print(f"\n--- Starting to process chunk {i//CHUNK_SIZE + 1} ({len(chunk)} products) ---")

            for product_url in chunk:
                print(f"🔎 Fetching details: {product_url}")

                try:
                    driver.get(product_url)
                    detail_soup = BeautifulSoup(driver.page_source, 'html.parser')

                    name = detail_soup.select_one('h1.product-title')
                    name = name.text.strip() if name else "N/A"

                    price_tag = detail_soup.select_one('span.product-price__amount')
                    price = price_tag.text.strip() if price_tag else "Contact for price"

                    desc_tag = detail_soup.select_one('div.product-description-container')
                    description = desc_tag.get_text(separator='\n', strip=True) if desc_tag else ""

                    image_links = []
                    for item in detail_soup.select('ul.product-gallery__thumbnails li'):
                        img_src = item.get('data-src')
                        if img_src:
                            if img_src.startswith('//'):
                                img_src = 'https:' + img_src
                            if img_src not in image_links:
                                image_links.append(img_src)

                    # Specifications
                    specifications = {}
                    try:
                        TIMEOUT_SPEC_LOCATOR = 20
                        spec_table_selector = 'div#product-specifications table'
                        WebDriverWait(driver, TIMEOUT_SPEC_LOCATOR).until(
                            EC.presence_of_element_located((By.CSS_SELECTOR, spec_table_selector))
                        )
                        spec_table = detail_soup.select_one(spec_table_selector)
                        if spec_table:
                            for row in spec_table.select('tr'):
                                cells = row.select('td')
                                if len(cells) == 2:
                                    key = cells[0].get_text(strip=True)
                                    value = cells[1].get_text(strip=True)
                                    if key:
                                        specifications[key] = value
                    except Exception:
                        print("   -> ⚠️ Warning: Specifications table not found for this product.")
                        pass

                    brand = extract_brand(name, BRANDS)

                    product_data = {
                        'Category': FIXED_CATEGORY,
                        'Collection': FIXED_COLLECTION,
                        'Brand': brand,
                        'Product Name': name,
                        'Price': price,
                        'Description': description,
                        'Specifications': specifications,
                        'Images': image_links
                    }

                    # Save immediately
                    with open(OUTPUT_FILE, 'a', encoding='utf-8') as f:
                        json.dump(product_data, f, ensure_ascii=False)
                        f.write('\n')

                    total_products_saved += 1
                    print("   -> ✅ Successfully fetched and saved information.")
                    time.sleep(random.uniform(3, 7))

                except Exception as e:
                    print(f"   -> ❌ CRITICAL Error for {product_url}: {e}")
                    continue

            driver.quit()
            print(f"✅ Closed browser for chunk {i//CHUNK_SIZE + 1}.")

    # --- PHASE 3: FINAL REPORT ---
    print(f"\n>>> 🎉 Complete! Processed and saved {total_products_saved} products to '{OUTPUT_FILE}'")

