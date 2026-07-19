"""Compare hand-written seed scores against what the real pipeline computes."""
from datetime import datetime, timedelta, timezone

from app.classifier.patterns import PatternScanner, extract_claimed_volume
from app.classifier.scorer import RiskScorer
from scripts.seed_demo import ALL_THREATS

scanner = PatternScanner()
scorer = RiskScorer()
now = datetime.now(timezone.utc)

print(f"{'#':<3} {'hand':>5} {'real':>5} {'d':>5}  {'hand-sev':<9} {'real-sev':<9} "
      f"{'ent':<7} {'volume':>9}")
print("-" * 74)

sev_mismatch, zero_rows = 0, []
for i, d in enumerate(ALL_THREATS):
    posted = now - timedelta(hours=d["hours_ago"])
    entities = scanner.scan(d["raw_content"])
    volume = extract_claimed_volume(d["raw_content"])
    risk = scorer.score(
        entities,
        record_count=volume or len(entities),
        posted_at=posted,
        source_label=d["source_type"].value.lower(),
    )
    hand_score, hand_sev = d["risk_score"], d["severity"].value
    real_score, real_sev = risk.score, risk.severity.value
    if not entities:
        zero_rows.append(i)
    flag = ""
    if hand_sev != real_sev:
        sev_mismatch += 1
        flag = "  <-- MISMATCH"
    print(
        f"{i:<3} {hand_score:>5} {real_score:>5} {real_score - hand_score:>+5}  "
        f"{hand_sev:<9} {real_sev:<9} "
        f"{len(d['entities'])}/{len(entities):<5}"
        f"{(volume if volume else '-'):>9}{flag}"
    )

print("-" * 74)
print(f"severity mismatches : {sev_mismatch}/{len(ALL_THREATS)}")
print(f"rows scanner finds nothing in: {zero_rows}")

print("\n=== ROW 0 / ROW 2 entities ===")
for i in (0, 2):
    ents = scanner.scan(ALL_THREATS[i]["raw_content"])
    print(f"row {i} volume={extract_claimed_volume(ALL_THREATS[i]['raw_content'])}")
    for e in ents:
        print(f"   {e.pattern_type.value:<16} {e.matched_value!r:<34} conf={e.confidence}")
