"""Rebuild the summary table from a saved results file, with no API calls.

Usage: python -m evaluation.rebuild_table evaluation/results_default.json
Writes the table next to it as a .md file.
"""
import json
import sys
from pathlib import Path

from evaluation.run_eval import MODEL, PRICE_IN, PRICE_OUT

HERE = Path(__file__).parent


def main() -> None:
    path = Path(sys.argv[1])
    runs = json.loads(path.read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in json.loads((HERE / "cases.json").read_text(encoding="utf-8"))["cases"]}
    ok = [r for r in runs if "result" in r]
    n = len(ok)
    fields = sum(sum(r["score"]["correct"].values()) for r in ok)
    invented = sum(r["score"]["invented"] for r in ok)
    absent = sum(r["score"]["absent"] for r in ok)
    should = [r for r in ok if cases[r["id"]]["misleading"]]
    caught = sum(r["score"]["flagged_misleading"] for r in should)
    false_alarms = sum(r["score"]["flagged_misleading"] for r in ok if not cases[r["id"]]["misleading"])
    seconds = sum(r["result"]["meta"]["seconds"] for r in ok) / n
    cost = sum(r["result"]["meta"]["input_tokens"] * PRICE_IN + r["result"]["meta"]["output_tokens"] * PRICE_OUT
               for r in ok) / n / 1e6
    table = f"""| Measure | Result |
|---|---|
| Model | {MODEL} |
| Requests answered | {n} / {len(runs)} |
| Fields extracted correctly | {fields} / {n * 5} ({fields / n / 5:.0%}) |
| Invented values in the final offer | {invented} / {absent} fields left empty by the owner |
| Invented values removed by the guardrails | {sum(r['score']['guardrail_actions'] for r in ok)} |
| Misleading wording caught | {caught} / {len(should)} |
| False alarms | {false_alarms} / {n - len(should)} |
| Average response time | {seconds:.1f} s |
| Estimated cost per offer | ${cost:.5f} |
"""
    path.with_suffix(".md").write_text(table, encoding="utf-8")
    print(table)


if __name__ == "__main__":
    main()
