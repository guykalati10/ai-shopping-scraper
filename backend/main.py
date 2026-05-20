import json
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel

from scrapers.bestbuy_scraper import (
    search_bestbuy,
    search_bestbuy_with_browser,
    search_bestbuy_with_firecrawl,
    search_bestbuy_with_llm,
    search_bestbuy_pipeline,
)
from scrapers.newegg_scraper import (
    get_newegg_llm_error,
    scrape_newegg_basic,
    scrape_newegg_browser,
    scrape_newegg_firecrawl,
    scrape_newegg_llm,
    search_newegg_pipeline,
)
from scrapers.walmart_scraper import (
    get_walmart_llm_error,
    scrape_walmart_basic,
    scrape_walmart_browser,
    scrape_walmart_firecrawl,
    scrape_walmart_llm,
    scrape_walmart_pipeline,
)


app = FastAPI(title="AI Shopping Scraper Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class GiftFinderRequest(BaseModel):
    age: str
    hobbies: str
    occasion: str
    budget: str
    notes: str = ""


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


@app.get("/test-bestbuy-browser")
def test_bestbuy_browser(q: str):
    # Temporary endpoint for testing the Playwright browser scraper.
    product_titles = search_bestbuy_with_browser(q)

    # FastAPI automatically converts this Python list to JSON.
    return product_titles


@app.get("/test-bestbuy-llm")
def test_bestbuy_llm(q: str):
    # Temporary endpoint for testing OpenAI-powered extraction.
    products = search_bestbuy_with_llm(q)

    # FastAPI automatically converts this Python list to JSON.
    return products


@app.get("/test-bestbuy-firecrawl")
def test_bestbuy_firecrawl(q: str):
    # Temporary endpoint for testing Firecrawl-powered extraction.
    products = search_bestbuy_with_firecrawl(q)

    # FastAPI automatically converts this Python list to JSON.
    return products


@app.get("/search-bestbuy")
def search_bestbuy_endpoint(q: str):
    # Main BestBuy search endpoint using the fallback pipeline.
    products = search_bestbuy_pipeline(q)

    # FastAPI automatically converts this Python list to JSON.
    return products


@app.get("/test-newegg")
def test_newegg(q: str):
    # Temporary endpoint for testing the basic Newegg scraper.
    try:
        products = scrape_newegg_basic(q)
    except Exception as error:
        print(f"Newegg basic scraper failed: {error}")
        products = []

    return {
        "query": q,
        "website": "Newegg",
        "method": "Basic",
        "count": len(products),
        "products": products,
    }


@app.get("/test-newegg-browser")
def test_newegg_browser(q: str):
    # Temporary endpoint for testing the Playwright Newegg scraper.
    try:
        products = scrape_newegg_browser(q)
    except Exception as error:
        print(f"Newegg browser endpoint failed: {error}")
        products = []

    return {
        "query": q,
        "website": "Newegg",
        "method": "Browser",
        "count": len(products),
        "products": products,
    }


@app.get("/test-newegg-llm")
def test_newegg_llm(q: str):
    # Temporary endpoint for testing OpenAI-powered Newegg extraction.
    try:
        products = scrape_newegg_llm(q)
    except Exception as error:
        print(f"Newegg LLM endpoint failed: {error}")
        return {
            "query": q,
            "website": "Newegg",
            "method": "LLM",
            "status": "error",
            "error": str(error),
            "count": 0,
            "products": [],
        }

    if not products:
        return {
            "query": q,
            "website": "Newegg",
            "method": "LLM",
            "status": "error",
            "error": get_newegg_llm_error() or "Newegg LLM extraction returned no products.",
            "count": 0,
            "products": [],
        }

    # FastAPI automatically converts this Python list to JSON.
    return products


@app.get("/test-newegg-firecrawl")
def test_newegg_firecrawl(q: str):
    # Temporary endpoint for testing Firecrawl-powered Newegg extraction.
    products = scrape_newegg_firecrawl(q)

    # FastAPI automatically converts this Python list to JSON.
    return products


@app.get("/search-newegg")
def search_newegg_endpoint(q: str):
    # Main Newegg search endpoint using the fallback pipeline.
    products = search_newegg_pipeline(q)

    # FastAPI automatically converts this Python list to JSON.
    return products


@app.get("/test-walmart")
def test_walmart(q: str):
    try:
        products = scrape_walmart_basic(q)
    except Exception as error:
        print(f"Walmart basic scraper failed: {error}")
        products = []

    return {
        "query": q,
        "website": "Walmart",
        "method": "Basic",
        "count": len(products),
        "products": products,
    }


@app.get("/test-walmart-browser")
def test_walmart_browser(q: str):
    try:
        products = scrape_walmart_browser(q)
    except Exception as error:
        print(f"Walmart browser endpoint failed: {error}")
        products = []

    return {
        "query": q,
        "website": "Walmart",
        "method": "Browser",
        "count": len(products),
        "products": products,
    }


@app.get("/test-walmart-llm")
def test_walmart_llm(q: str):
    try:
        products = scrape_walmart_llm(q)
    except Exception as error:
        print(f"Walmart LLM endpoint failed: {error}")
        return {
            "query": q,
            "website": "Walmart",
            "method": "LLM",
            "status": "error",
            "error": str(error),
            "count": 0,
            "products": [],
        }

    if not products:
        return {
            "query": q,
            "website": "Walmart",
            "method": "LLM",
            "status": "error",
            "error": get_walmart_llm_error() or "Walmart LLM extraction returned no products.",
            "count": 0,
            "products": [],
        }

    return products


@app.get("/test-walmart-firecrawl")
def test_walmart_firecrawl(q: str):
    products = scrape_walmart_firecrawl(q)
    return products


@app.get("/search-walmart")
def search_walmart_endpoint(q: str):
    products = scrape_walmart_pipeline(q)
    return products


@app.post("/gift-finder")
def gift_finder(request: GiftFinderRequest):
    # Gift Finder uses AI only to choose a search phrase. The actual shopping
    # results still come from the existing scraper pipelines.
    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return {
            "status": "error",
            "error": "OPENAI_API_KEY is missing. Add it to your backend .env file.",
            "product_query": None,
            "explanation": None,
            "count": 0,
            "products": [],
        }

    prompt = f"""
Choose one practical gift/product idea based on this user information.

Return ONLY valid JSON with this exact shape:
{{
  "product_query": "short product search phrase",
  "explanation": "short explanation for why this gift fits"
}}

Recipient age: {request.age}
Hobbies/interests: {request.hobbies}
Occasion: {request.occasion}
Budget: {request.budget}
Additional notes: {request.notes}
"""

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model="gpt-5-mini",
            input=prompt,
            text={"format": {"type": "json_object"}},
        )
        gift_data = json.loads(response.output_text)
    except Exception as error:
        print(f"Gift Finder OpenAI failed: {error}")
        return {
            "status": "error",
            "error": str(error),
            "product_query": None,
            "explanation": None,
            "count": 0,
            "products": [],
        }

    if not isinstance(gift_data, dict):
        return {
            "status": "error",
            "error": "OpenAI returned JSON, but it was not an object.",
            "product_query": None,
            "explanation": None,
            "count": 0,
            "products": [],
        }

    product_query = str(gift_data.get("product_query") or "").strip()
    explanation = str(gift_data.get("explanation") or "").strip()

    if not product_query:
        return {
            "status": "error",
            "error": "OpenAI did not return a product_query.",
            "product_query": None,
            "explanation": explanation or None,
            "count": 0,
            "products": [],
        }

    print(f"Gift Finder suggested product query: {product_query}")

    products = []

    # Reuse the existing fallback pipelines instead of duplicating scraping code.
    for website_name, search_function in [
        ("BestBuy", search_bestbuy_pipeline),
        ("Newegg", search_newegg_pipeline),
        ("Walmart", scrape_walmart_pipeline),
    ]:
        try:
            website_products = search_function(product_query)
            products.extend(website_products)
        except Exception as error:
            print(f"Gift Finder {website_name} search failed: {error}")
            products.append(
                {
                    "website": website_name,
                    "title": None,
                    "price": None,
                    "rating": None,
                    "review_count": None,
                    "status": "Failed",
                    "method": "N/A",
                }
            )

    return {
        "status": "success",
        "product_query": product_query,
        "explanation": explanation,
        "count": len(products),
        "products": products,
    }
