"use client";

import { useState } from "react";

const API_BASE_URL = "http://127.0.0.1:8000";

const STORES = [
  { name: "BestBuy", endpoint: "/search-bestbuy" },
  { name: "Newegg", endpoint: "/search-newegg" },
  { name: "Walmart", endpoint: "/search-walmart" },
];

const WEBSITE_LABELS = {
  "bestbuy.com": "BestBuy",
  bestbuy: "BestBuy",
  newegg: "Newegg",
  walmart: "Walmart",
};

const WEBSITE_INITIALS = {
  BestBuy: "BB",
  Newegg: "NE",
  Walmart: "WM",
};

function createFailedProduct(storeName, status = "Failed") {
  return {
    website: storeName,
    title: null,
    price: null,
    rating: null,
    review_count: null,
    status,
    method: "N/A",
  };
}

function normalizeProducts(data, storeName) {
  if (Array.isArray(data)) {
    return data;
  }

  if (data && Array.isArray(data.products)) {
    return data.products;
  }

  if (data && (data.status === "Failed" || data.status === "error")) {
    return [
      {
        website: data.website || storeName,
        title: null,
        price: null,
        rating: null,
        review_count: null,
        status: data.status,
        method: data.method || "N/A",
      },
    ];
  }

  return [];
}

function hasExplicitFailedProduct(products) {
  return products.some((product) => {
    const status = String(product.status || "").toLowerCase();
    return status === "failed" || status === "error";
  });
}

function displayValue(value) {
  if (value === null || value === undefined || value === "") {
    return "N/A";
  }

  return value;
}

function getWebsiteName(value) {
  const normalizedValue = String(value || "").toLowerCase();
  return WEBSITE_LABELS[normalizedValue] || value || "N/A";
}

function getMethodClass(method) {
  return String(method || "unknown").toLowerCase();
}

function getStatusClass(status) {
  return String(status || "unknown").toLowerCase();
}

export default function HomePage() {
  const [query, setQuery] = useState("");
  const [products, setProducts] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  async function searchProducts() {
    const trimmedQuery = query.trim();

    if (!trimmedQuery) {
      setErrorMessage("Please enter a product name.");
      setProducts([]);
      return;
    }

    setIsLoading(true);
    setErrorMessage("");
    setProducts([]);

    try {
      const results = await Promise.all(
        STORES.map(async (store) => {
          const url = `${API_BASE_URL}${store.endpoint}?q=${encodeURIComponent(trimmedQuery)}`;

          try {
            const response = await fetch(url);

            if (!response.ok) {
              throw new Error(`${store.name} returned HTTP ${response.status}`);
            }

            const data = await response.json();
            console.log(`${store.name} backend response:`, data);

            const storeProducts = normalizeProducts(data, store.name);

            if (storeProducts.length === 0) {
              return {
                products: [createFailedProduct(store.name)],
                fetchFailed: false,
              };
            }

            if (hasExplicitFailedProduct(storeProducts)) {
              return {
                products: storeProducts,
                fetchFailed: false,
              };
            }

            return {
              products: storeProducts,
              fetchFailed: false,
            };
          } catch (error) {
            console.log(`${store.name} fetch failed:`, error);
            return {
              products: [createFailedProduct(store.name)],
              fetchFailed: true,
            };
          }
        }),
      );

      const combinedProducts = results.flatMap((result) => result.products);
      const allFetchesFailed = results.every((result) => result.fetchFailed);

      if (allFetchesFailed) {
        setErrorMessage("Could not reach the backend. Make sure FastAPI is running on http://127.0.0.1:8000.");
      }

      setProducts(combinedProducts);
    } catch (error) {
      setErrorMessage("Could not reach the backend. Make sure FastAPI is running on http://127.0.0.1:8000.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <main className="page-shell">
      <section className="search-panel">
        <div className="brand-header">
          <img src="/logo.svg" alt="AI Shopping Scraper logo" className="site-logo" />
          <p className="eyebrow">AI Shopping Scraper</p>
        </div>
        <div>
          <h1>Find products across stores</h1>
        </div>

        <div className="search-row">
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                searchProducts();
              }
            }}
            placeholder="Search for a product, e.g. Lenovo tablet"
            aria-label="Product name"
          />
          <button type="button" onClick={searchProducts} disabled={isLoading}>
            {isLoading ? (
              <span className="button-content">
                <span className="spinner" aria-hidden="true" />
                Searching...
              </span>
            ) : (
              "Find product"
            )}
          </button>
        </div>

        {errorMessage ? <p className="error-message">{errorMessage}</p> : null}
      </section>

      <section className="results-section">
        <div className="results-header">
          <h2>Results</h2>
          <span>{products.length} items</span>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Website</th>
                <th>Product title</th>
                <th>Price</th>
                <th>Average rating</th>
                <th>Review count</th>
                <th>Status</th>
                <th>Method</th>
              </tr>
            </thead>
            <tbody>
              {products.length > 0 ? (
                products.map((product, index) => (
                  <tr key={`${product.website}-${product.title}-${index}`}>
                    <td>
                      <span className="website-cell">
                        <span className={`website-mark ${getWebsiteName(product.website).toLowerCase()}`}>
                          {WEBSITE_INITIALS[getWebsiteName(product.website)] || "?"}
                        </span>
                        {displayValue(getWebsiteName(product.website))}
                      </span>
                    </td>
                    <td className="title-cell" title={product.title || ""}>
                      <span>{displayValue(product.title)}</span>
                    </td>
                    <td>{displayValue(product.price)}</td>
                    <td>{displayValue(product.rating)}</td>
                    <td>{displayValue(product.review_count)}</td>
                    <td>
                      <span className={`status ${getStatusClass(product.status)}`}>
                        {displayValue(product.status)}
                      </span>
                    </td>
                    <td>
                      <span className={`method ${getMethodClass(product.method)}`}>
                        {displayValue(product.method)}
                      </span>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="7" className="empty-cell">
                    Search for a product to see store results.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
