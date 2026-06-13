"""tls-impersonate-proxy: browser-matched TLS/JA3 fetching through rotating proxies."""
from .client import ImpersonateClient, BlockedError, fetch

__version__ = "0.1.0"
__all__ = ["ImpersonateClient", "BlockedError", "fetch"]
