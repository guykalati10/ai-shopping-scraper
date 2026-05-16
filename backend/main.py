from fastapi import FastAPI


app = FastAPI(title="ShopScout AI Backend")


@app.get("/")
def read_root():
    return {"message": "ShopScout AI backend is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
