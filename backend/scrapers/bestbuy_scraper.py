import json
import os
import re
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from firecrawl import Firecrawl
from firecrawl.v2.types import Location, ScrapeOptions
from openai import OpenAI
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


def extract_rating(rating_text):
    """Convert BestBuy rating text into a float, or None if it is missing."""
    if not rating_text:
        return None

    if isinstance(rating_text, (int, float)):
        return float(rating_text)

    match = re.search(r"Rating\s+(\d+(?:\.\d+)?)\s+out of 5", rating_text)
    if match:
        return float(match.group(1))

    match = re.search(r"\d+(?:\.\d+)?", str(rating_text))
    if match:
        return float(match.group(0))

    return None


def extract_review_count(review_text):
    """Convert BestBuy review text into an integer, or None if it is missing."""
    if not review_text:
        return None

    if isinstance(review_text, int):
        return review_text

    match = re.search(r"([\d,]+)\s+reviews", str(review_text))
    if match:
        return int(match.group(1).replace(",", ""))

    match = re.search(r"[\d,]+", str(review_text))
    if match:
        return int(match.group(0).replace(",", ""))

    return None


def normalize_llm_product(product):
    """Make sure every LLM product has the same final shape."""
    return {
        "website": "BestBuy.com",
        "title": product.get("title"),
        "price": product.get("price"),
        "rating": extract_rating(product.get("rating")),
        "review_count": extract_review_count(product.get("review_count")),
        "status": "Success",
        "method": "LLM",
    }


