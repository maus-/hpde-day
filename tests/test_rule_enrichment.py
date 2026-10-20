from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from ca_hpde_tracker.cache import Cache
from ca_hpde_tracker.config import Settings
from ca_hpde_tracker.fetch import FetchDocument

TEXT = "Thunderhill HPDE November 7-8, 2026. Green: all passes require a point-by on designated straights. Entry requires 5 prior track days."
URL = "https://example.com/event"


def payload():
    return dict(
        groups=[
            dict(
                name="Green",
                point_by="required",
                passing_zones="straights",
                requirements=[
                    dict(
                        kind="minimum_track_days",
                        text="Entry requires 5 prior track days.",
                        minimum_track_days=5,
                    )
                ],
                evidence=[
                    dict(field=field, source_url=URL, quote=TEXT)
                    for field in ["name", "point_by", "passing_zones", "requirements"]
                ],
            )
        ]
    )


class Client:
    def __init__(
        self,
        content=None,
        decision="supported",
        confidence=0.99,
        fail_decisions=False,
        overrides=None,
    ):
        self.content = content or payload()
        self.decision, self.confidence, self.fail_decisions = decision, confidence, fail_decisions
        self.responses = self
        self.decisions = self
        self.calls = []
        self.overrides = overrides or {}

    async def parse(self, **kwargs):
        from ca_hpde_tracker.extraction.rules import RulesPayload

        assert "tools" not in kwargs
        self.calls.append("responses")
        return SimpleNamespace(
            status="completed", output_parsed=RulesPayload.model_validate(self.content), usage=None
        )

    async def create(self, **kwargs):
        assert kwargs["model"] == "gpt-6-luna"
        assert kwargs["questions"][0]["type"] == "choice"
        self.calls.append("decisions")
        if self.fail_decisions:
            raise RuntimeError("beta unavailable")
        return SimpleNamespace(
            answers=[
                SimpleNamespace(
                    type="choice",
                    name=q["name"],
                    choice=self.overrides.get(q["name"], self.decision),
                    confidence=self.confidence,
                )
                for q in kwargs["questions"]
            ],
            usage=None,
        )


async def test_enrichment_checks_evidence_then_decisions_and_reuses_content(
    tmp_path, event_factory
):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.rules import RuleEnricher

    client = Client()
    extractor = Extractor(
        Settings(openai_key="test", llm_max_calls=2), Cache(tmp_path), client=client
    )
    event = event_factory(details_url=URL)
    doc = FetchDocument(
        url=URL, content=TEXT.encode(), fetched_at=datetime(2026, 10, 19, tzinfo=UTC)
    )
    result = await RuleEnricher(extractor).enrich(event, [doc])
    assert result.status == "verified"
    assert result.groups[0].point_by == "required"
    assert result.groups[0].requirements[0].minimum_track_days == 5
    assert result.verification == "Responses + Decisions"
    tomorrow = doc.model_copy(update={"fetched_at": datetime(2026, 10, 20, tzinfo=UTC)})
    cached = await RuleEnricher(extractor).enrich(event, [tomorrow])
    assert cached.groups == result.groups
    assert client.calls == ["responses", "decisions"]
    assert cached.checked_at == tomorrow.fetched_at


@pytest.mark.parametrize(
    "decision,confidence", [("contradicted", 0.99), ("uncertain", 0.99), ("supported", 0.5)]
)
async def test_uncorroborated_rule_is_not_published(tmp_path, event_factory, decision, confidence):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.rules import RuleEnricher

    extractor = Extractor(
        Settings(openai_key="test"),
        Cache(tmp_path),
        client=Client(decision=decision, confidence=confidence),
    )
    result = await RuleEnricher(extractor).enrich(
        event_factory(), [FetchDocument(url=URL, content=TEXT.encode())]
    )
    assert result.groups == []
    assert result.status == "partial"
    assert result.warnings
    assert result.decision_answers[0]["choice"] == decision
    assert result.held_groups[0].name == "Green"


