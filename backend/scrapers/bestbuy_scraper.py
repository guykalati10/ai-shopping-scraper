from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup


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
