import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.api.internal_router import router as internal_router
from app.consumers.parse_request_consumer import consume_parse_requests
from app.core.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not settings.rabbitmq_url:
        raise RuntimeError("RABBITMQ_URL must be configured")

    consumer_task = asyncio.create_task(consume_parse_requests(settings))
    app.state.consumer_task = consumer_task
    try:
        yield
    finally:
        consumer_task.cancel()
        with suppress(asyncio.CancelledError):
            await consumer_task


app = FastAPI(
    title="Document Parser Service",
    version="0.1.0",
    lifespan=lifespan,
)
app.include_router(internal_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
