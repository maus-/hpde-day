from concurrent.futures import ThreadPoolExecutor


def test_atomic_content_cache(tmp_path):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.models import utcnow

    doc = FetchDocument(url="https://example.com/", content=b"abc", fetched_at=utcnow())

    def write(_):
        Cache(tmp_path).put_document(doc)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(write, range(8)))
    assert Cache(tmp_path).get_document(doc.url).content == b"abc"


def test_lock_contention(tmp_path):
    import pytest

    from ca_hpde_tracker.cache import refresh_lock

    with refresh_lock(tmp_path), pytest.raises(RuntimeError, match="running"):
        with refresh_lock(tmp_path):
            pass
