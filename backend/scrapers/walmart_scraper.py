import json
import os
import re
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from firecrawl import Firecrawl
from firecrawl.v2.types import Location, ScrapeOptions
from openai import OpenAI, OpenAIError
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


LAST_WALMART_LLM_ERROR = None


def get_walmart_llm_error():
    """Return the latest Walmart LLM error message for the API endpoint."""
    return LAST_WALMART_LLM_ERROR


def build_walmart_search_url(query: str):
    """Build a Walmart search URL from the user's query."""
    encoded_query = quote_plus(query)
    return f"https://www.walmart.com/search?q={encoded_query}"


def clean_text(element):
    """Return clean text from a BeautifulSoup element, or None if missing."""
    if not element:
        return None

    text = element.get_text(" ", strip=True)
    return text or None


def parse_walmart_rating_text(rating_text):
    """Convert Walmart rating text into a float when possible."""
    if rating_text is None:
        return None

    if isinstance(rating_text, (int, float)):
        rating = float(rating_text)
        if 0 <= rating <= 5:
            return rating
        return None

    text = str(rating_text)
    match = re.search(r"(\d+(?:\.\d+)?)\s+out of\s+5", text, re.IGNORECASE)
    if match:
        rating = float(match.group(1))
        if 0 <= rating <= 5:
            return rating

    match = re.search(r"\b\d+(?:\.\d+)?\b", text)
    if match:
        rating = float(match.group(0))
        if 0 <= rating <= 5:
            return rating

    return None


def parse_walmart_review_count_text(review_text):
    """Convert Walmart review count text into an integer when possible."""
    if review_text is None:
        return None

    if isinstance(review_text, int):
        return review_text

    if isinstance(review_text, float):
        return int(review_text)

    text = str(review_text).replace(",", "")
    match = re.search(r"(\d+)\s*(?:reviews?|ratings?)", text, re.IGNORECASE)
    if match:
        return int(match.group(1))

    match = re.search(r"\((\d+)\)", text)
    if match:
        return int(match.group(1))

    return None


def normalize_walmart_rating_and_reviews(rating_value, review_count_value):
    """Keep Walmart rating/review values in the correct fields."""
    rating = parse_walmart_rating_text(rating_value)
    review_count = parse_walmart_review_count_text(review_count_value)

    if rating is None and review_count is None and isinstance(rating_value, (int, float)):
        if rating_value > 5:
            review_count = int(rating_value)

    return rating, review_count


def normalize_walmart_product(product, method):
    """Make sure every Walmart product has the same final shape."""
    rating, review_count = normalize_walmart_rating_and_reviews(
        product.get("rating"),
        product.get("review_count"),
    )

    return {
        "website": "Walmart",
        "title": product.get("title"),
        "price": product.get("price"),
        "rating": rating,
        "review_count": review_count,
        "status": "Success",
        "method": method,
    }


def make_json_safe(value):
    """Convert SDK response objects into regular Python data for JSON files."""
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")

    if isinstance(value, dict):
        return {key: make_json_safe(item) for key, item in value.items()}

    if isinstance(value, list):
        return [make_json_safe(item) for item in value]

    return value


def is_valid_walmart_product_result(product: dict) -> bool:
    """Check whether one product has all fields required by the assignment."""
    if not isinstance(product, dict):
        return False

    return (
        bool(product.get("title"))
        and bool(product.get("price"))
        and product.get("rating") is not None
        and product.get("review_count") is not None
        and product.get("status") == "Success"
    )


def is_usable_walmart_firecrawl_result(product: dict) -> bool:
    """Allow partial Firecrawl results because it is the final fallback."""
    if not isinstance(product, dict):
        return False

    return (
        bool(product.get("title"))
        and bool(product.get("price"))
        and product.get("status") == "Success"
    )


def locator_text(locator):
    """Return text from the first matching Playwright locator, or None."""
    if locator.count() == 0:
        return None

    text = locator.first.inner_text().strip()
    return text or None


def extract_walmart_price_from_text(text):
    """Find a visible price string inside card text."""
    if not text:
        return None

    match = re.search(r"\$\d+(?:,\d{3})*(?:\.\d{2})?", text)
    if match:
        return match.group(0)

    return None


def extract_walmart_rating_from_text(text):
    """Find rating text inside a product card."""
    if not text:
        return None

    match = re.search(r"(\d+(?:\.\d+)?)\s+out of\s+5", text, re.IGNORECASE)
    if match:
        return parse_walmart_rating_text(match.group(0))

    return None


def extract_walmart_review_count_from_text(text):
    """Find review count text inside a product card."""
    if not text:
        return None

    match = re.search(r"(\d[\d,]*)\s*(?:reviews?|ratings?)", text, re.IGNORECASE)
    if match:
        return parse_walmart_review_count_text(match.group(0))

    return None


