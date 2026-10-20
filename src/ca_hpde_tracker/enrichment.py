"""Bounded rule enrichment after aggregation, before publishing output."""

import re
from datetime import date
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .cache import Cache
from .config import Settings
from .extraction.openai import Extractor
from .extraction.rules import RULES_VERSION, RuleEnricher, rules_policy_key
from .fetch import FetchDocument, Fetcher
from .models import Event, RulesReport, utcnow
from .repository import Repository
from .rules import event_fingerprint
from .sources.registry import SOURCE_TYPES
from .urls import validate_public_url


async def collect_rule_documents(
    event: Event, fetcher: Fetcher, settings: Settings, *, refresh: bool
) -> tuple[list[FetchDocument], list[str]]:
    root = event.registration_url or event.details_url
    if not root:
        return [], ["No public event detail URL is available"]
    warnings: list[str] = []
    try:
        main = await fetcher.fetch(root, refresh=refresh)
    except Exception as exc:
        return [], [f"Event details could not be read ({type(exc).__name__})"]
    documents = [main]
    if main.mime not in {"text/html", "application/xhtml+xml"}:
        return documents, warnings
    soup = BeautifulSoup(main.content, "html.parser")
    for node in soup.select("nav,footer,header"):
        node.decompose()
    links = []
    for anchor in soup.select("a[href]"):
        href = str(anchor.get("href", ""))
        descriptor = anchor.get_text(" ", strip=True) + " " + href
        if not re.search(
            r"run[-_ /]?groups?|passing|driver.{0,20}(?:requirement|eligibility)|experience.{0,15}levels?|\brules\b",
            descriptor,
            re.I,
        ):
            continue
        try:
            url = validate_public_url(urljoin(main.final_url or main.url, href))
        except ValueError:
            continue
        if urlsplit(url).hostname not in fetcher.allowed_hosts or url in links or url == root:
            continue
        links.append(url)
    if len(links) > settings.rules_max_links:
        warnings.append("Only the first linked rule pages were checked")
    for url in links[: settings.rules_max_links]:
        try:
            documents.append(await fetcher.fetch(url, refresh=refresh))
        except Exception as exc:
            warnings.append(f"A linked rules page could not be read ({type(exc).__name__})")
    return documents, warnings


def invalidate_changed_rules(event: Event, cache: Cache, settings: Settings | None = None) -> None:
    if event.rules.schema_version and event.rules.schema_version != RULES_VERSION:
        event.rules = RulesReport(
            warnings=["Rule extraction changed; prior claims need rechecking"]
        )
        return
    if (
        settings is not None
        and event.rules.schema_version == RULES_VERSION
        and event.rules.policy_key != rules_policy_key(settings)
    ):
        event.rules = RulesReport(
            warnings=["Rule verification settings changed; prior claims need rechecking"]
        )
        return
    for url, digest in event.rules.documents.items():
        current = cache.get_document(url)
        if current and current.digest != digest:
            event.rules = RulesReport(
                warnings=["A source changed; passing rules and requirements need rechecking"]
            )
            return


def rules_are_current(event: Event, cache: Cache, settings: Settings) -> bool:
    report = event.rules
    if (
        report.status == "unverified"
        or report.retryable
        or report.policy_key != rules_policy_key(settings)
        or report.schema_version != RULES_VERSION
        or report.event_fingerprint != event_fingerprint(event)
        or not report.documents
    ):
        return False
    for url, digest in report.documents.items():
        doc = cache.get_document(url)
        if (
            doc is None
            or doc.digest != digest
            or (utcnow() - doc.fetched_at).total_seconds() >= settings.cache_ttl
        ):
            return False
    return True


async def enrich_events(
    repository: Repository, extractor: Extractor, settings: Settings, *, today: date, refresh: bool
) -> None:
    if not settings.openai_key or settings.enrichment_max_events == 0:
        return
    allowed_hosts = {host for source in SOURCE_TYPES for host in source.allowed_hosts}
    enricher = RuleEnricher(extractor)
    attempts = 0
    async with Fetcher(settings, extractor.cache, allowed_hosts) as fetcher:
        for event in sorted(
            repository.list_events(), key=lambda e: (e.start_date, e.organizer, e.event_id)
        ):
            if event.cancelled or event.end_date < today or event.unconfirmed:
                continue
            if not refresh and rules_are_current(event, extractor.cache, settings):
                continue
            if (
                attempts >= settings.enrichment_max_events
                or extractor.budget.calls >= settings.llm_max_calls
            ):
                break
            documents, warnings = await collect_rule_documents(
                event, fetcher, settings, refresh=refresh
            )
            report = await enricher.enrich(event, documents)
            report.warnings.extend(warnings)
            if warnings and report.status in {"verified", "not_found"}:
                report.status = "partial"
            # Keep a previously quoted report through transient API failures; changed
            # source hashes are still invalidated at the publication boundary below.
            if report.status != "unverified" or event.rules.status == "unverified":
                repository.save_rules(event, report)
            attempts += 1
