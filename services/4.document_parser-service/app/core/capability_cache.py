"""Cache only successful schema probes, never authorization or document state."""
import threading
import time

_lock = threading.Lock()


def check_capability(client, name: str, probe, ttl: float = 30) -> None:
    with _lock:
        deadlines = getattr(client, "_parser_capabilities", {})
        if not isinstance(deadlines, dict):
            deadlines = {}
        if deadlines.get(name, 0) > time.monotonic():
            return
        probe()
        client._parser_capabilities = {**deadlines, name: time.monotonic() + ttl}
