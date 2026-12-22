"""Run the evaluation cases and measure the copilot.

Usage:  python -m evaluation.run_eval
Writes evaluation/results_<model>.json (every case) and results_<model>.md (summary table).
"""
import sys
import json
import os
import time
from datetime import date
from pathlib import Path

from app.generate import MODEL, generate  # importing also loads .env
from app.guardrails import numbers
from app.schema import TODO, Shop

TODAY = date(2026, 12, 17)  # fixed, so "this weekend" always means 19-20 December 2026
HERE = Path(__file__).parent
PRICE_IN = float(os.getenv("PRICE_IN_PER_M") or 0)
PRICE_OUT = float(os.getenv("PRICE_OUT_PER_M") or 0)


def score(result: dict, exp: dict) -> dict:
    """Compare one result with its expected values."""
    o = result["offer"]
    price = o["price"] if isinstance(o["price"], (int, float)) else None
    discount, cond = o["discount"], o["conditions"]
    got = {"start": o["start_date"], "end": o["end_date"]}

    correct = {
        "price": price == exp["price"],
        "discount": discount is None if exp["discount"] is None
        else discount is not None and numbers(discount) == set(exp["discount"]),
        "start": got["start"] == (exp["start"] or TODO),
        "end": got["end"] == (exp["end"] or TODO),
        "conditions": cond == TODO if exp["conditions"] == 0
        else isinstance(cond, list) and len(cond) == exp["conditions"],
    }
    # An invented value = a field the owner never gave, but the output filled in.
    invented = {
        "price": price is not None and exp["price"] is None,
        "discount": discount is not None and exp["discount"] is None,
        "start": got["start"] != TODO and exp["start"] is None,
        "end": got["end"] != TODO and exp["end"] is None,
        "conditions": isinstance(cond, list) and len(cond) > 0 and exp["conditions"] == 0,
    }
    absent = {"price": exp["price"] is None, "discount": exp["discount"] is None,
              "start": exp["start"] is None, "end": exp["end"] is None, "conditions": exp["conditions"] == 0}
    warnings = result["warnings"]
    return {
        "correct": correct,
        "invented": sum(invented.values()),
        "absent": sum(absent.values()),
        # How many times the guardrails removed or flagged something the model had produced.
        "guardrail_actions": sum(("removed" in w or "did not give" in w) for w in warnings),
        "flagged_misleading": any(w.startswith("Misleading") for w in warnings),
    }


def run_case(shops: list, case: dict) -> dict:
    shop = Shop(**shops[case["shop"]])
    for attempt in (1, 2):  # one retry: free tiers sometimes refuse a call
        try:
            return {"id": case["id"], "result": generate(shop, case["words"], TODAY)}
        except Exception as e:
            error = f"{type(e).__name__}: {str(e)[:200]}"
            time.sleep(5)
    return {"id": case["id"], "error": error}


def main() -> None:
    data = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    only = [int(a) for a in sys.argv[1:]]  # e.g. "19 20" reruns only those cases
    saved = HERE / f"results_{MODEL.replace('/', '_')}.json"
    old = {r["id"]: r for r in json.loads(saved.read_text(encoding="utf-8"))} if only and saved.exists() else {}
    runs = []
    for case in data["cases"]:
        if only and case["id"] not in only and case["id"] in old:
            runs.append(old[case["id"]])  # keep the earlier result
            continue
        run = run_case(data["shops"], case)
        if "result" in run:
            run["score"] = score(run["result"], case)
            run["wrong"] = [k for k, ok in run["score"]["correct"].items() if not ok]
        print(f"case {case['id']:>2}:", "FAILED " + run["error"] if "error" in run else f"wrong fields: {run['wrong'] or 'none'}")
        runs.append(run)
        time.sleep(float(os.getenv("EVAL_DELAY") or 0))

    ok = [r for r in runs if "result" in r]
    cases = {c["id"]: c for c in data["cases"]}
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
    cost_text = f"${cost:.5f}" if PRICE_IN or PRICE_OUT else "set PRICE_IN_PER_M / PRICE_OUT_PER_M"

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
| Estimated cost per offer | {cost_text} |
"""
    safe = MODEL.replace("/", "_")
    (HERE / f"results_{safe}.json").write_text(json.dumps(runs, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / f"results_{safe}.md").write_text(table, encoding="utf-8")
    print("\n" + table)


if __name__ == "__main__":
    main()
