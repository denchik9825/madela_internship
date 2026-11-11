from fastapi import FastAPI

from app.api.router import api_router

app = FastAPI()

@app.get("/health")
async def health():
    return {"status": "ok"}

app.include_router(api_router, prefix="/api/auth", tags=["auth"])