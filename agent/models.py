"""Immutable inputs and evidence for the discovery pipeline."""
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class SearchResult:
    url: str
    title: str = ""
    snippet: str = ""


@dataclass(frozen=True)
class RetrievedPage:
    requested_url: str
    final_url: str
    redirects: tuple[str, ...]
    retrieved_at: datetime
    content_type: str
    body: bytes = field(repr=False)
