"""Shared fetch loop for the project sources: cache, rate limit, retries, and error checks.

Every response is cached under data/cache/sources/<source>/ (gitignored) keyed by the
full request URL. A re-run reads the cache and downloads nothing; `refresh=True`
fetches again. A response is cached only after its payload check passes, so an error
returned with HTTP 200 is never stored as data.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlencode, urlsplit

import govfetch

ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_ROOT = ROOT / "data/cache/sources"
USER_AGENT = "PermittingReformTracker/1.0 (+https://github.com/pranava0x0/permittingreform)"
TIMEOUT = 90
MIN_INTERVAL = 2.0  # seconds between requests to one host
ATTEMPTS = 3

# One limiter for the process, so two sources on the same host share the 2 s spacing.
LIMITER = govfetch.HostRateLimiter(min_interval=MIN_INTERVAL, jitter=0.0)


class SourceError(Exception):
    """A source answered with an error, an empty result, or something that is not data."""


Opener = Callable[[str], tuple]  # url -> (status, content_type, body bytes)


def _urlopen(url: str) -> tuple:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/plain, */*"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.status, resp.headers.get("Content-Type"), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type") if exc.headers else None, exc.read() or b""


def build_url(base: str, params: Optional[list] = None) -> str:
    """Parameters stay in the order given (a list of pairs), so a URL is the same on every run."""
    return f"{base}?{urlencode(params)}" if params else base


class Fetcher:
    """Cached, rate-limited GETs for one source. Counts what it downloaded and what it read from cache."""

    def __init__(self, source: str, *, cache_root: Optional[Path] = None, refresh: bool = False,
                 offline: bool = False, opener: Optional[Opener] = None,
                 limiter: Optional[govfetch.HostRateLimiter] = None,
                 sleep: Callable[[float], None] = time.sleep,
                 progress: Optional[Callable[[dict], None]] = None):
        self.source = source
        self.cache = govfetch.SourceCache(Path(cache_root or CACHE_ROOT) / source)
        self.refresh = refresh
        self.offline = offline
        self.opener = opener or _urlopen
        self.limiter = limiter or LIMITER
        self.sleep = sleep
        self.progress = progress
        self.downloaded = 0
        self.from_cache = 0

    def _report(self, url: str) -> None:
        if self.progress:
            self.progress({"source": self.source, "downloaded": self.downloaded,
                           "from_cache": self.from_cache, "last_url": url})

    def fetched_at(self, url: str) -> Optional[str]:
        entry = self.cache.load_manifest().get(url)
        return entry["fetched_at"] if entry else None

    def get(self, url: str, check: Callable[[bytes, Optional[str]], None]) -> bytes:
        """Return the body for `url`. `check(body, content_type)` raises SourceError on a bad payload."""
        if not self.refresh and self.cache.has(url):
            self.from_cache += 1
            self._report(url)
            return self.cache.get(url)
        if self.offline:
            raise SourceError(f"{self.source}: {url} is not in the cache; run `make projects SOURCE={self.source}`")
        host = urlsplit(url).netloc
        last = ""
        for attempt in range(1, ATTEMPTS + 1):
            self.limiter.wait(host)
            try:
                status, ctype, body = self.opener(url)
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                last = f"{type(exc).__name__}: {exc}"
                self.sleep(govfetch.backoff_delay(attempt))
                continue
            kind = govfetch.classify_status(status)
            if kind == "ok":
                check(body, ctype)  # raises before anything is cached
                self.cache.put(url, body, content_type=ctype)
                self.downloaded += 1
                self._report(url)
                return body
            last = f"HTTP {status}: {body[:300]!r}"
            if kind == "dead" or status == 400:
                break  # a bad query or a missing resource does not get better on retry
            self.sleep(govfetch.backoff_delay(attempt, blocked=(status == 429)))
        raise SourceError(f"{self.source}: {url} failed after {attempt} attempt(s): {last}")

    def get_json(self, url: str, check: Callable[[object], None]):
        def _check(body: bytes, ctype: Optional[str]) -> None:
            check(parse_json(body, url))
        return parse_json(self.get(url, _check), url)


def parse_json(body: bytes, url: str):
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        snippet = body[:200].decode("utf-8", "replace")
        raise SourceError(f"{url} did not return JSON ({exc}): {snippet!r}") from None


def require_records(source: str, examined: int) -> None:
    """Every fetcher prints how many records it examined and fails on zero."""
    print(f"{source}: examined {examined} records")
    if examined <= 0:
        raise SourceError(f"{source}: examined 0 records; the source is empty or the fetch failed")


def day(value: Optional[str]) -> Optional[str]:
    """'2002-02-01T00:00:00.000' -> '2002-02-01'. Empty stays None."""
    if not value:
        return None
    return str(value)[:10]
