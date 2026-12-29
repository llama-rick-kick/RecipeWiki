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



@dataclass(frozen=True)
class Evidence:
    field: str
    value: str
    location: str
    groups: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExtractedRecipe:
    method: str
    confidence: str
    evidence: tuple[Evidence, ...] = field(repr=False)
    missing: tuple[str, ...]
    warnings: tuple[str, ...]

    def values(self, name):
        return tuple(item.value for item in self.evidence if item.field == name)

    @property
    def title(self):
        return next(iter(self.values("title")), None)

    @property
    def ingredients(self):
        return self.values("ingredient")

    @property
    def steps(self):
        return self.values("step")


@dataclass(frozen=True)
class ExtractionReport:
    requested_url: str
    final_url: str
    redirects: tuple[str, ...]
    retrieved_at: datetime
    recipes: tuple[ExtractedRecipe, ...]
    warnings: tuple[str, ...]

    @property
    def status(self):
        return "extracted" if self.recipes else "failed"
