"""Public, synchronous source contracts. Never call these network adapters for demo data."""

from .criteria import parse_icp, score_lead
from .discovery import discover
from .enrichment import enrich
from .research import research
from .signals import SIGNAL_KINDS, watch
from .transport import SourceError
from .verification import verify

__all__ = [
    "SIGNAL_KINDS",
    "SourceError",
    "discover",
    "enrich",
    "parse_icp",
    "research",
    "score_lead",
    "verify",
    "watch",
]
