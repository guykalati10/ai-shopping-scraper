# AI Shopping Scraper

AI Shopping Scraper is a full-stack product search and comparison project built for the "Idea to App" university course.

The application lets users search for a product across multiple shopping websites and compare results in one table. It also includes an AI Gift Finder that suggests a gift idea from user-provided recipient details, then searches the supported stores for matching products.

## Features

- Product search across BestBuy, Newegg, and Walmart
- Standardized product comparison table
- Multiple scraping methods per website
- Fallback scraping pipeline
- OpenAI-powered product extraction
- Firecrawl-powered extraction
- AI Gift Finder
- Clean Next.js frontend
- FastAPI backend with documented endpoints

## Tech Stack

Frontend:

- Next.js
- React

Backend:

- FastAPI
- Python
- Requests
- BeautifulSoup
- Playwright
- OpenAI API
- Firecrawl

## Supported Websites

- BestBuy
- Newegg
- Walmart

## Scraping Methods

The backend includes these scraping methods:

1. Basic scraping
2. Browser scraping
3. LLM extraction
4. Firecrawl extraction

## Fallback Pipeline

The main search endpoints use this order:

```text
Basic -> Browser -> LLM -> Firecrawl
```

The system tries the next method when the current method fails, is blocked, returns no products, or returns incomplete product data. This improves reliability because shopping websites often use dynamic rendering, anti-bot protection, and changing HTML structures.

## AI Gift Finder

Gift Finder adds an AI-assisted shopping flow:

1. The user enters recipient details:
   - Age
   - Hobbies/interests
   - Occasion
   - Budget
   - Additional notes
2. The backend sends the details to OpenAI.
3. OpenAI returns a structured gift idea:

```json
{
  "product_query": "wireless gaming headset",
  "explanation": "A wireless gaming headset is a good gift because..."
}
```

4. The backend searches BestBuy, Newegg, and Walmart using the generated product query.
5. The frontend displays the suggestion and matching products in the same comparison table.

## Project Structure

```text
ai-shopping-scraper/
  README.md
  backend/
    main.py
    requirements.txt
    README.md
    scrapers/
      bestbuy_scraper.py
      newegg_scraper.py
      walmart_scraper.py
  frontend/
    README.md
    package.json
    app/
      page.jsx
      globals.css
    public/
      logo.svg
```

## Backend Setup

Open a terminal in the `backend` folder:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install
```

Create a `.env` file in `backend/`:

```env
OPENAI_API_KEY=your_openai_api_key_here
FIRECRAWL_API_KEY=your_firecrawl_api_key_here
```

Run the backend:

```powershell
uvicorn main:app --reload
```

Backend URL:

```text
http://127.0.0.1:8000
```

API docs:

```text
http://127.0.0.1:8000/docs
```

## Frontend Setup

Open another terminal in the `frontend` folder:

```powershell
cd frontend
npm install
npm run dev
```

Frontend URL:

```text
http://localhost:3000
```

## Environment Variables

Backend environment variables:

- `OPENAI_API_KEY`: required for LLM extraction and Gift Finder
- `FIRECRAWL_API_KEY`: required for Firecrawl extraction

These should be placed in:

```text
backend/.env
```

## API Endpoints

General:

- `GET /`
- `GET /health`

Main product search:

- `GET /search-bestbuy?q=ipad`
- `GET /search-newegg?q=ipad`
- `GET /search-walmart?q=ipad`

Gift Finder:

- `POST /gift-finder`

Example Gift Finder request:

```json
{
  "age": "16",
  "hobbies": "gaming and music",
  "occasion": "birthday",
  "budget": "under $100",
  "notes": "prefers wireless devices"
}
```

Test/debug endpoints are also available for individual scraping methods:

- `GET /test-bestbuy?q=ipad`
- `GET /test-bestbuy-browser?q=ipad`
- `GET /test-bestbuy-llm?q=ipad`
- `GET /test-bestbuy-firecrawl?q=ipad`
- `GET /test-newegg?q=ipad`
- `GET /test-newegg-browser?q=ipad`
- `GET /test-newegg-llm?q=ipad`
- `GET /test-newegg-firecrawl?q=ipad`
- `GET /test-walmart?q=ipad`
- `GET /test-walmart-browser?q=ipad`
- `GET /test-walmart-llm?q=ipad`
- `GET /test-walmart-firecrawl?q=ipad`

## Product Result Format

All product results are normalized into this schema:

```json
{
  "website": "Walmart",
  "title": "Product title",
  "price": "$49.99",
  "rating": 4.5,
  "review_count": 120,
  "status": "Success",
  "method": "Firecrawl"
}
```

## Screenshots

Add screenshots here:

### Product Finder

Placeholder for Product Finder screenshot.

### Gift Finder

Placeholder for Gift Finder screenshot.

### Results Table

Placeholder for comparison table screenshot.

## Notes

Some websites may block basic HTTP requests or show anti-bot pages. The fallback pipeline is designed to continue trying stronger methods instead of failing immediately.
