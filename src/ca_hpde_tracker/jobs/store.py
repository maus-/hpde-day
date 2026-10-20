import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from .models import JobRecord, JobLease


class JobStore:
    def __init__(self, database):
        self.database = database

    def enqueue(self, spec, *, now=None, connection=None):
        now = now or datetime.now(UTC)
        if connection is None:
            with self.database.transaction() as db:
                return self.enqueue(spec, now=now, connection=db)
        job = JobRecord(**spec.model_dump(), created=now)
        connection.execute(
            "INSERT OR IGNORE INTO enrichment_jobs VALUES (?,?,?,?,?,?,?,?,?)",
            (
                job.id,
                job.kind,
                job.owner,
                "pending",
                now.timestamp(),
                now.timestamp(),
                0,
                "",
                job.model_dump_json(),
            ),
        )
        for dep in job.dependencies:
            connection.execute("INSERT OR IGNORE INTO job_dependencies VALUES (?,?)", (job.id, dep))
        return job.id

    def claim_next(self, *, now, worker_id, allowed_kinds=None, allowed_owners=None):
        with self.database.transaction() as db:
            rows = db.execute(
                """SELECT id,payload FROM enrichment_jobs j WHERE
              ((status IN ('pending','retry_wait') AND eligible<=?) OR (status='running' AND lease_until<=?))
              AND NOT EXISTS(SELECT 1 FROM job_dependencies d JOIN enrichment_jobs p ON p.id=d.dependency
                  WHERE d.job_id=j.id AND p.status!='completed')""",
                (now.timestamp(), now.timestamp()),
            ).fetchall()
            jobs = [JobRecord.model_validate_json(r[1]) for r in rows]
            jobs = [j for j in jobs if allowed_kinds is None or j.kind in allowed_kinds]
            jobs = [
                j
                for j in jobs
                if allowed_owners is None
                or j.owner in allowed_owners
                or any(
                    j.owner.startswith("policy:" + organizer + ":") for organizer in allowed_owners
                )
            ]
            if not jobs:
                return None
            row = db.execute(
                "SELECT value FROM scheduler_state WHERE key='urgent_streak'"
            ).fetchone()
            streak = int(row[0]) if row else 0
            jobs.sort(
                key=lambda j: (j.created, j.id) if streak >= 3 else (-j.priority, j.created, j.id)
            )
            job = jobs[0]
            job.status = "running"
            token = worker_id + ":" + str(uuid4())
            db.execute(
                "UPDATE enrichment_jobs SET status=?,lease_until=?,token=?,payload=? WHERE id=?",
                (
                    "running",
                    (now + timedelta(seconds=300)).timestamp(),
                    token,
                    job.model_dump_json(),
                    job.id,
                ),
            )
            db.execute(
                "INSERT OR REPLACE INTO scheduler_state VALUES (?,?)",
                ("urgent_streak", str(streak + 1 if streak < 3 and job.priority > 0 else 0)),
            )
            return JobLease(job=job, token=token)

    def renew(self, lease, *, now):
        with self.database.transaction() as db:
            return bool(
                db.execute(
                    "UPDATE enrichment_jobs SET lease_until=? WHERE id=? AND token=? AND status='running' AND lease_until>?",
                    (
                        (now + timedelta(seconds=300)).timestamp(),
                        lease.job.id,
                        lease.token,
                        now.timestamp(),
                    ),
                ).rowcount
            )

    def commit_result(self, lease, result, *, now):
        with self.database.transaction() as db:
            row = db.execute(
                "SELECT token,lease_until,status FROM enrichment_jobs WHERE id=?", (lease.job.id,)
            ).fetchone()
            if not row or row[0] != lease.token or row[1] <= now.timestamp() or row[2] != "running":
                return False
            # Persist result and child jobs in the same fenced transaction.
            db.execute(
                "INSERT OR REPLACE INTO enrichment_results VALUES (?,?)",
                (lease.job.id, json.dumps(result.payload)),
            )
            for child in result.children:
                self.enqueue(child, now=now, connection=db)
            job = lease.job.model_copy(
                update={"status": "completed", "disposition": result.disposition}
            )
            db.execute(
                "UPDATE enrichment_jobs SET status='completed',payload=?,token='' WHERE id=?",
                (job.model_dump_json(), job.id),
            )
            return True

    def defer(self, lease, reason, *, now):
        self._transition(lease, "pending", reason, now, increment=False)

    def block(self, lease, reason, *, now):
        self._transition(lease, "blocked", reason, now, increment=False)

    def fail(self, lease, reason, *, now, retry_after=None):
        count = lease.job.attempts + 1
        delay = [60, 300, 1800][min(count - 1, 2)]
        eligible = max(now + timedelta(seconds=delay), retry_after or now)
        self._transition(
            lease, "blocked" if count >= 3 else "retry_wait", reason, eligible, increment=True
        )

    def _transition(self, lease, status, reason, eligible, *, increment):
        job = lease.job.model_copy(
            update={
                "status": status,
                "reason": reason,
                "attempts": lease.job.attempts + int(increment),
            }
        )
        with self.database.transaction() as db:
            db.execute(
                "UPDATE enrichment_jobs SET status=?,eligible=?,payload=?,token=? WHERE id=? AND token=? AND status=?",
                (
                    status,
                    eligible.timestamp(),
                    job.model_dump_json(),
                    "",
                    job.id,
                    lease.token,
                    "running",
                ),
            )

    def result(self, key):
        with self.database.connection() as db:
            row = db.execute("SELECT payload FROM enrichment_results WHERE id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def list_current(self, owner_ids=None):
        with self.database.connection() as db:
            jobs = [
                JobRecord.model_validate_json(r[0])
                for r in db.execute(
                    "SELECT payload FROM enrichment_jobs WHERE status!='superseded' ORDER BY created,id"
                )
            ]
        return [j for j in jobs if owner_ids is None or j.owner in owner_ids]

    def retry_selected(self, owner_ids=None, *, now, include_access_blocked=False):
        count = 0
        with self.database.transaction() as db:
            for row in db.execute("SELECT payload FROM enrichment_jobs").fetchall():
                job = JobRecord.model_validate_json(row[0])
                if owner_ids is not None and job.owner not in owner_ids:
                    continue
                if job.status not in {"blocked", "retry_wait"} and job.disposition != "review":
                    continue
                if (
                    job.reason in {"access_denied", "unsupported_model"}
                    and not include_access_blocked
                ):
                    continue
                job.status = "pending"
                if job.kind == "corroborate_fields":
                    job.inputs["force_classification"] = True
                job.attempts = 0
                job.reason = ""
                db.execute(
                    "UPDATE enrichment_jobs SET status='pending',eligible=?,payload=?,token='' WHERE id=?",
                    (now.timestamp(), job.model_dump_json(), job.id),
                )
                count += 1
        return count

    def supersede_owner(self, owner, valid_keys):
        with self.database.transaction() as db:
            for key, payload in db.execute(
                "SELECT id,payload FROM enrichment_jobs WHERE owner=? AND status!='superseded'",
                (owner,),
            ).fetchall():
                if key not in valid_keys:
                    job = JobRecord.model_validate_json(payload)
                    job.status = "superseded"
                    db.execute(
                        "UPDATE enrichment_jobs SET status='superseded',token='',payload=? WHERE id=?",
                        (job.model_dump_json(), key),
                    )
