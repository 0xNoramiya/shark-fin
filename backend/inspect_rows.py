"""Inspect rows the scanner still finds little or nothing in."""
from app.classifier.patterns import PatternScanner, extract_claimed_volume
from scripts.seed_demo import ALL_THREATS

scanner = PatternScanner()

for i in (5, 6, 8, 15):
    d = ALL_THREATS[i]
    ents = scanner.scan(d["raw_content"])
    print("=" * 72)
    print(f"ROW {i} | hand={d['risk_score']} {d['severity'].value} | "
          f"src={d['source_type'].value} | volume={extract_claimed_volume(d['raw_content'])}")
    print("-" * 72)
    print(d["raw_content"][:400])
    print("-" * 72)
    print(f"detected {len(ents)}: {[(e.pattern_type.value, e.matched_value) for e in ents]}")
    print(f"hand-claimed {len(d['entities'])}: {[(e['type'], e['value']) for e in d['entities']]}")
    print()
