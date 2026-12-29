"""Validated limits for one sequential discovery run."""
from dataclasses import dataclass, fields

from .config import config
from .urls import RetrievalError, normalize_url


@dataclass(frozen=True)
class RetrievalLimits:
    max_requests: int
    max_redirects: int
    max_retries: int
    timeout_seconds: int
    max_bytes: int
    retry_delay_seconds: int

    max_total_bytes: int
    max_host_requests: int
    page_seconds: int
    run_seconds: int
    allowed_hosts: tuple[str, ...]

    def __post_init__(self):
        if not isinstance(self.allowed_hosts, (tuple, list)):
            raise ValueError("Expected a list of allowed hosts")
        for host in self.allowed_hosts:
            try:
                if not isinstance(host, str) or any(c in host for c in "/?#:"):
                    raise ValueError("Expected a DNS name")
                if normalize_url(f"https://{host}/") != f"https://{host}/":
                    raise ValueError("Expected a lowercase DNS name")
            except (RetrievalError, TypeError):
                raise ValueError("Invalid allowed host") from None
        object.__setattr__(self, "allowed_hosts", tuple(self.allowed_hosts))
        for item in fields(self):
            if item.name == "allowed_hosts":
                continue
            value = getattr(self, item.name)
            minimum = 0 if item.name in ("max_redirects", "max_retries") else 1
            if type(value) is not int or not minimum <= value <= 2**31 - 1:
                raise ValueError(f"Invalid retrieval setting: {item.name}")

    @classmethod
    def load(cls):
        try:
            return cls(**config("settings")["retrieval"])
        except (KeyError, TypeError) as exc:
            raise ValueError("Invalid retrieval configuration") from exc



@dataclass(frozen=True)
class ExtractionLimits:
    html_bytes: int
    json_bytes: int
    blocks: int
    depth: int
    recipes: int
    ingredients: int
    steps: int
    field_chars: int
    seconds: int
    nodes: int

    def __post_init__(self):
        for item in fields(self):
            value = getattr(self, item.name)
            if type(value) is not int or not 1 <= value <= 2**31 - 1:
                raise ValueError(f"Invalid extraction setting: {item.name}")

    @classmethod
    def load(cls):
        try:
            return cls(**config("settings")["extraction"])
        except (KeyError, TypeError) as exc:
            raise ValueError("Invalid extraction configuration") from exc
