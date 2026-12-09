from collections import Counter
from threading import Lock

_lock = Lock()
_requests: Counter[str] = Counter()
_errors: Counter[str] = Counter()
_duration_ms: Counter[str] = Counter()


def record_request(path: str, status_code: int, duration_ms: float) -> None:
    key = path
    with _lock:
        _requests[key] += 1
        if status_code >= 400:
            _errors[key] += 1
        _duration_ms[key] += duration_ms


def snapshot() -> dict:
    with _lock:
        return {
            "requests": dict(_requests),
            "errors": dict(_errors),
            "duration_ms": {key: round(value, 2) for key, value in _duration_ms.items()},
        }
