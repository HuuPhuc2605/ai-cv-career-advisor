"""Restart a failed consumer without changing its delivery/ACK semantics."""
import asyncio
import logging

logger = logging.getLogger(__name__)


async def supervise(factory, name: str, retry_seconds: float = 5) -> None:
    while True:
        try:
            await factory()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("background=%s failureType=%s retrySeconds=%s",
                           name, type(exc).__name__, retry_seconds)
        await asyncio.sleep(retry_seconds)
