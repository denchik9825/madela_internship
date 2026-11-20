from fastapi import FastAPI

app = FastAPI(title="Praktika 7")


@app.get("/")
async def root():
    return {"service": "praktika-7", "status": "ok"}


@app.get("/health")
async def health():
    return {"status": "ok"}
