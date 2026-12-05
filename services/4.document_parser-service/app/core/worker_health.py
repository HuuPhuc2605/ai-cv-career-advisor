def check_parser_workers(celery_app, queue: str, timeout: float) -> None:
    """A responding worker must actually consume the Parser task queue."""
    replies = celery_app.control.inspect(timeout=timeout).active_queues() or {}
    if not any(item.get("name") == queue
               for queues in replies.values() for item in queues):
        raise RuntimeError("No worker consumes the Parser task queue")
