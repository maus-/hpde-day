from datetime import UTC, datetime


def test_detail_absence_cannot_erase_other_document_price():
    from ca_hpde_tracker.facts.models import ResolvedFact, ResolvedEventFacts, FactEvidence
    from ca_hpde_tracker.facts.resolve import merge_event_facts

    listing = ResolvedEventFacts(
        fields={
            "price": ResolvedFact(
                state="published",
                value={"amount": "375", "basis": "day"},
                provenance=[
                    FactEvidence(
                        url="https://example.com/list", quote="$375", source_role="listing"
                    )
                ],
            )
        }
    )
    detail = ResolvedEventFacts(
        fields={"price": ResolvedFact(state="not_stated")},
        documents={"https://example.com/detail": "one"},
    )
    result = merge_event_facts(listing, detail)
    assert result.fields["price"].state == "published"
    assert result.fields["price"].value["amount"] == "375"


def test_speed_ventures_passenger_chip_is_not_entry():
    from ca_hpde_tracker.sources.speed_ventures import SpeedVentures
    from ca_hpde_tracker.fetch import FetchDocument

    html = b"""<div><h4>Buttonwillow Classic</h4><span style="white-space:nowrap">November 7, 2026</span><span>Passenger fee: $25</span><a class="absolutelink" href="Detail.aspx?id=1"></a></div>"""
    c = (
        SpeedVentures()
        .parse_document(
            FetchDocument(url="https://www.speedventures.com/events/Default.aspx", content=html)
        )
        .candidates[0]
    )
    assert c.price_usd is None
    assert c.money_observations == []


def test_floor_price_preserves_from_semantics(event_factory):
    from ca_hpde_tracker.facts.prices import extract_money, project_entry_price
    from ca_hpde_tracker.facts.models import ResolvedFact, ResolvedEventFacts
    from ca_hpde_tracker.projection import project_event

    price = project_entry_price(
        extract_money("Starting at $300 for members", "https://example.com/event")
    )
    assert price.is_floor
    facts = ResolvedEventFacts(
        fields={
            "price": ResolvedFact(
                state="published",
                value={
                    "amount": str(price.amount),
                    "basis": price.basis,
                    "conditions": price.conditions,
                    "is_floor": price.is_floor,
                },
            )
        }
    )
    assert project_event(event_factory(), facts, today=datetime.now(UTC).date())[
        "price_display"
    ].startswith("From $300")


def test_explicit_retry_marks_only_classification_cache_bypass(tmp_path):
    from ca_hpde_tracker.storage import Database
    from ca_hpde_tracker.jobs.models import JobSpec, WorkResult
    from ca_hpde_tracker.jobs.store import JobStore

    store = JobStore(Database(tmp_path / "db.sqlite3"))
    now = datetime.now(UTC)
    store.enqueue(JobSpec(kind="corroborate_fields", owner="one", input_key="one"), now=now)
    lease = store.claim_next(now=now, worker_id="a")
    store.commit_result(lease, WorkResult(disposition="review"), now=now)
    store.retry_selected(["one"], now=now)
    lease = store.claim_next(now=now, worker_id="b")
    assert lease.job.inputs["force_classification"] is True


def test_republication_recovers_discovery_price_from_raw_observation(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository
    from ca_hpde_tracker.facts.models import ResolvedEventFacts, ResolvedFact, FactEvidence
    from ca_hpde_tracker.fact_store import FactStore
    from ca_hpde_tracker.sources.base import SourceResult

    repo = Repository(tmp_path / "events.sqlite3")
    listing = ResolvedEventFacts(
        fields={
            "price": ResolvedFact(
                state="published",
                value={"amount": "375", "basis": "day"},
                provenance=[
                    FactEvidence(
                        url="https://example.com/list", quote="$375", source_role="listing"
                    )
                ],
            )
        }
    )
    event = event_factory(facts=listing, source_ids=["a"], observation_keys=["a:1"])
    repo.apply_source(SourceResult(source_id="a", complete=True), [event], [])
    FactStore(repo.database).save(
        event.event_id,
        ResolvedEventFacts(
            fields={"price": ResolvedFact(state="not_stated")},
            documents={"https://example.com/detail": "hash"},
        ),
    )
    assert repo.list_events()[0].price_usd == 375
