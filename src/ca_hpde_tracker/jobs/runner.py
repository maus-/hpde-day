"""User-invoked bounded coordinator; queued stages resume across CLI runs."""

import asyncio
import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path

from ..enrichment import collect_rule_documents
from ..extraction.event_facts import ExtractionBundle, extract_event_facts, VERSION
from ..extraction.classify import classify_artifact
from ..extraction.rules import rules_policy_key
from ..facts.models import ResolvedEventFacts, ResolvedFact
from ..facts.resolve import merge_event_facts
from ..facts.prices import extract_money, project_entry_price
from ..fact_store import FactStore
from ..fetch import Fetcher
from ..models import DrivingGroup, RulesReport, Event
from ..policies.models import PolicyVersion, PolicyBinding
from ..policies.store import PolicyStore
from ..policies.service import inherit_groups
from ..rules import event_fingerprint
from ..sources.registry import SOURCE_TYPES
from ..storage import Database
from .models import JobSpec, WorkResult, JobRecord
from .store import JobStore


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def policy_config(settings):
    return digest([VERSION, settings.rules_model, rules_policy_key(settings)])


def supersede_outdated(store, settings):
    by_owner: dict[str, set[str]] = {}
    for job in store.list_current():
        expected = (
            VERSION + settings.rules_model
            if job.kind in {"extract_policy", "normalize_event"}
            else policy_config(settings)
        )
        by_owner.setdefault(job.owner, set())
        if job.config_version == expected:
            by_owner[job.owner].add(job.id)
    for owner, valid in by_owner.items():
        store.supersede_owner(owner, valid)


def classify_job(spec, artifact, settings, *, dependencies=None):
    return JobSpec(
        kind="corroborate_fields",
        owner=spec.owner,
        input_key=spec.id,
        config_version=policy_config(settings),
        dependencies=dependencies or [spec.id],
        priority=spec.priority,
        inputs={
            "artifact": spec.id,
            "event": spec.inputs["event"],
            "policy": spec.inputs.get("policy", False),
            "policy_specs": spec.inputs.get("policy_specs", []),
        },
    )


async def heartbeat(store, lease):
    while True:
        await asyncio.sleep(60)
        if not store.renew(lease, now=datetime.now(UTC)):
            return


