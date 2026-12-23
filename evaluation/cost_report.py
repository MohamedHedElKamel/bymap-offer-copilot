"""Monthly cost estimate from the tokens measured in the evaluation runs.

Usage: python -m evaluation.cost_report evaluation/results_<model>.json [more result files...]
Writes evaluation/cost_report.md. Each file becomes one row.
"""
import json
import sys
from pathlib import Path

OFFERS_PER_MONTH = 20
# USD per 1M tokens (input, output incl. thinking), from Google's Gemini pricing page, checked 22 Dec 2026.
PRICES = {"until 31 Dec 2026": (0.75, 3.75), "from 1 Jan 2027": (1.50, 7.50)}


def row(path: Path) -> str:
    runs = json.loads(path.read_text(encoding="utf-8"))
    metas = [r["result"]["meta"] for r in runs if "result" in r]
    n = len(metas)
    tin = sum(m["input_tokens"] for m in metas) / n
    tout = sum(m["output_tokens"] for m in metas) / n
    seconds = sum(m["seconds"] for m in metas) / n
    cost = {k: (tin * p_in + tout * p_out) / 1e6 for k, (p_in, p_out) in PRICES.items()}
    p_in, p_out = PRICES["from 1 Jan 2027"]
    out_share = tout * p_out / (tin * p_in + tout * p_out)
    return (f"| {path.stem} | {n} | {tin:.0f} | {tout:.0f} | {seconds:.1f} s | "
            f"${cost['until 31 Dec 2026']:.5f} | ${cost['from 1 Jan 2027']:.5f} | "
            f"${cost['from 1 Jan 2027'] * OFFERS_PER_MONTH:.3f} | {out_share:.0%} |")


def main() -> None:
    files = [Path(a) for a in sys.argv[1:]]
    header = ("| Run | Offers | Avg input tokens | Avg output tokens (with thinking) | Avg time | "
              "Cost/offer (2026 price) | Cost/offer (2027 price) | "
              f"Monthly, {OFFERS_PER_MONTH} offers (2027 price) | Share of cost from output |\n"
              "|---|---|---|---|---|---|---|---|---|\n")
    table = header + "\n".join(row(f) for f in files) + "\n"
    Path(__file__).with_name("cost_report.md").write_text(table, encoding="utf-8")
    print(table)


if __name__ == "__main__":
    main()