async def test_fabricated_quotes_cannot_be_published(tmp_path, event_factory):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.rules import RuleEnricher

    data = payload()
    for e in data["groups"][0]["evidence"]:
        e["quote"] = "Invented rules"
    client = Client(data)
    result = await RuleEnricher(
        Extractor(Settings(openai_key="test"), Cache(tmp_path), client=client)
    ).enrich(event_factory(), [FetchDocument(url=URL, content=TEXT.encode())])
    assert result.groups == []
    assert result.status == "partial"
    assert client.calls == ["responses"]


async def test_decisions_unavailable_holds_claims_with_warning(tmp_path, event_factory):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.rules import RuleEnricher

    result = await RuleEnricher(
        Extractor(Settings(openai_key="test"), Cache(tmp_path), client=Client(fail_decisions=True))
    ).enrich(event_factory(), [FetchDocument(url=URL, content=TEXT.encode())])
    assert result.groups == []
    assert result.held_groups[0].point_by == "required"
    assert result.warnings
    assert result.verification == "Responses (Decisions unavailable)"


async def test_missing_key_or_budget_never_publishes_old_beginner_inference(
    tmp_path, event_factory
):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.rules import RuleEnricher

    client = Client()
    result = await RuleEnricher(
        Extractor(Settings(llm_max_calls=0), Cache(tmp_path), client=client)
    ).enrich(event_factory(novice_friendly=True), [FetchDocument(url=URL, content=TEXT.encode())])
    assert result.status == "unverified"
    assert not result.groups
    assert client.calls == []


async def test_group_name_requires_matching_evidence_even_without_decisions(
    tmp_path, event_factory
):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.rules import RuleEnricher

    data = payload()
    data["groups"][0]["name"] = "Invented group"
    client = Client(data)
    result = await RuleEnricher(
        Extractor(
            Settings(openai_key="test", decisions_enabled=False), Cache(tmp_path), client=client
        )
    ).enrich(event_factory(), [FetchDocument(url=URL, content=TEXT.encode())])
    assert not result.groups


def test_rule_reports_survive_refresh_without_changing_uid(tmp_path, event_factory):
    from decimal import Decimal
    from ca_hpde_tracker.repository import Repository
    from ca_hpde_tracker.models import RulesReport, DrivingGroup
    from ca_hpde_tracker.rules import event_fingerprint
    from ca_hpde_tracker.sources.base import SourceResult

    repo = Repository(tmp_path / "events.sqlite3")
    event = event_factory(observation_keys=["a:1"], source_ids=["a"])
    source = SourceResult(source_id="a", complete=True)
    repo.apply_source(source, [event], [])
    event = repo.list_events()[0]
    report = RulesReport(
        status="verified",
        event_fingerprint=event_fingerprint(event),
        groups=[DrivingGroup(name="Green", point_by="required")],
    )
    repo.save_rules(event, report)
    repo.apply_source(source, [event.model_copy(update={"price_usd": Decimal(350)})], [])
    loaded = repo.list_events()[0]
    assert loaded.event_id == event.event_id
    assert loaded.rules.groups[0].point_by == "required"
    repo.apply_source(source, [event.model_copy(update={"track_config": "Different layout"})], [])
    assert repo.list_events()[0].rules.status == "unverified"


def test_full_event_dates_are_not_a_day_specific_restriction(event_factory):
    from datetime import date
    from ca_hpde_tracker.models import DrivingGroup
    from ca_hpde_tracker.extraction.rules import validate_group
    from ca_hpde_tracker.extraction.documents import prepare_document
    from ca_hpde_tracker.extraction.schemas import ExtractionContext

    doc = prepare_document(
        FetchDocument(url=URL, content=TEXT.encode()),
        ExtractionContext(source_id="test", document_url=URL, observed_date=date(2026, 10, 19)),
    )
    group = DrivingGroup.model_validate(payload()["groups"][0])
    group.applies_on = [date(2026, 11, 7), date(2026, 11, 8)]
    checked, warnings = validate_group(group, {URL: doc}, event_factory())
    assert checked is not None
    assert checked.applies_on == []
    group.applies_on = [date(2026, 11, 7)]
    assert validate_group(group, {URL: doc}, event_factory())[0] is None


