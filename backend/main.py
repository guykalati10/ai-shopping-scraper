from fastapi import FastAPI

from scrapers.bestbuy_scraper import search_bestbuy


app = FastAPI(title="AI Shopping Scraper Backend")


@app.get("/")
def read_root():
    return {"message": "AI Shopping Scraper backend is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/test-bestbuy")
def test_bestbuy(q: str):
    # Call the temporary BestBuy scraper prototype with the query from the URL.
    product_titles = search_bestbuy(q)

    # FastAPI automatically converts this Python list to JSON.
    return product_titles
