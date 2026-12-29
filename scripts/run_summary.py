"""Print a Markdown summary of one refresh: source health and what was published.

Reads the collection report (review.json) and the built public directory. Shows
only what the public page already implies; usage and review detail stay in the report.
"""

import json
import sys
from pathlib import Path


def main(report: Path, public: Path) -> int:
    data = json.loads(report.read_text(encoding="utf-8"))
    published = sum(
        path.read_text(encoding="utf-8", errors="replace").count("BEGIN:VEVENT")
        for path in public.glob("*.ics")
    )
    sources = sorted(data["sources"], key=lambda s: s["source_id"])
    working = sum(s["state"] in {"verified", "partial", "no events posted"} for s in sources)
    print("## Refresh summary\n")
    print(f"- Published events: **{published}**")
    print(f"- Sources returning events or a confirmed listing: **{working} of {len(sources)}**")
    print(f"- Collected at: {data['generated_at']}\n")
    print("| Source | State | Events | Fresh this run | Notes |")
    print("| --- | --- | ---: | --- | --- |")
    for source in sources:
        notes = "; ".join(dict.fromkeys(source["warnings"])).replace("|", "/")
        fresh = "no" if source["stale"] else "yes"
        print(
            f"| {source['source_id']} | {source['state']} | {source['count']} | {fresh} | {notes} |"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
