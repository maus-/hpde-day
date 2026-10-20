from ca_hpde_tracker.config import Settings
from ca_hpde_tracker.fetch import FetchDocument


async def test_only_linked_allowlisted_rule_pages_are_read(event_factory):
    from ca_hpde_tracker.enrichment import collect_rule_documents

    root = "https://example.com/event"

    class Fetcher:
        allowed_hosts = {"example.com"}

        async def fetch(self, url, **kwargs):
            if url == root:
                return FetchDocument(
                    url=url,
                    content=b'<main><a href="/groups">Run groups and passing rules</a><a href="http://127.0.0.1/rules">Rules</a><a href="/shop">Shop</a><a href="https://other.example/rules">Rules</a></main>',
                )
            assert url == "https://example.com/groups"
            return FetchDocument(url=url, content=b"Green group: point-by required.")

    docs, warnings = await collect_rule_documents(
        event_factory(details_url=root), Fetcher(), Settings(), refresh=False
    )
    assert [d.url for d in docs] == [root, "https://example.com/groups"]


def test_changed_source_invalidates_published_rule_filters(tmp_path, event_factory):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.models import DrivingGroup, RulesReport
    from ca_hpde_tracker.enrichment import invalidate_changed_rules

    cache = Cache(tmp_path)
    old = FetchDocument(url="https://example.com/rules", content=b"Point-by required")
    event = event_factory(
        rules=RulesReport(
            status="verified",
            groups=[DrivingGroup(name="Green", point_by="required")],
            documents={old.url: old.digest},
        )
    )
    cache.put_document(FetchDocument(url=old.url, content=b"Rules changed"))
    invalidate_changed_rules(event, cache)
    assert event.rules.status == "unverified"
    assert event.rules.groups == []
