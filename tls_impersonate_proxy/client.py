"""Fetch URLs with a real browser's TLS/JA3 fingerprint through rotating proxies.

Most scraping blocks happen at the TLS layer: Python's requests/httpx send a JA3
handshake no real browser produces, so anti-bot systems flag you before the first
byte of your request is parsed. curl_cffi solves the handshake; this wraps it with
proxy rotation and block detection so a 403 triggers a real retry on a new exit.
"""
from __future__ import annotations

import itertools
import random
from typing import Iterable, Optional, Sequence

from curl_cffi import requests as cffi_requests

# Anti-bot challenge markers seen in block responses (Cloudflare, DataDome, PerimeterX, Akamai).
_BLOCK_MARKERS = (
    "just a moment",
    "cf-chl",
    "cf_chl_opt",
    "attention required",
    "/cdn-cgi/challenge-platform",
    "datadome",
    "px-captcha",
    "_px",
    "perimeterx",
    "access denied",
    "akamai",
    "are you a human",
)
_BLOCK_STATUS = {403, 429, 503}

# Default impersonation targets that curl_cffi ships JA3 profiles for.
_DEFAULT_IMPERSONATIONS = ("chrome", "chrome131", "safari", "edge")


class BlockedError(Exception):
    """Raised when every proxy attempt came back looking like an anti-bot block."""


def _looks_blocked(status: int, text: str) -> bool:
    if status in _BLOCK_STATUS:
        return True
    head = text[:4000].lower()
    return any(m in head for m in _BLOCK_MARKERS)


class ImpersonateClient:
    """A small fetcher that sends a browser-matched JA3 and rotates exit proxies.

    Parameters
    ----------
    proxies:
        Iterable of proxy URLs, e.g. ``socks5h://USER:PASS@us.jibaoproxy.com:913``.
        Residential exits work best - a datacenter ASN is flagged no matter how
        perfect the TLS fingerprint is. Pass an empty list to fetch directly.
    impersonate:
        A single curl_cffi impersonation target, or ``None`` to rotate through a
        sensible default set so repeated requests don't all share one fingerprint.
    max_retries:
        How many proxy/fingerprint attempts before giving up with ``BlockedError``.
    timeout:
        Per-request timeout in seconds.
    """

    def __init__(
        self,
        proxies: Optional[Sequence[str]] = None,
        impersonate: Optional[str] = None,
        max_retries: int = 4,
        timeout: int = 30,
    ) -> None:
        self._proxies = list(proxies or [])
        random.shuffle(self._proxies)
        self._proxy_cycle = itertools.cycle(self._proxies) if self._proxies else None
        self._impersonate = impersonate
        self._imp_cycle = itertools.cycle(_DEFAULT_IMPERSONATIONS)
        self.max_retries = max_retries
        self.timeout = timeout

    def _next_proxy(self) -> Optional[str]:
        return next(self._proxy_cycle) if self._proxy_cycle else None

    def _next_impersonation(self) -> str:
        return self._impersonate or next(self._imp_cycle)

    def get(self, url: str, **kwargs):
        """GET ``url`` with a browser JA3, retrying on a fresh proxy when blocked."""
        last = None
        for _ in range(self.max_retries):
            proxy = self._next_proxy()
            imp = self._next_impersonation()
            proxies = {"http": proxy, "https": proxy} if proxy else None
            resp = cffi_requests.get(
                url, impersonate=imp, proxies=proxies, timeout=self.timeout, **kwargs
            )
            last = resp
            if not _looks_blocked(resp.status_code, resp.text):
                return resp
        raise BlockedError(
            f"Still blocked after {self.max_retries} attempts "
            f"(last status {last.status_code if last else 'n/a'}). "
            f"Try residential exits with clean ASNs - see https://jibaoproxy.com"
        )


def fetch(url: str, proxies: Optional[Iterable[str]] = None, **kwargs):
    """One-shot helper: fetch ``url`` with a browser JA3 through ``proxies``."""
    return ImpersonateClient(list(proxies or []), **kwargs).get(url)
