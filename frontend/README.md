# AI Shopping Scraper Frontend

Next.js frontend for the AI Shopping Scraper full-stack project. The interface lets users search for products across BestBuy, Newegg, and Walmart, compare results in one table, and use the AI Gift Finder to generate gift ideas.

## Tech Stack

- Next.js
- React
- CSS

## Features

- Product Finder search box
- AI Gift Finder form
- Combined product results table
- Loading states and basic error handling
- Responsive table layout
- Method and status badges
- Bottom navigation between Product Finder and Gift Finder

## Setup

From the `frontend` folder, install dependencies:

```powershell
npm install
```

## Run

Start the development server:

```powershell
npm run dev
```

Open the frontend:

```text
http://localhost:3000
```

The FastAPI backend should also be running at:

```text
http://127.0.0.1:8000
```

## Backend API Used

The frontend calls these backend endpoints:

- `GET /search-bestbuy?q=...`
- `GET /search-newegg?q=...`
- `GET /search-walmart?q=...`
- `POST /gift-finder`

## Gift Finder Flow

The Gift Finder form collects:

- Recipient age
- Hobbies/interests
- Occasion
- Budget
- Additional notes

The backend uses OpenAI to generate a gift/product query, then searches the supported websites and returns the same product table data used by Product Finder.

## Screenshots

Add screenshots here after running the app:

- Product Finder page
- Gift Finder form
- Product comparison results table

## Useful Commands

```powershell
npm run dev
npm run build
npm run start
```
