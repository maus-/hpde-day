from datetime import UTC, datetime, timedelta

import httpx
import pytest


async def public_resolver(host):
    return "93.184.216.34"


async def test_cache_offline_and_conditional(tmp_path):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.fetch import Fetcher

    requests = []

    def handler(request):
        assert request.extensions["sni_hostname"] == "example.com"
        requests.append(request)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        if request.headers.get("if-none-match"):
            return httpx.Response(304)
        return httpx.Response(200, text="calendar", headers={"etag": "one"})

    now = [datetime(2026, 10, 19, tzinfo=UTC)]
    cache = Cache(tmp_path)
    async with Fetcher(
        Settings(host_interval=0),
        cache,
        {"example.com"},
        transport=httpx.MockTransport(handler),
        resolver=public_resolver,
        clock=lambda: now[0],
    ) as fetcher:
        assert (await fetcher.fetch("https://example.com/events")).content == b"calendar"
        count = len(requests)
        assert not (await fetcher.fetch("https://example.com/events")).stale
        assert len(requests) == count
        now[0] += timedelta(hours=13)
        assert (await fetcher.fetch("https://example.com/events", offline=True)).stale
        assert len(requests) == count
        assert (await fetcher.fetch("https://example.com/events")).content == b"calendar"
        assert requests[-1].headers["if-none-match"] == "one"


@pytest.mark.parametrize("mode", ["robots", "private", "oversize", "redirect", "throttle"])
async def test_access_limits_keep_old_cache(tmp_path, mode):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.fetch import Fetcher, FetchFailure

    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(
                200,
                text="User-agent: *\nDisallow: /events"
                if mode == "robots"
                else "User-agent: *\nAllow: /",
            )
        if mode == "redirect":
            return httpx.Response(302, headers={"location": "http://127.0.0.1/"})
        if mode == "throttle":
            return httpx.Response(429, headers={"retry-after": "3600"})
        return httpx.Response(200, content=b"x" * 200)

    async def resolver(host):
        return "127.0.0.1" if mode == "private" else "93.184.216.34"

    async with Fetcher(
        Settings(host_interval=0, max_bytes=100),
        Cache(tmp_path),
        {"example.com"},
        transport=httpx.MockTransport(handler),
        resolver=resolver,
    ) as fetcher:
        with pytest.raises(FetchFailure):
            await fetcher.fetch("https://example.com/events")


async def test_offline_miss_no_network(tmp_path):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.fetch import Fetcher, FetchFailure

    def handler(request):
        pytest.fail("offline network access")

    async with Fetcher(
        Settings(), Cache(tmp_path), {"example.com"}, transport=httpx.MockTransport(handler)
    ) as fetcher:
        with pytest.raises(FetchFailure, match="offline"):
            await fetcher.fetch("https://example.com/", offline=True)


async def test_compressed_pages_are_decoded_once(tmp_path):
    import gzip
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.fetch import Fetcher

    def handler(request):
        text = b"User-agent: *\nAllow: /" if request.url.path == "/robots.txt" else b"schedule"
        return httpx.Response(
            200, content=gzip.compress(text), headers={"content-encoding": "gzip"}
        )

    async with Fetcher(
        Settings(host_interval=0),
        Cache(tmp_path),
        {"example.com"},
        transport=httpx.MockTransport(handler),
        resolver=public_resolver,
    ) as fetcher:
        assert (await fetcher.fetch("https://example.com/events")).content == b"schedule"
