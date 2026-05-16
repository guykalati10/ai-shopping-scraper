# AI Shopping Scraper Backend

Initial FastAPI backend setup for AI Shopping Scraper.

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

## Run

Start the development server from inside the `backend` folder:

```powershell
uvicorn main:app --reload
```

The backend will be available at:

```text
http://127.0.0.1:8000
```

## Endpoints

- `GET /` returns a short running message.
- `GET /health` returns `{"status": "ok"}`.
- `GET /test-bestbuy?q=lenovo tablet` returns product titles from a BestBuy search page.

This is only a small BestBuy scraper prototype. Full scraping logic is not implemented yet.
