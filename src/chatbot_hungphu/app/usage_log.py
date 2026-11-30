"""Ghi usage token của từng lời gọi LLM ra file JSONL (bật bằng LLM_USAGE_LOG) để đo chi phí thật."""
import json
import threading
import time

from . import config

_lock = threading.Lock()


def log_usage(provider: str, model: str, usage) -> None:
    if not config.LLM_USAGE_LOG or usage is None:
        return
    try:
        data = usage.model_dump() if hasattr(usage, "model_dump") else dict(usage)
    except Exception:  # noqa: BLE001
        return
    line = json.dumps({"ts": time.time(), "provider": provider, "model": model, "usage": data},
                      ensure_ascii=False, default=str)
    try:
        with _lock, open(config.LLM_USAGE_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