def scrape_walmart_basic(query: str, limit: int = 10):
    """Basic Walmart scraper using requests and BeautifulSoup only."""
    url = build_walmart_search_url(query)
    print(f"Walmart search URL: {url}")

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,*/*;q=0.8"
        ),
    }

    response = requests.get(url, headers=headers, timeout=(5, 30))
    print(f"Walmart response status code: {response.status_code}")

    if response.status_code != 200:
        print("Walmart did not return a successful response.")
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    product_cards = soup.select("[data-item-id], [data-testid='list-view']")
    print(f"Walmart product cards found: {len(product_cards)}")

    products = []
    for product_card in product_cards:
        title = None
        title_element = product_card.select_one(
            "[data-automation-id='product-title'], span[data-automation-id='product-title']"
        )
        if title_element:
            title = clean_text(title_element)

        card_text = clean_text(product_card)
        if not title and card_text:
            title = card_text.splitlines()[0].strip()

        if not title:
            continue

        product = normalize_walmart_product(
            {
                "title": title,
                "price": extract_walmart_price_from_text(card_text),
                "rating": extract_walmart_rating_from_text(card_text),
                "review_count": extract_walmart_review_count_from_text(card_text),
            },
            "Basic",
        )
        products.append(product)

        if len(products) >= limit:
            break

    print(f"Walmart products extracted: {len(products)}")

    return products


def scrape_walmart_browser(query: str, limit: int = 10):
    """Browser-based Walmart scraper using Playwright locators."""
    url = build_walmart_search_url(query)
    print(f"Walmart browser search URL: {url}")

    products = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            locale="en-US",
        )

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            print("Walmart browser page loaded")
            print(f"Walmart current URL: {page.url}")
            page.wait_for_timeout(5000)

            page.screenshot(path="walmart_browser_debug.png", full_page=True)
            with open("walmart_browser_debug.html", "w", encoding="utf-8") as html_file:
                html_file.write(page.content())

            product_cards = page.locator("[data-item-id]")
            product_card_count = product_cards.count()
            print(f"Walmart browser product cards found: {product_card_count}")

            for index in range(product_card_count):
                product_card = product_cards.nth(index)

                title = locator_text(
                    product_card.locator("[data-automation-id='product-title']")
                )
                card_text = product_card.inner_text()

                if not title:
                    lines = [line.strip() for line in card_text.splitlines() if line.strip()]
                    title = lines[0] if lines else None

                if not title:
                    continue

                price = extract_walmart_price_from_text(card_text)
                rating = extract_walmart_rating_from_text(card_text)
                review_count = extract_walmart_review_count_from_text(card_text)

                product = normalize_walmart_product(
                    {
                        "title": title,
                        "price": price,
                        "rating": rating,
                        "review_count": review_count,
                    },
                    "Browser",
                )
                products.append(product)

                if len(products) >= limit:
                    break
        except (PlaywrightTimeoutError, PlaywrightError) as error:
            print(f"Walmart browser scraper failed: {error}")
        finally:
            browser.close()

    print(f"Walmart browser products extracted: {len(products)}")

    return products


def scrape_walmart_llm(query: str, limit: int = 10):
    """Search Walmart and use an LLM to extract structured product data."""

    global LAST_WALMART_LLM_ERROR
    LAST_WALMART_LLM_ERROR = None

    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        LAST_WALMART_LLM_ERROR = "OPENAI_API_KEY is missing. Add it to your .env file."
        print(LAST_WALMART_LLM_ERROR)
        return []

    url = build_walmart_search_url(query)
    print(f"Walmart LLM search URL: {url}")

    visible_text = ""

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            locale="en-US",
        )

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            print("Walmart LLM browser page loaded")
            print(f"Walmart LLM current URL after initial load: {page.url}")
            page.wait_for_timeout(3000)

            visible_text = page.locator("body").inner_text()
        except PlaywrightTimeoutError as error:
            LAST_WALMART_LLM_ERROR = f"Walmart LLM browser timeout: {error}"
            print(LAST_WALMART_LLM_ERROR)
        finally:
            browser.close()

    if not visible_text:
        LAST_WALMART_LLM_ERROR = "Walmart LLM found no visible page text."
        print(LAST_WALMART_LLM_ERROR)
        return []

    limited_text = visible_text[:12000]

    prompt = f"""
Extract up to {limit} Walmart product results from the visible page text below.

Return ONLY valid JSON.

The JSON must be an object with this shape:
{{
  "products": [
    {{
      "title": "...",
      "price": "...",
      "rating": 4.8,
      "review_count": 225
    }}
  ]
}}

Each product object must have:
- title
- price
- rating
- review_count

Use null when a value is missing.

Visible page text:
{limited_text}
"""

    client = OpenAI(api_key=api_key)
    try:
        response = client.responses.create(
            model="gpt-5-mini",
            input=prompt,
            text={"format": {"type": "json_object"}},
        )
    except OpenAIError as error:
        LAST_WALMART_LLM_ERROR = f"Walmart OpenAI API request failed: {error}"
        print(LAST_WALMART_LLM_ERROR)
        return []
    except Exception as error:
        LAST_WALMART_LLM_ERROR = f"Walmart LLM request failed: {error}"
        print(LAST_WALMART_LLM_ERROR)
        return []

    try:
        llm_data = json.loads(response.output_text)
    except json.JSONDecodeError as error:
        LAST_WALMART_LLM_ERROR = f"Walmart LLM JSON parse failed: {error}"
        print(LAST_WALMART_LLM_ERROR)
        return []

    if isinstance(llm_data, dict) and "products" in llm_data:
        llm_products = llm_data["products"]
    elif isinstance(llm_data, list):
        llm_products = llm_data
    else:
        LAST_WALMART_LLM_ERROR = "Walmart LLM returned JSON, but not a product list."
        print(LAST_WALMART_LLM_ERROR)
        return []

    products = []
    for product in llm_products[:limit]:
        if isinstance(product, dict):
            products.append(normalize_walmart_product(product, "LLM"))

    print(f"Walmart LLM products found: {len(products)}")

    return products


def scrape_walmart_firecrawl(query: str, limit: int = 10):
    """Search Walmart and use Firecrawl to extract structured product data."""

    load_dotenv()

    api_key = os.getenv("FIRECRAWL_API_KEY")
    if not api_key or api_key == "your_firecrawl_api_key_here":
        print("FIRECRAWL_API_KEY is missing. Add it to your .env file.")
        return []

    url = build_walmart_search_url(query)
    print(f"Walmart Firecrawl search URL: {url}")

    app = Firecrawl(api_key=api_key)

    schema = {
        "type": "object",
        "properties": {
            "products": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": ["string", "null"]},
                        "price": {"type": ["string", "null"]},
                        "rating": {"type": ["number", "string", "null"]},
                        "review_count": {"type": ["integer", "string", "null"]},
                    },
                    "required": ["title", "price", "rating", "review_count"],
                },
            }
        },
        "required": ["products"],
    }

    prompt = f"""
Extract up to {limit} product results from this Walmart search page.
For each product, return title, price, rating, and review_count.
Use null when a field is missing.
"""

    try:
        response = app.extract(
            urls=[url],
            prompt=prompt,
            schema=schema,
            scrape_options=ScrapeOptions(
                only_main_content=True,
                wait_for=3000,
                location=Location(country="US", languages=["en-US"]),
            ),
            timeout=120000,
        )
    except Exception as error:
        print(f"Walmart Firecrawl extraction failed: {error}")
        return []

    raw_response = make_json_safe(response)

    with open("walmart_firecrawl_response.json", "w", encoding="utf-8") as json_file:
        json.dump(raw_response, json_file, indent=2)

    if not raw_response.get("success"):
        print(f"Walmart Firecrawl returned an unsuccessful response: {raw_response}")
        return []

    data = raw_response.get("data") or {}
    firecrawl_products = data.get("products")

    if not isinstance(firecrawl_products, list):
        print("Walmart Firecrawl response did not include a products list.")
        return []

    products = []
    for product in firecrawl_products[:limit]:
        if isinstance(product, dict) and product.get("title"):
            products.append(normalize_walmart_product(product, "Firecrawl"))

    print(f"Walmart Firecrawl products found: {len(products)}")

    return products


def scrape_walmart_pipeline(query: str, limit: int = 10):
    """Try all Walmart scraping methods from simplest to strongest."""

    scraping_methods = [
        ("Basic", scrape_walmart_basic),
        ("Browser", scrape_walmart_browser),
        ("LLM", scrape_walmart_llm),
        ("Firecrawl", scrape_walmart_firecrawl),
    ]

    for method_name, scraping_function in scraping_methods:
        print(f"Walmart pipeline trying method: {method_name}")

        try:
            products = scraping_function(query, limit=limit)
        except Exception as error:
            print(f"Walmart pipeline method {method_name} raised an error: {error}")
            continue

        if not products:
            print(f"Walmart pipeline method {method_name} returned no products.")
            continue

        valid_products = []
        for product in products:
            if method_name == "Firecrawl" and is_usable_walmart_firecrawl_result(product):
                valid_products.append(product)
            elif is_valid_walmart_product_result(product):
                valid_products.append(product)

        if valid_products:
            if method_name == "Firecrawl":
                print(
                    "Walmart pipeline method Firecrawl succeeded "
                    "with partial product data."
                )
                return valid_products

            print(f"Walmart pipeline method {method_name} succeeded.")
            return valid_products

        print(
            f"Walmart pipeline method {method_name} returned products, "
            "but important fields were missing or invalid."
        )

    print("Walmart pipeline failed across all methods.")

    return [
        {
            "website": "Walmart",
            "title": None,
            "price": None,
            "rating": None,
            "review_count": None,
            "status": "Failed",
            "method": "N/A",
        }
    ]
