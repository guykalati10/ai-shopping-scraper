# AI Shopping Scraper Backend

FastAPI backend for the AI Shopping Scraper project. The backend provides product search endpoints, multiple scraping methods, fallback pipelines, and an AI-powered Gift Finder.

This project was built for the "Idea to App" university course.

## Tech Stack

- Python
- FastAPI
- Uvicorn
- Requests
- BeautifulSoup
- Playwright
- OpenAI API
- Firecrawl
- python-dotenv

## Supported Websites

- BestBuy
- Newegg
- Walmart

## Setup

From the `backend` folder, create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Install Playwright browser dependencies:

```powershell
playwright install
```

## Environment Variables

Create a `.env` file inside the `backend` folder:

```env
OPENAI_API_KEY=your_openai_api_key_here
FIRECRAWL_API_KEY=your_firecrawl_api_key_here
```

Environment variables:

- `OPENAI_API_KEY`: used for LLM product extraction and AI Gift Finder
- `FIRECRAWL_API_KEY`: used for Firecrawl extraction

## Run

Start the backend from inside the `backend` folder:

```powershell
uvicorn main:app --reload
```

Backend URL:

```text
http://127.0.0.1:8000
```

Interactive API docs:

```text
http://127.0.0.1:8000/docs
```

## Scraping Methods

Each supported website can use several scraping layers:

1. Basic scraping with `requests` and BeautifulSoup
2. Browser scraping with Playwright
3. LLM extraction with OpenAI
4. Firecrawl extraction

## Fallback Pipeline

The main search endpoints use this fallback order:

```text
Basic -> Browser -> LLM -> Firecrawl
```

The backend tries the next method when a scraper fails, is blocked, returns no products, or returns incomplete/invalid product data. This makes the system more resilient because modern shopping websites can change structure, block requests, or load data dynamically.

## Standard Product Schema

Product results use this format:

```json
{
  "website": "BestBuy.com",
  "title": "Product title",
  "price": "$199.99",
  "rating": 4.7,
  "review_count": 1234,
  "status": "Success",
  "method": "Browser"
}
```

## API Endpoints

General:

- `GET /`
- `GET /health`

Main search endpoints:

- `GET /search-bestbuy?q=ipad`
- `GET /search-newegg?q=ipad`
- `GET /search-walmart?q=ipad`

BestBuy test endpoints:

- `GET /test-bestbuy?q=ipad`
- `GET /test-bestbuy-browser?q=ipad`
- `GET /test-bestbuy-llm?q=ipad`
- `GET /test-bestbuy-firecrawl?q=ipad`

Newegg test endpoints:

- `GET /test-newegg?q=ipad`
- `GET /test-newegg-browser?q=ipad`
- `GET /test-newegg-llm?q=ipad`
- `GET /test-newegg-firecrawl?q=ipad`

Walmart test endpoints:

- `GET /test-walmart?q=ipad`
- `GET /test-walmart-browser?q=ipad`
- `GET /test-walmart-llm?q=ipad`
- `GET /test-walmart-firecrawl?q=ipad`

Gift Finder:

- `POST /gift-finder`

Example request body:

```json
{
  "age": "16",
  "hobbies": "gaming and music",
  "occasion": "birthday",
  "budget": "under $100",
  "notes": "prefers wireless devices"
}
```

Example response shape:

```json
{
  "status": "success",
  "product_query": "wireless gaming headset",
  "explanation": "A wireless gaming headset fits the recipient's interests...",
  "count": 3,
  "products": []
}
```

## Project Structure

```text
backend/
  main.py
  requirements.txt
  README.md
  scrapers/
    bestbuy_scraper.py
    newegg_scraper.py
    walmart_scraper.py
```

## Screenshots

Add backend/API screenshots here:

- FastAPI docs page
- Example `/search-bestbuy` response
- Example `/gift-finder` response
