from fastapi import FastAPI

from app.api.internal_router import router as internal_router

app = FastAPI(title="Document Parser Service", version="0.1.0")
app.include_router(internal_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
