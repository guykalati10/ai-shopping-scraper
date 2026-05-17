import json
import os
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


LAST_NEWEGG_LLM_ERROR = None


def get_newegg_llm_error():
    """Return the latest Newegg LLM error message for the API endpoint."""
    return LAST_NEWEGG_LLM_ERROR


def build_newegg_search_url(query: str):
    """Build a Newegg search URL from the user's query."""
    encoded_query = quote_plus(query)
    return f"https://www.newegg.com/p/pl?d={encoded_query}"


def clean_text(element):
    """Return clean text from a BeautifulSoup element, or None if missing."""
    if not element:
        return None

    text = element.get_text(" ", strip=True)
    return text or None


def extract_newegg_price(product_card):
    """Extract the visible Newegg price from a product card."""
    price_element = product_card.select_one(".price-current")
    if not price_element:
        return None

    strong = clean_text(price_element.select_one("strong"))
    sup = clean_text(price_element.select_one("sup"))

    if strong and sup:
        return f"${strong}{sup}"

    return clean_text(price_element)


def extract_newegg_rating(product_card):
    """Extract a simple rating value from Newegg's rating title text."""
    rating_element = product_card.select_one(".item-rating")
    if not rating_element:
        return None

    rating_text = rating_element.get("title") or clean_text(rating_element)
    if not rating_text:
        return None

    # Newegg often stores ratings like "Rating + 4".
    for word in rating_text.replace("+", " ").split():
        if word.replace(".", "", 1).isdigit():
            return float(word)

    return None


def extract_newegg_review_count(product_card):
    """Extract review count text from Newegg's review link."""
    review_element = product_card.select_one(".item-rating-num")
    review_text = clean_text(review_element)
    if not review_text:
        return None

    digits = "".join(character for character in review_text if character.isdigit())
    if digits:
        return int(digits)

    return None


def parse_newegg_rating_text(rating_text):
    """Convert Newegg rating text into a float when possible."""
    if not rating_text:
        return None

    if isinstance(rating_text, (int, float)):
        rating = float(rating_text)
        if 0 <= rating <= 5:
            return rating
        return None

    text = str(rating_text).strip()

    # A parenthesized number like "(6)" is Newegg's review count, not rating.
    if text.startswith("(") and text.endswith(")"):
        return None

    for word in text.replace("+", " ").split():
        if word.replace(".", "", 1).isdigit():
            rating = float(word)
            if 0 <= rating <= 5:
                return rating

    return None


def parse_newegg_review_count_text(review_text):
    """Convert Newegg review count text into an integer when possible."""
    if not review_text:
        return None

    if isinstance(review_text, int):
        return review_text

    if isinstance(review_text, float):
        return int(review_text)

    digits = "".join(character for character in str(review_text) if character.isdigit())
    if digits:
        return int(digits)

    return None


def normalize_newegg_rating_and_reviews(rating_value, review_count_value):
    """Keep Newegg rating/review values from being confused with each other."""
    rating = parse_newegg_rating_text(rating_value)
    review_count = parse_newegg_review_count_text(review_count_value)

    # Firecrawl can sometimes place the review count in the rating field.
    # If that value is greater than 5, it cannot be a valid egg rating.
    if rating is None and review_count is None and isinstance(rating_value, (int, float)):
        if rating_value > 5:
            review_count = int(rating_value)

    return rating, review_count


def normalize_newegg_llm_product(product):
    """Make sure every Newegg LLM product has the same final shape."""
    rating, review_count = normalize_newegg_rating_and_reviews(
        product.get("rating"),
        product.get("review_count"),
    )

    return {
        "website": "Newegg",
        "title": product.get("title"),
        "price": product.get("price"),
        "rating": rating,
        "review_count": review_count,
        "status": "Success",
        "method": "LLM",
    }