async def test_bad_requirement_does_not_hide_supported_passing_rules(tmp_path, event_factory):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.rules import RuleEnricher

    client = Client(overrides={"group_0_requirement_0": "contradicted"})
    result = await RuleEnricher(
        Extractor(Settings(openai_key="test"), Cache(tmp_path), client=client)
    ).enrich(event_factory(), [FetchDocument(url=URL, content=TEXT.encode())])
    assert result.groups[0].point_by == "required"
    assert result.groups[0].requirements == []
    assert result.status == "partial"


@pytest.mark.parametrize(
    "kind,text",
    [
        ("no_prior_experience", "You do NOT need a track-oriented car."),
        ("prior_experience", "There will be two mandatory meetings."),
        ("instructor", "Optional coaching available."),
        ("no_prior_experience", "Previous track experience is required."),
        ("no_prior_experience", "Drivers must have prior experience."),
        ("no_prior_experience", "Not all experience levels are accepted."),
        ("minimum_track_days", "Suggested: around 10 track days."),
        ("prior_experience", "Prior track experience is optional."),
    ],
)
def test_requirement_classification_needs_relevant_language(event_factory, kind, text):
    from datetime import date
    from ca_hpde_tracker.models import DrivingGroup, DriverRequirement, Evidence
    from ca_hpde_tracker.extraction.rules import validate_group
    from ca_hpde_tracker.extraction.documents import prepare_document
    from ca_hpde_tracker.extraction.schemas import ExtractionContext

    raw = "Green: point-by required. " + text
    doc = prepare_document(
        FetchDocument(url=URL, content=raw.encode()),
        ExtractionContext(source_id="test", document_url=URL, observed_date=date(2026, 10, 19)),
    )
    group = DrivingGroup(
        name="Green",
        point_by="required",
        requirements=[DriverRequirement(kind=kind, text=text)],
        evidence=[
            Evidence(field=f, source_url=URL, quote=raw)
            for f in ["name", "point_by", "requirements"]
        ],
    )
    checked, warnings = validate_group(group, {URL: doc}, event_factory())
    assert checked.point_by == "required"
    assert not checked.requirements


@pytest.mark.parametrize(
    "text",
    [
        "No prior experience is required.",
        "Prior experience is not required.",
        "All experience levels are welcome.",
        "All drivers, regardless of experience level, are welcome.",
        "First-time drivers are welcome.",
    ],
)
def test_explicit_no_experience_requirement_remains_supported(text):
    from ca_hpde_tracker.extraction.rules import requirement_language_matches

    assert requirement_language_matches("no_prior_experience", text)


async def test_budget_held_check_retries_on_next_run(tmp_path, event_factory):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.rules import RuleEnricher
    from ca_hpde_tracker.enrichment import rules_are_current

    cache = Cache(tmp_path)
    doc = FetchDocument(url=URL, content=TEXT.encode())
    cache.put_document(doc)
    event = event_factory()
    first = Settings(openai_key="test", llm_max_calls=1)
    report = await RuleEnricher(Extractor(first, cache, client=Client())).enrich(event, [doc])
    event.rules = report
    second = Settings(openai_key="test", llm_max_calls=2)
    assert not rules_are_current(event, cache, second)
    recovered = await RuleEnricher(Extractor(second, cache, client=Client())).enrich(event, [doc])
    assert recovered.groups[0].point_by == "required"


async def test_changed_corroboration_policy_requires_recheck(tmp_path, event_factory):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.rules import RuleEnricher
    from ca_hpde_tracker.enrichment import rules_are_current

    cache = Cache(tmp_path)
    doc = FetchDocument(url=URL, content=TEXT.encode())
    cache.put_document(doc)
    event = event_factory()
    settings = Settings(openai_key="test", decisions_enabled=False)
    event.rules = await RuleEnricher(Extractor(settings, cache, client=Client())).enrich(
        event, [doc]
    )
    assert rules_are_current(event, cache, settings)
    assert not rules_are_current(event, cache, Settings(openai_key="test", decisions_enabled=True))
