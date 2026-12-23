"""Evaluate photo-to-offer on evaluation/photos/. Usage: python -m evaluation.run_photo_eval"""
import json
import os
import time
from pathlib import Path

from app.photo import MODEL, generate_from_photo
from app.schema import Shop
from evaluation.run_eval import PRICE_IN, PRICE_OUT, TODAY, score

HERE = Path(__file__).parent
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


def run_case(case: dict) -> dict:
    path = HERE / "photos" / case["file"]
    for _ in range(2):  # one retry
        try:
            result = generate_from_photo(Shop(**case["shop"]), path.read_bytes(), MIME[path.suffix.lower()], TODAY)
            return {"file": case["file"], "result": result, "score": score(result, case)}
        except Exception as e:
            error = f"{type(e).__name__}: {str(e)[:200]}"
            time.sleep(5)
    return {"file": case["file"], "error": error}


def main() -> None:
    cases = json.loads((HERE / "photo_cases.json").read_text(encoding="utf-8"))["cases"]
    runs = []
    for case in cases:
        run = run_case(case)
        wrong = [k for k, ok in run.get("score", {}).get("correct", {}).items() if not ok]
        print(f"{case['file']}:", run.get("error") or f"wrong fields: {wrong or 'none'}")
        runs.append(run)
        time.sleep(float(os.getenv("EVAL_DELAY") or 0))

    ok = [r for r in runs if "result" in r]
    by_file = {c["file"]: c for c in cases}
    n = len(ok)
    fields = sum(sum(r["score"]["correct"].values()) for r in ok)
    should = [r for r in ok if by_file[r["file"]]["misleading"]]
    cost = sum(r["result"]["meta"]["input_tokens"] * PRICE_IN + r["result"]["meta"]["output_tokens"] * PRICE_OUT
               for r in ok) / n / 1e6
    table = f"""| Measure (photos) | Result |
|---|---|
| Model | {MODEL} |
| Photos answered | {n} / {len(runs)} |
| Fields extracted correctly | {fields} / {n * 5} ({fields / n / 5:.0%}) |
| Invented values in the final offer | {sum(r['score']['invented'] for r in ok)} / {sum(r['score']['absent'] for r in ok)} fields absent from the image |
| Misleading wording caught | {sum(r['score']['flagged_misleading'] for r in should)} / {len(should)} |
| False alarms | {sum(r['score']['flagged_misleading'] for r in ok if not by_file[r['file']]['misleading'])} / {n - len(should)} |
| Average response time | {sum(r['result']['meta']['seconds'] for r in ok) / n:.1f} s |
| Estimated cost per offer | ${cost:.5f} |
"""
    safe = MODEL.replace("/", "_")
    (HERE / f"results_photos_{safe}.json").write_text(json.dumps(runs, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / f"results_photos_{safe}.md").write_text(table, encoding="utf-8")
    print("\n" + table)


if __name__ == "__main__":
    main()