async def enrich_retained(
    repository, extractor, settings, *, today: date, refresh: bool, retry=False
):
    store = JobStore(repository.database)
    supersede_outdated(store, settings)
    events = [
        e
        for e in repository.list_events()
        if e.end_date >= today
        and not e.cancelled
        and not e.unconfirmed
        and (not settings.sources or set(settings.sources) & set(e.source_ids))
    ]
    now = datetime.now(UTC)
    if retry:
        store.retry_selected(None, now=now, include_access_blocked=True)
    for job in store.list_current():
        if job.status == "blocked" and job.reason == "key_missing" and settings.openai_key:
            store.retry_selected([job.owner], now=now)
    # Content hash plus context lets one unchanged root reuse its extraction across runs.
    for event in sorted(events, key=lambda e: (e.start_date, e.event_id)):
        root = event.registration_url or event.details_url or ""
        cached = extractor.cache.get_document(root)
        version = cached.digest if cached else "unfetched"
        expired = not cached or (now - cached.fetched_at).total_seconds() >= settings.cache_ttl
        freshness = str(int(now.timestamp()) // settings.cache_ttl) if expired or refresh else ""
        spec = JobSpec(
            kind="refresh_documents",
            owner=event.event_id,
            input_key=digest([event_fingerprint(event), version, freshness]),
            config_version=policy_config(settings),
            priority=0,
            inputs={"event": event.model_dump(mode="json")},
        )
        store.enqueue(spec, now=now)
    hosts = {h for source in SOURCE_TYPES for h in source.allowed_hosts}
    claims = 0
    attempted_events: set[str] = set()
    async with Fetcher(settings, extractor.cache, hosts) as fetcher:
        while claims < settings.enrichment_max_claims:
            lease = store.claim_next(
                now=datetime.now(UTC),
                worker_id="cli",
                allowed_owners={e.event_id for e in events} | {e.organizer for e in events},
            )
            if lease is None:
                break
            claims += 1
            task = asyncio.create_task(heartbeat(store, lease))
            try:
                spec = lease.job
                event = Event.model_validate(spec.inputs["event"])
                if spec.kind == "refresh_documents":
                    if (
                        len(attempted_events) >= settings.enrichment_max_events
                        and event.event_id not in attempted_events
                    ):
                        store.defer(lease, "event_limit", now=datetime.now(UTC))
                        break
                    attempted_events.add(event.event_id)
                    docs, warnings = await collect_rule_documents(
                        event, fetcher, settings, refresh=refresh
                    )
                    if not docs:
                        store.fail(lease, "source_unavailable", now=datetime.now(UTC))
                        continue
                    policies = []
                    children = []
                    for doc in docs[1:]:
                        pspec = JobSpec(
                            kind="extract_policy",
                            owner="policy:" + event.organizer + ":" + doc.url,
                            input_key=doc.digest,
                            config_version=VERSION + settings.rules_model,
                            priority=10,
                            inputs={
                                "event": event.model_dump(mode="json"),
                                "policy": True,
                                "urls": [doc.url],
                                "hashes": {doc.url: doc.digest},
                            },
                        )
                        cjob = classify_job(pspec, None, settings)
                        children.extend([pspec, cjob])
                        policies.append(
                            {
                                "extract": pspec.id,
                                "classify": cjob.id,
                                "url": doc.url,
                                "hash": doc.digest,
                            }
                        )
                    rootdoc = docs[0]
                    es = JobSpec(
                        kind="normalize_event",
                        owner=event.event_id,
                        input_key=digest([event_fingerprint(event), rootdoc.digest]),
                        config_version=VERSION + settings.rules_model,
                        priority=10,
                        inputs={
                            "event": event.model_dump(mode="json"),
                            "urls": [rootdoc.url],
                            "hashes": {rootdoc.url: rootdoc.digest},
                            "policy_specs": policies,
                        },
                    )
                    cj = classify_job(es, None, settings)
                    children.extend([es, cj])
                    store.commit_result(
                        lease,
                        WorkResult(
                            payload={
                                "documents": {d.url: d.digest for d in docs},
                                "warnings": warnings,
                            },
                            children=children,
                        ),
                        now=datetime.now(UTC),
                    )
                elif spec.kind in {"normalize_event", "extract_policy"}:
                    if not settings.openai_key:
                        store.block(lease, "key_missing", now=datetime.now(UTC))
                        continue
                    docs = [extractor.cache.get_document(u) for u in spec.inputs["urls"]]
                    if any(
                        d is None or d.digest != spec.inputs["hashes"][d.url]
                        for d in docs
                        if d is not None
                    ) or any(d is None for d in docs):
                        store.block(lease, "source_changed", now=datetime.now(UTC))
                        continue
                    context = (
                        {"organizer": event.organizer}
                        if spec.inputs.get("policy")
                        else {
                            k: str(getattr(event, k))
                            for k in [
                                "title",
                                "organizer",
                                "start_date",
                                "end_date",
                                "track_canonical",
                                "track_config",
                            ]
                        }
                    )
                    artifact = await extract_event_facts(
                        ExtractionBundle(
                            documents=docs, context=context, policy=spec.inputs.get("policy", False)
                        ),
                        extractor=extractor,
                    )
                    if artifact.get("deferred"):
                        if not settings.openai_key:
                            store.block(lease, "key_missing", now=datetime.now(UTC))
                        else:
                            store.defer(lease, "budget", now=datetime.now(UTC))
                        break
                    if artifact.get("error"):
                        store.commit_result(
                            lease,
                            WorkResult(payload=artifact, disposition="review"),
                            now=datetime.now(UTC),
                        )
                        continue
                    store.commit_result(lease, WorkResult(payload=artifact), now=datetime.now(UTC))
                elif spec.kind == "corroborate_fields":
                    artifact = store.result(spec.inputs["artifact"])
                    if not artifact or artifact.get("error"):
                        store.commit_result(
                            lease,
                            WorkResult(
                                payload={"review": True, "complete": False}, disposition="review"
                            ),
                            now=datetime.now(UTC),
                        )
                        continue
                    result = await classify_artifact(
                        artifact,
                        event,
                        extractor=extractor,
                        force=spec.inputs.get("force_classification", False),
                    )
                    if result.get("deferred"):
                        store.defer(lease, "budget", now=datetime.now(UTC))
                        break
                    result["policy_specs"] = spec.inputs.get("policy_specs", [])
                    result["context_key"] = event_fingerprint(event)
                    result["policy"] = spec.inputs.get("policy", False)
                    store.commit_result(
                        lease,
                        WorkResult(
                            payload=result,
                            disposition="review" if result.get("review") else "success",
                        ),
                        now=datetime.now(UTC),
                    )
                else:
                    store.commit_result(lease, WorkResult(), now=datetime.now(UTC))
            except Exception as exc:
                code = getattr(exc, "status_code", None)
                if code in {400, 401, 403, 404}:
                    store.block(lease, "access_denied", now=datetime.now(UTC))
                else:
                    store.fail(
                        lease,
                        type(exc).__name__,
                        now=datetime.now(UTC),
                        retry_after=getattr(exc, "retry_after", None),
                    )
            finally:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
    publish_completed(repository, extractor.cache, settings, today=today)


def artifact_current(result, cache):
    return bool(result.get("documents")) and all(
        (doc := cache.get_document(url)) is not None and doc.digest == hash_
        for url, hash_ in result["documents"].items()
    )


def publish_completed(repository, cache, settings, *, today):
    store = JobStore(repository.database)
    policies = PolicyStore(repository.database)
    facts = FactStore(repository.database)
    jobs = store.list_current()
    by_id = {j.id: j for j in jobs}
    for event in repository.list_events():
        extraction_jobs = [
            j
            for j in jobs
            if j.owner == event.event_id
            and j.kind == "normalize_event"
            and j.status == "completed"
            and j.config_version == VERSION + settings.rules_model
        ]
        for ejob in sorted(extraction_jobs, key=lambda j: j.created, reverse=True):
            artifact = store.result(ejob.id) or {}
            if not artifact_current(artifact, cache) or event_fingerprint(
                Event.model_validate(ejob.inputs["event"])
            ) != event_fingerprint(event):
                continue
            money = [
                offer
                for url, text in artifact.get("texts", {}).items()
                for offer in extract_money(text, url)
            ]
            price = project_entry_price(money)
            if price.amount is not None:
                evidence = [e for offer in price.offers for e in offer.evidence]
                for proof in evidence:
                    proof.content_hash = artifact["documents"][proof.url]
                    proof.fetched_at = datetime.fromisoformat(artifact["checked_at"])
                current = ResolvedEventFacts(
                    context=event_fingerprint(event),
                    documents=artifact["documents"],
                    fields={
                        "price": ResolvedFact(
                            state="published",
                            value={
                                "amount": str(price.amount),
                                "basis": price.basis,
                                "conditions": price.conditions,
                                "is_floor": price.is_floor,
                            },
                            provenance=evidence,
                            checked_at=artifact.get("checked_at"),
                            reason="labeled_driver_entry",
                        )
                    },
                )
                event.facts = merge_event_facts(event.facts, current)
                facts.save(event.event_id, event.facts)
            break
        completed = [
            j
            for j in jobs
            if j.owner == event.event_id
            and j.kind == "corroborate_fields"
            and j.status == "completed"
            and j.config_version == policy_config(settings)
        ]
        for job in sorted(completed, key=lambda j: j.created, reverse=True):
            result = store.result(job.id) or {}
            if result.get("context_key") != event_fingerprint(event) or not artifact_current(
                result, cache
            ):
                continue
            groups = [DrivingGroup.model_validate(g) for g in result.get("groups", [])]
            links = []
            manifest = dict(result["documents"])
            for p in result.get("policy_specs", []):
                pj = by_id.get(p["classify"])
                pr = store.result(p["classify"]) or {}
                if (
                    not pj
                    or pj.status != "completed"
                    or pj.config_version != policy_config(settings)
                    or not artifact_current(pr, cache)
                ):
                    continue
                policy = PolicyVersion(
                    organizer_id=event.organizer,
                    url=p["url"],
                    content_hash=p["hash"],
                    semantic_version=policy_config(settings),
                    groups=[DrivingGroup.model_validate(g) for g in pr.get("groups", [])],
                    complete=pr.get("complete", False),
                )
                binding = PolicyBinding(
                    event_id=event.event_id,
                    policy_id=policy.policy_id,
                    event_context=event_fingerprint(event),
                    event_url=event.details_url or event.registration_url or "",
                    link_quote="Explicit rule link in event document",
                    offered_groups=list(result.get("offered_groups", {})),
                    group_quotes=result.get("offered_groups", {}),
                )
                policies.put_version(policy)
                policies.put_binding(binding)
                groups = inherit_groups(event, policy, binding, groups)
                links.append(p["url"])
                manifest.update(pr.get("documents", {}))
            price_fact: ResolvedFact = ResolvedFact.model_validate(result.get("price", {}))
            resolved_fields: dict[str, ResolvedFact] = {
                key: ResolvedFact.model_validate(value)
                for key, value in result.get("fields", {}).items()
            }
            resolved_fields["price"] = price_fact
            f = ResolvedEventFacts(
                context=event_fingerprint(event),
                fields=resolved_fields,
                groups=[g.model_dump(mode="json") for g in groups],
                documents=manifest,
                policy_links=links,
            )
            facts.save(event.event_id, merge_event_facts(event.facts, f))
            repository.save_rules(
                event,
                RulesReport(
                    schema_version="queue-1",
                    policy_key=policy_config(settings),
                    event_fingerprint=event_fingerprint(event),
                    groups=groups,
                    checked_at=result.get("checked_at"),
                    documents=manifest,
                    status="partial"
                    if result.get("review")
                    else "verified"
                    if groups
                    else "not_found",
                    warnings=result.get("warnings", []),
                    verification="Source facts",
                ),
            )
            break


def enrichment_status(path: Path, *, today=None):
    today = today or datetime.now(UTC).date()
    db = Database(path, readonly=True)
    try:
        with db.connection() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            events = [
                Event.model_validate_json(r[0]) for r in conn.execute("SELECT payload FROM events")
            ]
            if version < 3:
                return {
                    "eligible_events": len(events),
                    "checked_events": 0,
                    "pending_events": len(events),
                    "migration_pending": True,
                }
            rows = conn.execute("SELECT event_id,payload FROM resolved_facts").fetchall()
    except FileNotFoundError:
        return {"eligible_events": 0, "checked_events": 0, "pending_events": 0, "jobs": {}}
    eligible = {e.event_id for e in events if e.end_date >= today and not e.cancelled}
    jobs = JobStore(db).list_current()
    counts: dict[str, int] = {}
    for j in jobs:
        counts[j.status] = counts.get(j.status, 0) + 1
    contexts = {e.event_id: event_fingerprint(e) for e in events}
    latest: dict[str, JobRecord] = {}
    for j in jobs:
        if (
            j.owner in eligible
            and j.kind == "corroborate_fields"
            and (j.owner not in latest or latest[j.owner].created < j.created)
        ):
            latest[j.owner] = j
    checked = set()
    for j in latest.values():
        result = JobStore(db).result(j.id) or {}
        if (
            j.status == "completed"
            and j.disposition == "success"
            and result.get("complete")
            and result.get("context_key") == contexts[j.owner]
        ):
            dependencies = result.get("policy_specs", [])
            if all(
                any(
                    p.id == dep["classify"]
                    and p.status == "completed"
                    and p.disposition == "success"
                    for p in jobs
                )
                for dep in dependencies
            ):
                checked.add(j.owner)
    return {
        "eligible_events": len(eligible),
        "checked_events": len(checked),
        "pending_events": len(eligible - checked),
        "jobs": counts,
        "published_prices": sum(
            json.loads(payload).get("fields", {}).get("price", {}).get("state") == "published"
            for owner, payload in rows
            if owner in eligible
        ),
        "policy_versions": len(PolicyStore(db).versions()),
    }
