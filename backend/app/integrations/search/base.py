from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional

from app.models.profile import CandidateProfile
from app.schemas.job import JobSearchRequest


@dataclass(frozen=True)
class RawWebJobHit:
    """Normalized raw web search result representing a candidate single-JD page."""

    url: str
    canonical_url: str
    title: str
    content: str
    raw_content: str
    source_domain: str
    source_label: str
    score: float = 0.0


class BaseWebJobSearchProvider(ABC):
    """Abstract adapter interface for live web job discovery providers."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when the provider credentials or injected client are active."""

    @abstractmethod
    def search_raw_jobs(
        self,
        request: JobSearchRequest,
        profile: Optional[CandidateProfile] = None,
        max_results: int = 5,
    ) -> List[RawWebJobHit]:
        """Execute web search and return filtered single-JD raw hits."""
