import asyncio

import pytest

from app.core.background import supervise


@pytest.mark.asyncio
async def test_failed_startup_is_retried_and_cancellation_stops_consumer():
    attempts = []
    ready = asyncio.Event()
    closed = []
    async def consumer():
        attempts.append(True)
        if len(attempts) == 1:
            raise ConnectionError()
        try:
            ready.set()
            await asyncio.Event().wait()
        finally:
            closed.append(True)
    task = asyncio.create_task(supervise(consumer, "fixture", .001))
    await asyncio.wait_for(ready.wait(), 1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert len(attempts) == 2
    assert closed == [True]
