"""Bounded HTTP access pinned to public IPs, retaining original TLS SNI."""

import asyncio
import hashlib
import ipaddress
import socket
import time
import ssl
from importlib.resources import files
from datetime import datetime
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from pydantic import Field

from .cache import Cache
from .config import Settings
from .models import Model, utcnow
from .urls import validate_public_url

USER_AGENT = "ca-hpde-tracker/0.1 (+local personal schedule; cached 12h)"


def build_tls_context():
    context = ssl.create_default_context()
    # Official GoDaddy G2 intermediate, fingerprint checked against its HTTPS
    # repository. Completes the chain omitted by Track Night's origin server.
    context.load_verify_locations(
        cadata=files("ca_hpde_tracker").joinpath("certs/gdig2.pem").read_text()
    )
    return context


class FetchDocument(Model):
    url: str
    content: bytes
    fetched_at: datetime = Field(default_factory=utcnow)
    final_url: str = ""
    mime: str = "text/html"
    stale: bool = False
    status: int = 200
    etag: str | None = None
    last_modified: str | None = None

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.content).hexdigest()


class FetchFailure(RuntimeError):
    pass


async def resolve_public(host: str) -> str:
    answers = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    addresses = [answer[4][0] for answer in answers]
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise FetchFailure("Host resolved to a non-public address")
    return str(addresses[0])