def normalize_firecrawl_product(product):
    """Make sure every Firecrawl product has the same final shape."""
    return {
        "website": "BestBuy.com",
        "title": product.get("title"),
        "price": product.get("price"),
        "rating": extract_rating(product.get("rating")),
        "review_count": extract_review_count(product.get("review_count")),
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


def is_valid_product_result(product: dict) -> bool:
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


def search_bestbuy(query: str):
    """Search BestBuy and return a simple list of product titles."""

    # Convert spaces and special characters into a safe URL query.
    encoded_query = quote_plus(query)
    url = f"https://www.bestbuy.com/site/searchpage.jsp?st={encoded_query}"

    # A User-Agent header makes the request look more like a normal browser visit.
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

    # Temporary debug prints for learning and checking the scraper behavior.
    print(f"BestBuy search URL: {url}")

    # Send the HTTP request to BestBuy. Try once, then retry one more time.
    response = None
    for attempt_number in range(1, 3):
        try:
            response = requests.get(url, headers=headers, timeout=(5, 30))
            break
        except requests.RequestException as error:
            print(f"Attempt {attempt_number} failed")
            print(f"BestBuy request error: {error}")

    if response is None:
        print("BestBuy products found: 0")
        return []

    print(f"BestBuy response status code: {response.status_code}")

    # If BestBuy does not return a successful page, stop before parsing.
    if response.status_code != 200:
        print(f"BestBuy returned status code {response.status_code}. No products parsed.")
        print("BestBuy products found: 0")
        return []

    # Parse the returned HTML so we can search it like a document.
    soup = BeautifulSoup(response.text, "html.parser")

    # BestBuy product titles commonly appear inside h4.sku-title links.
    title_elements = soup.select("h4.sku-title a")

    # Extract clean text from each title element.
    product_titles = []
    for title_element in title_elements:
        title = title_element.get_text(strip=True)
        if title:
            product_titles.append(title)

    print(f"BestBuy products found: {len(product_titles)}")

    return product_titles


def search_bestbuy_with_browser(query: str):
    """Search BestBuy with a real browser and return structured product data."""

    # Build the same BestBuy search URL used by the basic requests scraper.
    encoded_query = quote_plus(query)
    url = f"https://www.bestbuy.com/site/searchpage.jsp?st={encoded_query}"

    print(f"BestBuy browser search URL: {url}")

    products = []

    def country_page_is_visible(page):
        # This heading only appears on the BestBuy country selection page.
        return page.get_by_text("Choose a country", exact=False).count() > 0

    # Playwright opens a real Chromium browser, which can load rendered pages.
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
            # Open the search page and wait until the main page content loads.
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            print("BestBuy browser page loaded")
            print(f"BestBuy current URL after initial load: {page.url}")

            # BestBuy may first show a country selection page.
            # Try a few simple ways to click the actual United States option.
            if country_page_is_visible(page):
                print("BestBuy country selection found")

                country_click_strategies = [
                    (
                        "get_by_text",
                        lambda: page.get_by_text(
                            "United States", exact=True
                        ).first.click(),
                    ),
                    (
                        "anchor_filter",
                        lambda: page.locator("a").filter(
                            has_text="United States"
                        ).first.click(),
                    ),
                    (
                        "image_alt",
                        lambda: page.locator(
                            "img[alt*='United States']"
                        ).first.click(),
                    ),
                ]

                country_selection_worked = False
                for strategy_name, click_country in country_click_strategies:
                    try:
                        click_country()
                        page.wait_for_timeout(3000)
                        print(f"BestBuy current URL after country click: {page.url}")

                        # If this text is gone, the country selection click worked.
                        if not country_page_is_visible(page):
                            print(f"BestBuy country strategy succeeded: {strategy_name}")
                            country_selection_worked = True
                            break

                        print(f"BestBuy country strategy did not work: {strategy_name}")
                    except (PlaywrightError, PlaywrightTimeoutError) as error:
                        print(f"BestBuy country strategy failed: {strategy_name}")
                        print(f"BestBuy country strategy error: {error}")

                if not country_selection_worked:
                    # BestBuy can keep the visible link as "#".
                    # This URL tells BestBuy to skip the country splash page.
                    no_splash_url = f"{url}&intl=nosplash"
                    page.goto(no_splash_url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(3000)
                    print(f"BestBuy current URL after country fix: {page.url}")

                    if not country_page_is_visible(page):
                        print("BestBuy country strategy succeeded: intl_nosplash")
                        country_selection_worked = True

                if country_selection_worked:
                    # After selecting the country, go back to the original search URL.
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(3000)
                    page.screenshot(path="bestbuy_after_country_fix.png", full_page=True)
                    print(f"BestBuy current URL after second navigation: {page.url}")

            # Save debug files so we can inspect what the browser actually sees.
            page.screenshot(path="bestbuy_browser_debug.png", full_page=True)
            with open("bestbuy_browser_debug.html", "w", encoding="utf-8") as html_file:
                html_file.write(page.content())

            # Temporary discovery logs for the modern BestBuy page structure.
            print("First visible BestBuy link texts:")
            visible_link_texts = []
            for link in page.locator("a").all():
                link_text = link.inner_text().strip()
                if link_text:
                    visible_link_texts.append(link_text)

                if len(visible_link_texts) == 30:
                    break

            for link_text in visible_link_texts:
                print(link_text)

            print("First visible BestBuy heading texts:")
            visible_heading_texts = []
            for heading in page.locator("h1, h2, h3, h4").all():
                heading_text = heading.inner_text().strip()
                if heading_text:
                    visible_heading_texts.append(heading_text)

                if len(visible_heading_texts) == 30:
                    break

            for heading_text in visible_heading_texts:
                print(heading_text)

            # Modern BestBuy search results show product titles in heading tags.
            known_brands = (
                "Apple",
                "Samsung",
                "Lenovo",
                "HP",
                "Dell",
                "ASUS",
                "Acer",
                "Microsoft",
                "Sony",
                "LG",
            )

            filter_headings = {
                "Filters",
                "Get it fast",
                "Category",
                "Price",
                "Brand",
                "Color",
                "Customer Rating",
                "Screen Size",
                "Condition",
                "System Memory (RAM)",
                "Features",
                "Internal Storage Capacity",
                "Operating System",
                "Inputs Outputs",
                "Current Deals",
                "Processor Brand",
                "Works With",
                "Discount",
                "Charging Interface",
            }

            # A product card is the page section that contains one product's title,
            # price, rating, reviews, buttons, and other details.
            # Structured scraping is harder than scraping titles because price and
            # rating text may live in nearby sibling elements, not inside the title.

            # Collect headings and keep only the ones that look like product titles.
            for heading in page.locator("h1, h2, h3, h4").all():
                title = heading.inner_text().strip()

                if not title or title in filter_headings:
                    continue

                looks_like_product_title = title.startswith(known_brands) or " - " in title
                title_already_added = any(product["title"] == title for product in products)
                if not looks_like_product_title or title_already_added:
                    continue

                # Start with missing values. We fill in what we can find.
                product = {
                    "website": "BestBuy.com",
                    "title": title,
                    "price": None,
                    "rating": None,
                    "review_count": None,
                    "method": "Browser",
                    "status": "Success",
                }

                # Look for the closest result/card container around this heading.
                product_card = heading.locator(
                    "xpath=ancestor::*["
                    "contains(concat(' ', normalize-space(@class), ' '), ' sku-block-content ') "
                    "or contains(concat(' ', normalize-space(@class), ' '), ' sku-block ')"
                    "][1]"
                )

                if product_card.count() > 0:
                    card_text = product_card.first.inner_text()
                    rating_text = None
                    review_count_text = None

                    # Find the first visible price-looking line in the card.
                    for line in card_text.splitlines():
                        clean_line = line.strip()
                        if clean_line.startswith("$") or clean_line.startswith("from $"):
                            product["price"] = clean_line
                            break

                    # BestBuy ratings usually include this phrase.
                    for line in card_text.splitlines():
                        clean_line = line.strip()
                        if "Rating" in clean_line and "out of 5 stars" in clean_line:
                            rating_text = clean_line
                            break

                    # Review counts often appear as "(225 reviews)".
                    for line in card_text.splitlines():
                        clean_line = line.strip()
                        if "reviews" in clean_line and "(" in clean_line and ")" in clean_line:
                            review_count_text = clean_line
                            break

                    # Convert the rating and review count into cleaner Python values.
                    product["rating"] = extract_rating(rating_text)
                    product["review_count"] = extract_review_count(
                        review_count_text or rating_text
                    )

                products.append(product)

                if len(products) == 5:
                    break

            if products:
                print("BestBuy browser extracted structured products from headings")

            if not products:
                print("BestBuy browser found no product titles with the current selectors.")
        except PlaywrightTimeoutError as error:
            print(f"BestBuy browser timeout: {error}")
        finally:
            browser.close()

    print(f"BestBuy browser products found: {len(products)}")

    return products


def search_bestbuy_with_llm(query: str):
    """Search BestBuy and use an LLM to extract structured product data."""

    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("OPENAI_API_KEY is missing. Add it to your .env file.")
        return []

    # Build the same BestBuy search URL used by the other scrapers.
    encoded_query = quote_plus(query)
    url = f"https://www.bestbuy.com/site/searchpage.jsp?st={encoded_query}"

    print(f"BestBuy LLM search URL: {url}")

    visible_text = ""

    def country_page_is_visible(page):
        # This heading only appears on the BestBuy country selection page.
        return page.get_by_text("Choose a country", exact=False).count() > 0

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
            print("BestBuy LLM browser page loaded")
            print(f"BestBuy LLM current URL after initial load: {page.url}")

            # Reuse the same country bypass idea as the browser scraper.
            if country_page_is_visible(page):
                print("BestBuy LLM country selection found")

                country_click_strategies = [
                    (
                        "get_by_text",
                        lambda: page.get_by_text(
                            "United States", exact=True
                        ).first.click(),
                    ),
                    (
                        "anchor_filter",
                        lambda: page.locator("a").filter(
                            has_text="United States"
                        ).first.click(),
                    ),
                    (
                        "image_alt",
                        lambda: page.locator(
                            "img[alt*='United States']"
                        ).first.click(),
                    ),
                ]

                country_selection_worked = False
                for strategy_name, click_country in country_click_strategies:
                    try:
                        click_country()
                        page.wait_for_timeout(3000)

                        if not country_page_is_visible(page):
                            print(f"BestBuy LLM country strategy succeeded: {strategy_name}")
                            country_selection_worked = True
                            break

                        print(f"BestBuy LLM country strategy did not work: {strategy_name}")
                    except (PlaywrightError, PlaywrightTimeoutError) as error:
                        print(f"BestBuy LLM country strategy failed: {strategy_name}")
                        print(f"BestBuy LLM country strategy error: {error}")

                if not country_selection_worked:
                    no_splash_url = f"{url}&intl=nosplash"
                    page.goto(no_splash_url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(3000)

                    if not country_page_is_visible(page):
                        print("BestBuy LLM country strategy succeeded: intl_nosplash")
                        country_selection_worked = True

                if country_selection_worked:
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(3000)
                    print(f"BestBuy LLM current URL after second navigation: {page.url}")

            # LLM extraction can survive selector changes because it reads the
            # visible text a human would see, instead of depending on one CSS class.
            visible_text = page.locator("body").inner_text()
        except PlaywrightTimeoutError as error:
            print(f"BestBuy LLM browser timeout: {error}")
        finally:
            browser.close()

    if not visible_text:
        print("BestBuy LLM found no visible page text.")
        return []

    # Token limits matter because models can only read a limited amount of text
    # in one request. We keep the first part of the page so the prompt stays small.
    limited_text = visible_text[:12000]

    prompt = f"""
Extract up to 5 BestBuy product results from the visible page text below.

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
    response = client.responses.create(
        model="gpt-5-mini",
        input=prompt,
        text={"format": {"type": "json_object"}},
    )

    try:
        llm_data = json.loads(response.output_text)
    except json.JSONDecodeError as error:
        print(f"BestBuy LLM JSON parse failed: {error}")
        return []

    if isinstance(llm_data, dict) and "products" in llm_data:
        llm_products = llm_data["products"]
    elif isinstance(llm_data, list):
        llm_products = llm_data
    else:
        print("BestBuy LLM returned JSON, but not a product list.")
        return []

    products = []
    for product in llm_products[:5]:
        if isinstance(product, dict):
            products.append(normalize_llm_product(product))

    print(f"BestBuy LLM products found: {len(products)}")

    return products


def search_bestbuy_with_firecrawl(query: str):
    """Search BestBuy and use Firecrawl to extract structured product data."""

    load_dotenv()

    api_key = os.getenv("FIRECRAWL_API_KEY")
    if not api_key or api_key == "your_firecrawl_api_key_here":
        print("FIRECRAWL_API_KEY is missing. Add it to your .env file.")
        return []

    # Build the same BestBuy search URL used by the other scrapers.
    encoded_query = quote_plus(query)
    url = f"https://www.bestbuy.com/site/searchpage.jsp?st={encoded_query}"

    # BestBuy often shows a country splash page. This parameter asks BestBuy to
    # skip that page so Firecrawl can reach the actual search results.
    firecrawl_url = f"{url}&intl=nosplash"

    print(f"BestBuy Firecrawl search URL: {firecrawl_url}")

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
Extract up to 5 product results from this BestBuy search page.
For each product, return title, price, rating, and review_count.
Use null when a field is missing.
"""

    try:
        # Firecrawl differs from browser scraping because our machine does not
        # control Chromium directly. Firecrawl fetches the page remotely and
        # returns cleaned or structured data, which is useful for dynamic sites.
        response = app.extract(
            urls=[firecrawl_url],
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
        print(f"BestBuy Firecrawl extraction failed: {error}")
        return []

    raw_response = make_json_safe(response)

    with open("bestbuy_firecrawl_response.json", "w", encoding="utf-8") as json_file:
        json.dump(raw_response, json_file, indent=2)

    if not raw_response.get("success"):
        print(f"BestBuy Firecrawl returned an unsuccessful response: {raw_response}")
        return []

    data = raw_response.get("data") or {}
    firecrawl_products = data.get("products")

    if not isinstance(firecrawl_products, list):
        print("BestBuy Firecrawl response did not include a products list.")
        return []

    products = []
    for product in firecrawl_products[:5]:
        if isinstance(product, dict) and product.get("title"):
            products.append(normalize_firecrawl_product(product))

    print(f"BestBuy Firecrawl products found: {len(products)}")

    return products


def search_bestbuy_pipeline(query: str):
    """Try all BestBuy scraping methods from simplest to strongest."""

    # A fallback pipeline means we try one method first, and only move to the
    # next method if the current one fails or returns incomplete data.
    scraping_methods = [
        ("Basic", search_bestbuy),
        ("Browser", search_bestbuy_with_browser),
        ("LLM", search_bestbuy_with_llm),
        ("Firecrawl", search_bestbuy_with_firecrawl),
    ]

    for method_name, scraping_function in scraping_methods:
        print(f"BestBuy pipeline trying method: {method_name}")

        try:
            products = scraping_function(query)
        except Exception as error:
            # One website or scraper failure should not crash the whole system.
            # The pipeline can keep going and try the next available method.
            print(f"BestBuy pipeline method {method_name} raised an error: {error}")
            continue

        if not products:
            print(f"BestBuy pipeline method {method_name} returned no products.")
            continue

        valid_products = []
        for product in products:
            if is_valid_product_result(product):
                valid_products.append(product)

        if valid_products:
            print(f"BestBuy pipeline method {method_name} succeeded.")
            return valid_products

        # If important fields are missing, the result is not useful enough for
        # comparison, so we try the next method instead of returning bad data.
        print(
            f"BestBuy pipeline method {method_name} returned products, "
            "but important fields were missing or invalid."
        )

    print("BestBuy pipeline failed across all methods.")

    return [
        {
            "website": "BestBuy.com",
            "title": None,
            "price": None,
            "rating": None,
            "review_count": None,
            "status": "Failed",
            "method": "N/A",
        }
    ]
