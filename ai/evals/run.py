"""Execution accuracy and refusal rate. Re-run after every prompt or doc change."""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from text_to_sql import ask  # noqa: E402

GOLD = yaml.safe_load(Path("ai/evals/gold.yml").read_text())


def main() -> None:
    results = {"pass": 0, "wrong": 0, "invalid_sql": 0, "bad_refusal": 0}

    for case in GOLD:
        sql, df, err = ask(case["question"])
        refused = "CANNOT_ANSWER" in sql

        if case["check"] == "expect_cannot_answer":
            ok = refused
            results["pass" if ok else "bad_refusal"] += 1
            print(f"{case['id']}: {'PASS' if ok else 'FAIL — answered anyway'}")
            continue

        if refused:
            results["wrong"] += 1
            print(f"{case['id']}: FAIL — refused an answerable question")
        elif err:
            results["invalid_sql"] += 1
            print(f"{case['id']}: FAIL — {err}")
        elif df is None or len(df) == 0:
            results["wrong"] += 1
            print(f"{case['id']}: FAIL — empty result")
        else:
            results["pass"] += 1
            print(f"{case['id']}: PASS ({len(df)} rows)")

    total = len(GOLD)
    print(f"\n{results['pass']}/{total} passed")
    print(results)


if __name__ == "__main__":
    main()