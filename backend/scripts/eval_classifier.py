"""Measure classifier precision and recall against the labelled corpus.

Stage 2 promised precision/recall figures and shipped none, so the only
verifiable claim about detection quality was "the unit tests pass" — which
measures whether the code does what it was written to do, not whether it finds
what is actually out there.

This scores per entity type against `eval/corpus.jsonl`. Read `eval/README.md`
before quoting any number: the corpus is synthetic, so recall here is an upper
bound — formats nobody thought of are not in it and cannot lower the score.

Usage:
    python -m scripts.eval_classifier            # summary table
    python -m scripts.eval_classifier --errors   # plus every FP/FN
"""

from __future__ import annotations

import json
import pathlib
import sys
from collections import defaultdict

from app.classifier.patterns import PatternScanner

CORPUS = pathlib.Path(__file__).resolve().parents[1] / "eval/corpus.jsonl"

scanner = PatternScanner()


def load_cases() -> list[dict]:
    cases = []
    for line in CORPUS.read_text().splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    return cases


def evaluate(cases: list[dict]) -> tuple[dict, list[dict]]:
    """Return per-type {tp, fp, fn} plus the individual disagreements."""
    stats: dict[str, dict[str, int]] = defaultdict(
        lambda: {"tp": 0, "fp": 0, "fn": 0}
    )
    errors: list[dict] = []

    for case in cases:
        detected: dict[str, int] = defaultdict(int)
        for e in scanner.scan(case["text"]):
            detected[e.pattern_type.value] += 1

        expected = {k: v for k, v in case.get("expect", {}).items() if v > 0}
        types = set(detected) | set(expected)

        for t in types:
            got, want = detected.get(t, 0), expected.get(t, 0)
            stats[t]["tp"] += min(got, want)
            if got > want:
                stats[t]["fp"] += got - want
                errors.append({
                    "id": case["id"], "type": t, "kind": "FP",
                    "got": got, "want": want, "note": case.get("note", ""),
                })
            elif want > got:
                stats[t]["fn"] += want - got
                errors.append({
                    "id": case["id"], "type": t, "kind": "FN",
                    "got": got, "want": want, "note": case.get("note", ""),
                })

    return dict(stats), errors


def _pct(num: int, den: int) -> str:
    return f"{num / den * 100:5.1f}%" if den else "    --"


def main() -> None:
    cases = load_cases()
    stats, errors = evaluate(cases)

    negatives = [c for c in cases if not c.get("expect")]
    clean_negatives = sum(1 for c in negatives if not scanner.scan(c["text"]))

    print(f"Korpus: {len(cases)} kasus ({len(negatives)} negatif) — SINTETIS")
    print("Recall di sini adalah batas atas; lihat eval/README.md.\n")

    header = f"{'ENTITY':<18}{'TP':>5}{'FP':>5}{'FN':>5}{'PRESISI':>10}{'RECALL':>10}"
    print(header)
    print("-" * len(header))

    tot = {"tp": 0, "fp": 0, "fn": 0}
    for t in sorted(stats):
        s = stats[t]
        for k in tot:
            tot[k] += s[k]
        print(
            f"{t:<18}{s['tp']:>5}{s['fp']:>5}{s['fn']:>5}"
            f"{_pct(s['tp'], s['tp'] + s['fp']):>10}"
            f"{_pct(s['tp'], s['tp'] + s['fn']):>10}"
        )

    print("-" * len(header))
    print(
        f"{'TOTAL':<18}{tot['tp']:>5}{tot['fp']:>5}{tot['fn']:>5}"
        f"{_pct(tot['tp'], tot['tp'] + tot['fp']):>10}"
        f"{_pct(tot['tp'], tot['tp'] + tot['fn']):>10}"
    )

    # Checksummed types are where determinism should be strongest: a validator
    # either passes or it does not, so a false positive here is a real defect
    # rather than a judgement call.
    validated = ["CREDIT_CARD", "NIK", "NPWP"]
    v = {"tp": 0, "fp": 0, "fn": 0}
    for t in validated:
        for k in v:
            v[k] += stats.get(t, {}).get(k, 0)
    print(
        f"\nTipe ber-checksum (CREDIT_CARD/NIK/NPWP): "
        f"presisi {_pct(v['tp'], v['tp'] + v['fp']).strip()}, "
        f"recall {_pct(v['tp'], v['tp'] + v['fn']).strip()}"
    )
    print(
        f"Kasus negatif bersih: {clean_negatives}/{len(negatives)} "
        f"({_pct(clean_negatives, len(negatives)).strip()})"
    )

    if "--errors" in sys.argv and errors:
        print(f"\n{len(errors)} ketidaksesuaian:")
        for e in errors:
            print(
                f"  [{e['kind']}] {e['id']:<16} {e['type']:<16} "
                f"terdeteksi={e['got']} diharapkan={e['want']}  {e['note']}"
            )
    elif errors:
        print(f"\n{len(errors)} ketidaksesuaian — jalankan dengan --errors.")


if __name__ == "__main__":
    main()