def normalize_newegg_firecrawl_product(product):
    """Make sure every Newegg Firecrawl product has the same final shape."""
    rating, review_count = normalize_newegg_rating_and_reviews(
        product.get("rating"),
        product.get("review_count"),
    )

    return {
        "website": "Newegg",
        "title": product.get("title"),
        "price": product.get("price"),
        "rating": rating,
        "review_count": review_count,
        "status": "Success",
        "method": "Firecrawl",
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


def is_valid_newegg_product_result(product: dict) -> bool:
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


def locator_text(locator):
    """Return text from the first matching Playwright locator, or None."""
    if locator.count() == 0:
        return None

    text = locator.first.inner_text().strip()
    return text or None


def extract_newegg_browser_rating(product_card):
    """Extract rating from Newegg's egg/star visual data when available."""
    rating_locator = product_card.locator(".item-rating")
    if rating_locator.count() == 0:
        return None

    rating_element = rating_locator.first

    for attribute_name in ("title", "aria-label", "class"):
        attribute_value = rating_element.get_attribute(attribute_name)
        rating = parse_newegg_rating_text(attribute_value)
        if rating is not None:
            return rating

    return None


def scrape_newegg_basic(query: str, limit: int = 10):
    """Basic Newegg scraper using requests and BeautifulSoup only."""
    url = build_newegg_search_url(query)
    print(f"Newegg search URL: {url}")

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
    print(f"Newegg response status code: {response.status_code}")

    if response.status_code != 200:
        print("Newegg did not return a successful response.")
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    product_cards = soup.select(".item-cell")
    print(f"Newegg product cards found: {len(product_cards)}")

    products = []
    for product_card in product_cards:
        title = clean_text(product_card.select_one(".item-title"))

        if not title:
            continue

        product = {
            "website": "Newegg",
            "title": title,
            "price": extract_newegg_price(product_card),
            "rating": extract_newegg_rating(product_card),
            "review_count": extract_newegg_review_count(product_card),
            "status": "ok",
            "method": "Basic",
        }
        products.append(product)

        if len(products) >= limit:
            break

    print(f"Newegg products extracted: {len(products)}")

    return products


def scrape_newegg_browser(query: str, limit: int = 10):
    """Browser-based Newegg scraper using Playwright locators."""
    url = build_newegg_search_url(query)
    print(f"Newegg browser search URL: {url}")

    products = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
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
            print("Newegg browser page loaded")
            print(f"Newegg current URL: {page.url}")

            page.wait_for_timeout(10000)

            print(f"Newegg page title: {page.title()}")
            body_text = page.locator("body").inner_text(timeout=5000)
            print(body_text[:1000])

            page.screenshot(path="newegg_browser_debug.png", full_page=True)
            with open("newegg_browser_debug.html", "w", encoding="utf-8") as html_file:
                html_file.write(page.content())

            product_cards = page.locator(".item-cell")
            product_card_count = product_cards.count()
            print(f"Newegg browser product cards found: {product_card_count}")

            for index in range(product_card_count):
                product_card = product_cards.nth(index)

                title = locator_text(product_card.locator(".item-title"))
                if not title:
                    continue

                price = locator_text(product_card.locator(".price-current"))

                review_count_text = locator_text(product_card.locator(".item-rating-num"))

                product = {
                    "website": "Newegg",
                    "title": title,
                    "price": price,
                    "rating": extract_newegg_browser_rating(product_card),
                    "review_count": parse_newegg_review_count_text(review_count_text),
                    "status": "Success",
                    "method": "Browser",
                }
                products.append(product)

                if len(products) >= limit:
                    break
        except (PlaywrightTimeoutError, PlaywrightError) as error:
            print(f"Newegg browser scraper failed: {error}")
        finally:
            browser.close()

    print(f"Newegg browser products extracted: {len(products)}")

    return products


def scrape_newegg_llm(query: str):
    """Search Newegg and use an LLM to extract structured product data."""

    global LAST_NEWEGG_LLM_ERROR
    LAST_NEWEGG_LLM_ERROR = None

    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        LAST_NEWEGG_LLM_ERROR = "OPENAI_API_KEY is missing. Add it to your .env file."
        print(LAST_NEWEGG_LLM_ERROR)
        return []

    url = build_newegg_search_url(query)
    print(f"Newegg LLM search URL: {url}")

    visible_text = ""

    # Playwright gives the LLM rendered text instead of raw HTML.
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
            print("Newegg LLM browser page loaded")
            print(f"Newegg LLM current URL after initial load: {page.url}")
            page.wait_for_timeout(3000)

            # LLM extraction can survive selector changes because it reads the
            # visible text a human would see, instead of depending on one CSS class.
            visible_text = page.locator("body").inner_text()
        except PlaywrightTimeoutError as error:
            LAST_NEWEGG_LLM_ERROR = f"Newegg LLM browser timeout: {error}"
            print(LAST_NEWEGG_LLM_ERROR)
        finally:
            browser.close()

    if not visible_text:
        LAST_NEWEGG_LLM_ERROR = "Newegg LLM found no visible page text."
        print(LAST_NEWEGG_LLM_ERROR)
        return []

    # Token limits matter because models can only read a limited amount of text
    # in one request. We keep the first part of the page so the prompt stays small.
    limited_text = visible_text[:12000]

    prompt = f"""
Extract up to 5 Newegg product results from the visible page text below.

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

    # AI extraction is flexible, but less deterministic than selectors because
    # the model interprets text instead of following exact page rules.
    client = OpenAI(api_key=api_key)
    try:
        response = client.responses.create(
            model="gpt-5-mini",
            input=prompt,
            text={"format": {"type": "json_object"}},
        )
    except OpenAIError as error:
        LAST_NEWEGG_LLM_ERROR = f"Newegg OpenAI API request failed: {error}"
        print(LAST_NEWEGG_LLM_ERROR)
        return []
    except Exception as error:
        LAST_NEWEGG_LLM_ERROR = f"Newegg LLM request failed: {error}"
        print(LAST_NEWEGG_LLM_ERROR)
        return []

    try:
        llm_data = json.loads(response.output_text)
    except json.JSONDecodeError as error:
        LAST_NEWEGG_LLM_ERROR = f"Newegg LLM JSON parse failed: {error}"
        print(LAST_NEWEGG_LLM_ERROR)
        return []

    if isinstance(llm_data, dict) and "products" in llm_data:
        llm_products = llm_data["products"]
    elif isinstance(llm_data, list):
        llm_products = llm_data
    else:
        LAST_NEWEGG_LLM_ERROR = "Newegg LLM returned JSON, but not a product list."
        print(LAST_NEWEGG_LLM_ERROR)
        return []

    products = []
    for product in llm_products[:5]:
        if isinstance(product, dict):
            products.append(normalize_newegg_llm_product(product))

    print(f"Newegg LLM products found: {len(products)}")

    return products


def scrape_newegg_firecrawl(query: str):
    """Search Newegg and use Firecrawl to extract structured product data."""

    load_dotenv()

    api_key = os.getenv("FIRECRAWL_API_KEY")
    if not api_key or api_key == "your_firecrawl_api_key_here":
        print("FIRECRAWL_API_KEY is missing. Add it to your .env file.")
        return []

    url = build_newegg_search_url(query)

    print(f"Newegg Firecrawl search URL: {url}")

    # Firecrawl is a scraping API that fetches modern websites for us and can
    # run its own AI extraction so our code does not need page-specific selectors.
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

    prompt = """
Extract up to 5 product results from this Newegg search page.
For each product, return title, price, rating, and review_count.
Use null when a field is missing.
"""

    try:
        # Firecrawl differs from browser scraping because our machine does not
        # control Chromium directly. Firecrawl fetches the page remotely and
        # returns cleaned or structured data, which is useful for dynamic sites.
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
        print(f"Newegg Firecrawl extraction failed: {error}")
        return []

    raw_response = make_json_safe(response)

    with open("newegg_firecrawl_response.json", "w", encoding="utf-8") as json_file:
        json.dump(raw_response, json_file, indent=2)

    if not raw_response.get("success"):
        print(f"Newegg Firecrawl returned an unsuccessful response: {raw_response}")
        return []

    data = raw_response.get("data") or {}
    firecrawl_products = data.get("products")

    if not isinstance(firecrawl_products, list):
        print("Newegg Firecrawl response did not include a products list.")
        return []

    products = []
    for product in firecrawl_products[:5]:
        if isinstance(product, dict) and product.get("title"):
            products.append(normalize_newegg_firecrawl_product(product))

    print(f"Newegg Firecrawl products found: {len(products)}")

    return products


def search_newegg_pipeline(query: str):
    """Try all Newegg scraping methods from simplest to strongest."""

    # A fallback pipeline means we try one method first, and only move to the
    # next method if the current one fails or returns incomplete data.
    scraping_methods = [
        ("Basic", scrape_newegg_basic),
        ("Browser", scrape_newegg_browser),
        ("LLM", scrape_newegg_llm),
        ("Firecrawl", scrape_newegg_firecrawl),
    ]

    for method_name, scraping_function in scraping_methods:
        print(f"Newegg pipeline trying method: {method_name}")

        try:
            products = scraping_function(query)
        except Exception as error:
            # One website or scraper failure should not crash the whole system.
            # The pipeline can keep going and try the next available method.
            print(f"Newegg pipeline method {method_name} raised an error: {error}")
            continue

        if not products:
            print(f"Newegg pipeline method {method_name} returned no products.")
            continue

        valid_products = []
        for product in products:
            if is_valid_newegg_product_result(product):
                valid_products.append(product)

        if valid_products:
            print(f"Newegg pipeline method {method_name} succeeded.")
            return valid_products

        # If important fields are missing, the result is not useful enough for
        # comparison, so we try the next method instead of returning bad data.
        print(
            f"Newegg pipeline method {method_name} returned products, "
            "but important fields were missing or invalid."
        )

    print("Newegg pipeline failed across all methods.")

    return [
        {
            "website": "Newegg",
            "title": None,
            "price": None,
            "rating": None,
            "review_count": None,
            "status": "Failed",
            "method": "N/A",
        }
    ]
