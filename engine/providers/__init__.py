"""Provider boundary for Reachly. Pass server-owned configuration only."""

from ._net import ProviderError
from .incoming import fetch_inbox
from .mail import send_email, test_account
from .oauth import oauth_exchange, oauth_start
from .writing import generate

__all__ = [
    "ProviderError",
    "fetch_inbox",
    "generate",
    "oauth_exchange",
    "oauth_start",
    "send_email",
    "test_account",
]
