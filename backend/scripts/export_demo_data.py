"""Generate the frontend's demo dataset from the real classification pipeline.

The static deploys (Vercel, GitHub Pages) ship with no backend, so the dashboard
reads a bundled dataset instead. That dataset used to be a second, independent
hand-written copy of the seed — same invented scores, maintained in parallel and
free to drift from both the seeder and the code. It was also the only build a
judge actually clicks, which made it the most-seen and least-true artifact in
the project.

This regenerates it from ``scripts/seed_demo.ALL_THREATS`` by running each item
through ``app.pipeline.classify`` — the same function the collectors use — so
the public demo shows what the code genuinely produces.

Usage:
    python -m scripts.export_demo_data [output_path]

Defaults to the repo's frontend path when run on the host. Inside the backend
container only ./backend is mounted, so pass a path under /app and copy it out
(see the `demo-data` target in scripts/demo_setup.sh).
"""

from __future__ import annotations

import json
import pathlib
import sys

from app.pipeline import classify
from scripts.seed_demo import ALL_THREATS

_DEFAULT = pathlib.Path(__file__).resolve().parents[2] / "frontend/src/api/demo-data.json"


def build() -> dict:
    items, skipped = [], []
    for d in ALL_THREATS:
        result = classify(
            d["raw_content"],
            source_label=d["source_type"].value.lower(),
        )
        if result is None:
            skipped.append(d["source_url"])
            continue
        items.append({
            "src": d["source_type"].value,
            "url": d["source_url"],
            "score": result.risk.score,
            "sev": result.severity.value,
            "status": d["status"].value,
            "tags": result.institution_tags or [],
            "h": d["hours_ago"],
            "preview": result.preview,
            "factors": result.risk.factors,
            "ents": [
                {
                    "type": e.pattern_type.value,
                    "value": e.matched_value,
                    "confidence": e.confidence,
                }
                for e in result.entities
            ],
        })
    return {
        "_generated_by": "backend/scripts/export_demo_data.py — do not edit by hand",
        "_note": (
            "Scores, severities and entities are computed by app.pipeline.classify, "
            "the same path the live collectors use. Values are masked at detection "
            "time. MTTD is absent because seeded rows have no real publication time."
        ),
        "_skipped": skipped,
        "threats": items,
    }


def main() -> None:
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else _DEFAULT
    data = build()
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    kept = len(data["threats"])
    print(f"Wrote {out} — {kept} threats, {len(data['_skipped'])} skipped.")
    dist: dict[str, int] = {}
    for t in data["threats"]:
        dist[t["sev"]] = dist.get(t["sev"], 0) + 1
    for sev in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
        print(f"  {sev}: {dist.get(sev, 0)}")

    leaked = [
        t["url"] for t in data["threats"]
        for e in t["ents"]
        if "@" in e["value"] and "***" not in e["value"]
    ]
    if leaked:
        raise SystemExit(f"ABORT: unmasked identity would ship in: {leaked}")
    print("Verified: no unmasked identity in exported entities.")


if __name__ == "__main__":
    main()