class Fetcher:
    def __init__(
        self,
        settings: Settings,
        cache: Cache,
        allowed_hosts: set[str],
        *,
        transport=None,
        resolver=resolve_public,
        clock=utcnow,
    ):
        self.settings, self.cache, self.allowed_hosts = settings, cache, allowed_hosts
        self.resolver, self.clock = resolver, clock
        self.client = httpx.AsyncClient(
            transport=transport,
            timeout=settings.timeout,
            follow_redirects=False,
            trust_env=False,
            verify=build_tls_context(),
            headers={"User-Agent": USER_AGENT},
        )
        self.locks: dict[str, asyncio.Lock] = {}
        self.last: dict[str, float] = {}
        self.host_delays: dict[str, float] = {}
        self.robots: dict[str, RobotFileParser] = {}
        self.bytes = 0
        self.requests = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.client.aclose()

    def check_url(self, url: str) -> str:
        try:
            url = validate_public_url(url)
        except ValueError as exc:
            raise FetchFailure(str(exc)) from exc
        if urlsplit(url).hostname not in self.allowed_hosts:
            raise FetchFailure("URL host is outside this source's allowlist")
        return url

    async def _request(self, url: str, headers: dict[str, str]) -> httpx.Response:
        url = self.check_url(url)
        host = urlsplit(url).hostname or ""
        lock = self.locks.setdefault(host, asyncio.Lock())
        async with lock:
            await asyncio.sleep(
                max(
                    0,
                    max(self.settings.host_interval, self.host_delays.get(host, 0))
                    - (time.monotonic() - self.last.get(host, 0)),
                )
            )
            ip = await self.resolver(host)
            if not ipaddress.ip_address(ip).is_global:
                raise FetchFailure("Non-public resolved address")
            self.last[host] = time.monotonic()
            self.requests += 1
            if self.requests > (self.settings.max_pages + self.settings.max_details + 10) * 3:
                raise FetchFailure("Source request budget exhausted")
            # Pin the actual connection, not just a preliminary DNS lookup.
            target = httpx.URL(url).copy_with(host=ip)
            async with self.client.stream(
                "GET",
                target,
                headers={**headers, "Host": host},
                extensions={"sni_hostname": host},
            ) as response:
                chunks = bytearray()
                async for chunk in response.aiter_bytes():
                    chunks.extend(chunk)
                    self.bytes += len(chunk)
                    if (
                        len(chunks) > self.settings.max_bytes
                        or self.bytes > self.settings.source_bytes
                    ):
                        raise FetchFailure("Document or source byte budget exceeded")
                decoded_headers = dict(response.headers)
                decoded_headers.pop("content-encoding", None)
                decoded_headers.pop("content-length", None)
                return httpx.Response(
                    response.status_code, headers=decoded_headers, content=bytes(chunks)
                )

    async def _robots(self, url: str) -> None:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self.robots:
            robots_url = origin + "/robots.txt"
            cached = self.cache.get_document(robots_url)
            if (
                cached
                and (self.clock() - cached.fetched_at).total_seconds() < self.settings.cache_ttl
            ):
                status, text = cached.status, cached.content.decode(errors="replace")
            else:
                response = await self._request(robots_url, {})
                status, text = response.status_code, response.text
                if status not in {200, 404, 410}:
                    raise FetchFailure(f"Robots policy unavailable (HTTP {status}); deferred")
                self.cache.put_document(
                    FetchDocument(
                        url=robots_url,
                        content=response.content,
                        status=status,
                        fetched_at=self.clock(),
                    )
                )
            parser = RobotFileParser()
            parser.parse(text.splitlines() if status == 200 else [])
            self.robots[origin] = parser
            self.host_delays[parts.hostname or ""] = float(
                parser.crawl_delay(USER_AGENT) or parser.crawl_delay("*") or 0
            )
        if not self.robots[origin].can_fetch(USER_AGENT, url):
            raise FetchFailure("Access disallowed by robots.txt")

    async def fetch(
        self, url: str, *, refresh: bool = False, offline: bool = False
    ) -> FetchDocument:
        url = self.check_url(url)
        cached = self.cache.get_document(url)
        fresh = (
            cached and (self.clock() - cached.fetched_at).total_seconds() < self.settings.cache_ttl
        )
        if offline:
            if cached:
                return cached.model_copy(update={"stale": not bool(fresh)})
            raise FetchFailure("offline: no cached document")
        if cached and fresh and not refresh:
            return cached
        headers = {}
        if cached:
            if cached.etag:
                headers["If-None-Match"] = cached.etag
            if cached.last_modified:
                headers["If-Modified-Since"] = cached.last_modified
        current = url
        try:
            for _ in range(6):
                await self._robots(current)
                for attempt in range(self.settings.retries + 1):
                    try:
                        response = await self._request(current, headers)
                    except (httpx.TransportError, OSError) as exc:
                        if attempt == self.settings.retries:
                            raise FetchFailure(f"Transport failure: {type(exc).__name__}") from exc
                        await asyncio.sleep(2**attempt)
                        continue
                    if response.status_code in {429, 503}:
                        # Deferring honors arbitrary numeric/date Retry-After without long sleeps.
                        if response.headers.get("retry-after") or attempt == self.settings.retries:
                            raise FetchFailure(
                                f"Source throttled (HTTP {response.status_code}); retry later"
                            )
                        await asyncio.sleep(2**attempt)
                        continue
                    break
                if response.status_code == 304 and cached:
                    doc = cached.model_copy(update={"fetched_at": self.clock(), "stale": False})
                    self.cache.put_document(doc)
                    return doc
                if response.status_code in {301, 302, 303, 307, 308}:
                    current = self.check_url(urljoin(current, response.headers.get("location", "")))
                    headers = {}
                    continue
                if response.status_code != 200:
                    raise FetchFailure(f"HTTP {response.status_code}")
                doc = FetchDocument(
                    url=url,
                    final_url=current,
                    content=response.content,
                    mime=response.headers.get("content-type", "text/html").split(";")[0],
                    fetched_at=self.clock(),
                    etag=response.headers.get("etag"),
                    last_modified=response.headers.get("last-modified"),
                )
                self.cache.put_document(doc)
                return doc
            raise FetchFailure("Redirect limit exceeded")
        except (httpx.HTTPError, OSError, ValueError) as exc:
            raise FetchFailure(f"Fetch failed: {type(exc).__name__}") from exc

    async def render(self, url: str) -> FetchDocument:
        self.check_url(url)
        raise FetchFailure(
            "Browser rendering unavailable: use public HTML, JSON, PDF or image schedules"
        )
