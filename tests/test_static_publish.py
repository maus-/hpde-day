from datetime import date
import stat


async def test_public_build_is_readable_without_exposing_project(
    tmp_path, event_factory, monkeypatch
):
    from ca_hpde_tracker import publish
    from ca_hpde_tracker.repository import Repository
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.sources.base import SourceResult

    settings = Settings(cache_dir=tmp_path / "cache")
    repo = Repository(settings.cache_dir / "events.sqlite3")
    repo.apply_source(
        SourceResult(source_id="a", complete=True), [event_factory(observation_keys=["a:1"])], []
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(publish, "california_today", lambda: date(2026, 10, 19))
    await publish.publish(settings)
    assert set(p.name for p in (tmp_path / "public").iterdir()) == {
        "index.html",
        "hpde_california.ics",
    }
    assert (tmp_path / "public/index.html").stat().st_mode & stat.S_IROTH
    assert "Rule verification settings changed" not in (tmp_path / "public/index.html").read_text()


async def test_public_build_carries_the_configured_counter(tmp_path, event_factory, monkeypatch):
    from ca_hpde_tracker import publish
    from ca_hpde_tracker.repository import Repository
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.sources.base import SourceResult

    settings = Settings(cache_dir=tmp_path / "cache", goatcounter_site="trackdays")
    repo = Repository(settings.cache_dir / "events.sqlite3")
    repo.apply_source(
        SourceResult(source_id="a", complete=True), [event_factory(observation_keys=["a:1"])], []
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(publish, "california_today", lambda: date(2026, 10, 19))
    await publish.publish(settings)
    html = (tmp_path / "public/index.html").read_text()
    assert 'data-count="https://trackdays.goatcounter.com/count"' in html
