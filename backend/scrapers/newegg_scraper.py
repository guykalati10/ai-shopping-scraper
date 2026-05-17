from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup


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
