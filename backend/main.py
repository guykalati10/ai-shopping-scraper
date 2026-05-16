from fastapi import FastAPI


app = FastAPI(title="AI Shopping Scraper Backend")


@app.get("/")
def read_root():
    return {"message": "AI Shopping Scraper backend is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
