import "./globals.css";

export const metadata = {
  title: "AI Shopping Scraper",
  description: "Compare product search results from multiple stores.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
