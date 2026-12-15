"""Shared fetch loop for the project sources: snapshot, rate limit, retries, and error checks.

Every raw response data/projects/ was built from is committed, gzipped, under
data/projects/raw/<source>/ (see Snapshot), so a fresh checkout re-parses the outputs
offline. A re-run reads the snapshot and downloads nothing; `refresh=True` fetches
again. A download is kept only after its payload check passes, so an error returned
with HTTP 200 is never stored as data, and it reaches the snapshot only through
Fetcher.save(), which the run calls after the outputs built from it are written.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlencode, urlsplit

import govfetch

ROOT = Path(__file__).resolve().parent.parent.parent
SNAPSHOT_ROOT = ROOT / "data/projects/raw"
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


class Snapshot:
    """The raw responses one source's part of data/projects/ was built from, committed.

    <dir>/<sha256 of the URL>.gz is a body, gzipped; <dir>/index.json records for each URL
    when it was fetched, the body's sha256 and size, and its content type. A body whose
    bytes no longer match the recorded sha256 is refused, not parsed."""

    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.index_path = self.dir / "index.json"
        self._manifest: Optional[dict] = None

    @staticmethod
    def name_for(url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest() + ".gz"

    def manifest(self) -> dict:
        if self._manifest is None:
            self._manifest = json.loads(self.index_path.read_text(encoding="utf-8")) if self.index_path.exists() else {}
        return self._manifest

    def has(self, url: str) -> bool:
        return url in self.manifest() and (self.dir / self.name_for(url)).is_file()

    def get(self, url: str) -> bytes:
        body = gzip.decompress((self.dir / self.name_for(url)).read_bytes())
        want = self.manifest()[url]["sha256"]
        if hashlib.sha256(body).hexdigest() != want:
            raise SourceError(f"{self.dir}: the body stored for {url} does not match its recorded sha256 {want}")
        return body

    def write(self, fetched: dict, used: set) -> None:
        """Store this run's downloads and drop every entry the run did not read, so the snapshot holds
        exactly the responses the outputs were built from. `fetched` maps url -> (body, index entry)."""
        missing = used - set(fetched) - set(self.manifest())
        if missing:
            raise SourceError(f"{self.dir}: {len(missing)} response(s) used but neither fetched nor stored")
        manifest = {u: e for u, e in self.manifest().items() if u in used}
        self.dir.mkdir(parents=True, exist_ok=True)
        for url, (body, entry) in fetched.items():
            (self.dir / self.name_for(url)).write_bytes(gzip.compress(body, compresslevel=9, mtime=0))
            manifest[url] = entry
        keep = {self.name_for(u) for u in manifest}
        for path in self.dir.glob("*.gz"):
            if path.name not in keep:
                path.unlink()
        tmp = self.index_path.with_name(f"index.json.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, self.index_path)
        self._manifest = manifest


class Fetcher:
    """Rate-limited GETs for one source, read from its snapshot when it holds the response.
    Counts what it downloaded and what it read from the snapshot."""

    def __init__(self, source: str, *, snapshot_root: Optional[Path] = None, refresh: bool = False,
                 offline: bool = False, opener: Optional[Opener] = None,
                 limiter: Optional[govfetch.HostRateLimiter] = None,
                 sleep: Callable[[float], None] = time.sleep,
                 progress: Optional[Callable[[dict], None]] = None):
        self.source = source
        self.snapshot = Snapshot(Path(snapshot_root or SNAPSHOT_ROOT) / source)
        self.refresh = refresh
        self.offline = offline
        self.opener = opener or _urlopen
        self.limiter = limiter or LIMITER
        self.sleep = sleep
        self.progress = progress
        self.downloaded = 0
        self.from_cache = 0  # read from the snapshot; the name stays for the status file
        self.fetched: dict = {}  # url -> (body, index entry): downloaded this run, not yet saved
        self.used: set = set()  # every url this run read, downloaded or not

    def _report(self, url: str) -> None:
        if self.progress:
            self.progress({"source": self.source, "downloaded": self.downloaded,
                           "from_cache": self.from_cache, "last_url": url})

    def fetched_at(self, url: str) -> Optional[str]:
        if url in self.fetched:
            return self.fetched[url][1]["fetched_at"]
        entry = self.snapshot.manifest().get(url)
        return entry["fetched_at"] if entry else None

    def save(self) -> None:
        """Write this run's responses to the snapshot. Call after the outputs built from them are written."""
        self.snapshot.write(self.fetched, self.used)

    def get(self, url: str, check: Callable[[bytes, Optional[str]], None]) -> bytes:
        """Return the body for `url`. `check(body, content_type)` raises SourceError on a bad payload."""
        if url in self.fetched:
            return self.fetched[url][0]
        if not self.refresh and self.snapshot.has(url):
            body = self.snapshot.get(url)
            self.used.add(url)
            self.from_cache += 1
            self._report(url)
            return body
        if self.offline:
            raise SourceError(f"{self.source}: {url} is not in the snapshot; run `make projects SOURCE={self.source}`")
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
                check(body, ctype)  # raises before anything is kept
                self.fetched[url] = (body, {"fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                            "sha256": hashlib.sha256(body).hexdigest(), "byte_size": len(body),
                                            "content_type": ctype})
                self.used.add(url)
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
