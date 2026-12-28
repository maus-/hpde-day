"""Make the pipeline state directory safe to copy: checkpoint, verify, prune.

Run after a refresh and before the state directory is saved elsewhere. Exits
non-zero, changing nothing further, if a database fails its integrity check.
"""

import json
import re
import sqlite3
import sys
from pathlib import Path

BODY_NAME = re.compile(r"[0-9a-f]{64}")


def main(state_dir: Path) -> int:
    databases = sorted(state_dir.glob("*.sqlite3"))
    if not databases:
        print(f"No databases in {state_dir}", file=sys.stderr)
        return 1
    for path in databases:
        db = sqlite3.connect(path)
        try:
            # Fold the write-ahead log into the main file so one file is the whole database.
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            verdict = db.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            db.close()
        if verdict != "ok":
            print(f"{path.name}: integrity check failed: {verdict}", file=sys.stderr)
            return 1
        leftover = path.with_name(path.name + "-wal")
        if leftover.exists() and leftover.stat().st_size:
            print(f"{path.name}: write-ahead log still holds data", file=sys.stderr)
            return 1

    # Each refetched page that changed leaves its old body behind. Only the body
    # a document row points at is ever read, so the rest can go.
    db = sqlite3.connect(state_dir / "cache.sqlite3")
    try:
        referenced = {
            json.loads(metadata)["hash"]
            for (metadata,) in db.execute("SELECT metadata FROM documents")
        }
    finally:
        db.close()
    bodies = state_dir / "bodies"
    removed = freed = 0
    if referenced and bodies.is_dir():
        for body in bodies.iterdir():
            if BODY_NAME.fullmatch(body.name) and body.name not in referenced:
                freed += body.stat().st_size
                body.unlink()
                removed += 1
    print(
        f"State verified: {len(databases)} databases, {len(referenced)} saved pages; "
        f"removed {removed} superseded page bodies ({freed / 1e6:.1f} MB)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
