"""Authenticated JD matching runtime; durable jobs and confirmed broker publishes."""
import asyncio
import json
import logging
import os
import uuid
from contextlib import asynccontextmanager, suppress
import aio_pika
from fastapi import FastAPI, Depends, HTTPException
from cvision_runtime.backend import backend, current_user, PersistenceError, api_failure
from app.schemas.jd_matching import Document
from app.services.e5_encoder import E5Encoder
from app.services.jd_matcher import JdMatcher

logger = logging.getLogger(__name__)
encoder = E5Encoder(os.getenv("MODEL_PATH"), int(os.getenv("MODEL_CPU_THREADS", "2")))
matcher = JdMatcher(encoder, float(os.getenv("JD_RELATED_THRESHOLD", ".82")))
ready = False


def run_job(payload: dict):
    # The DB loads authoritative revisions, workflow attempt and ownership.
    store = backend()
    token = uuid.uuid4().hex
    job = store.rpc("matcher_jd_claim", p_task_id=payload["taskId"],
                    p_attempt=payload["attempt"], p_token=token)
    if not job:
        return
    try:
        result = matcher.match(Document.model_validate(job["cv"]), Document.model_validate(job["jd"]))
        store.rpc("matcher_jd_finish", p_task_id=payload["taskId"], p_token=token,
                  p_result=result.model_dump(mode="json", by_alias=True), p_error=None)
    except (ValueError, TypeError):
        store.rpc("matcher_jd_finish", p_task_id=payload["taskId"], p_token=token,
                  p_result=None, p_error="MATCH_INPUT_INVALID")
    except Exception:
        # Requeue infra failure; lease bounds duplicate execution after disconnect/crash.
        store.rpc("matcher_jd_release", p_task_id=payload["taskId"], p_token=token)
        raise


async def consume(channel):
    exchange = await channel.declare_exchange(os.getenv("RABBITMQ_EXCHANGE", "career_matching"),
                                              aio_pika.ExchangeType.DIRECT, durable=True)
    dead = await channel.declare_queue("matcher.jd.invalid", durable=True)
    queue = await channel.declare_queue("matcher.jd.requested", durable=True,
        arguments={"x-dead-letter-exchange": "", "x-dead-letter-routing-key": dead.name})
    await queue.bind(exchange, routing_key="matching.jd.requested")
    async with queue.iterator() as messages:
        async for message in messages:
            try:
                payload = json.loads(message.body)
                if not isinstance(payload.get("taskId"), str) or type(payload.get("attempt")) is not int:
                    raise ValueError("Invalid matching command")
            except (ValueError, TypeError, AttributeError):
                await message.reject(requeue=False)
                continue
            try:
                await asyncio.to_thread(run_job, payload)
                await message.ack()
            except Exception as error:
                logger.warning("Matching deferred errorType=%s", type(error).__name__)
                await message.nack(requeue=True)
                await asyncio.sleep(2)


async def recover_and_relay(channel):
    exchange = await channel.declare_exchange(os.getenv("RABBITMQ_EXCHANGE", "career_matching"),
                                              aio_pika.ExchangeType.DIRECT, durable=True)
    while True:
        try:
            pending = await asyncio.to_thread(backend().rpc, "matcher_jd_pending")
            for payload in pending:
                await asyncio.to_thread(run_job, payload)
            for row in await asyncio.to_thread(backend().rows, "matcher_jd_outbox",
                                               published_at="is.null", order="id", limit="50"):
                await exchange.publish(aio_pika.Message(json.dumps(row["payload"]).encode(),
                    content_type="application/json", delivery_mode=aio_pika.DeliveryMode.PERSISTENT),
                    routing_key=row["routing_key"], mandatory=True)
                await asyncio.to_thread(backend().request, "PATCH", "matcher_jd_outbox",
                    {"published_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()},
                    {"id": "eq." + str(row["id"])})
        except Exception as error:
            logger.warning("Matching recovery deferred errorType=%s", type(error).__name__)
        await asyncio.sleep(3)


@asynccontextmanager
async def lifespan(app):
    global ready
    await asyncio.to_thread(encoder.warmup)
    await asyncio.to_thread(backend().rpc, "matcher_jd_health")
    connection = await aio_pika.connect_robust(os.environ["RABBITMQ_URL"], timeout=20)
    channel = await connection.channel(publisher_confirms=True)
    await channel.set_qos(prefetch_count=1)
    tasks = [asyncio.create_task(consume(channel)), asyncio.create_task(recover_and_relay(channel))]
    app.state.connection = connection
    app.state.tasks = tasks
    ready = True
    try:
        yield
    finally:
        ready = False
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task
        await connection.close()


app = FastAPI(title="CVision AI — JD Matcher", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def readiness():
    if not ready or app.state.connection.is_closed or any(t.done() for t in app.state.tasks):
        raise HTTPException(503, "Matcher unavailable")
    return {"status": "ready"}


@app.get("/matches/{task_id}")
def result(task_id: str, user: str = Depends(current_user)):
    try:
        return backend().rpc("matcher_jd_read", p_task_id=task_id, p_user_id=user)
    except PersistenceError as error:
        api_failure(error)
