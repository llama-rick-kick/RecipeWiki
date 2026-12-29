"""Validated limits for one sequential discovery run."""
from dataclasses import dataclass, fields

from .index import config


@dataclass(frozen=True)
class RetrievalLimits:
    max_requests: int
    max_redirects: int
    max_retries: int
    timeout_seconds: int
    max_bytes: int
    retry_delay_seconds: int

    def __post_init__(self):
        for item in fields(self):
            value = getattr(self, item.name)
            minimum = 0 if item.name in ("max_redirects", "max_retries") else 1
            if type(value) is not int or value < minimum:
                raise ValueError(f"Invalid retrieval setting: {item.name}")

    @classmethod
    def load(cls):
        try:
            return cls(**config("settings")["retrieval"])
        except (KeyError, TypeError) as exc:
            raise ValueError("Invalid retrieval configuration") from exc
