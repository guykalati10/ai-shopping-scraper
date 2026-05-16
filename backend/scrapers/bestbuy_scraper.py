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
        )
    }

    # Temporary debug prints for learning and checking the scraper behavior.
    print(f"BestBuy search URL: {url}")

    # Send the HTTP request to BestBuy.
    try:
        response = requests.get(url, headers=headers, timeout=10)
    except requests.RequestException as error:
        print(f"BestBuy request failed: {error}")
        print("BestBuy products found: 0")
        return []

    print(f"BestBuy response status code: {response.status_code}")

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
