"""Bounded, privacy-safe failure receipts for the desktop control indicator."""

import json
import os
from pathlib import Path
import threading
import time
import traceback


_LOG_ENV = "WINDOWS_MCP_INDICATOR_DIAGNOSTICS"
_MAX_BYTES = 256 * 1024
_lock = threading.Lock()


def record_failure(
    operation: str,
    *,
    error: BaseException | None = None,
    heartbeat: float = 0.0,
    version: int = 0,
    applied: int = 0,
    thread_alive: bool = False,
) -> None:
    """Persist only bounded structural data, never exception text or locals.

    Diagnostics are opt-in through an operator-controlled absolute path. A
    logging failure must never change the desktop control decision.
    """
    target = os.environ.get(_LOG_ENV)
    if not target:
        return
    try:
        path = Path(target)
        if not path.is_absolute():
            return
        frames = traceback.extract_tb(error.__traceback__) if error else []
        receipt = {
            "at": int(time.time()),
            "operation": operation,
            "errorType": type(error).__name__ if error else None,
            "frames": [frame.name for frame in frames[-12:]],
            "heartbeatAgeMs": max(0, int((time.monotonic() - heartbeat) * 1000))
            if heartbeat
            else None,
            "version": version,
            "applied": applied,
            "threadAlive": thread_alive,
        }
        payload = json.dumps(receipt, separators=(",", ":")) + "\n"
        with _lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.stat().st_size + len(payload) > _MAX_BYTES:
                path.replace(path.with_name(path.name + ".previous"))
            with path.open("a", encoding="utf-8") as stream:
                stream.write(payload)
    except Exception:
        # Diagnostics must never change the fail-open control path.
        pass
