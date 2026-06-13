"""tls-fetch: fetch a URL with a browser-matched JA3 through rotating proxies."""
from __future__ import annotations

import argparse
import sys

from .client import BlockedError, ImpersonateClient


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="tls-fetch",
        description="Fetch a URL with a real browser's TLS/JA3 fingerprint (curl_cffi) "
        "through rotating proxies, retrying on anti-bot blocks.",
    )
    p.add_argument("url", help="URL to fetch")
    p.add_argument(
        "-x", "--proxy", action="append", default=[],
        help="Proxy URL, repeatable. e.g. socks5h://USER:PASS@us.jibaoproxy.com:913",
    )
    p.add_argument("--impersonate", default=None, help="curl_cffi target (chrome, safari, edge...). Default: rotate.")
    p.add_argument("--retries", type=int, default=4, help="Max proxy attempts (default 4).")
    p.add_argument("--timeout", type=int, default=30, help="Per-request timeout seconds (default 30).")
    p.add_argument("-i", "--head", action="store_true", help="Print status + headers only, not the body.")
    a = p.parse_args(argv)

    client = ImpersonateClient(
        proxies=a.proxy, impersonate=a.impersonate, max_retries=a.retries, timeout=a.timeout
    )
    try:
        resp = client.get(a.url)
    except BlockedError as e:
        print(f"BLOCKED: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # network/DNS/proxy errors
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    if a.head:
        print(f"{resp.status_code}")
        for k, v in resp.headers.items():
            print(f"{k}: {v}")
    else:
        sys.stdout.write(resp.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
