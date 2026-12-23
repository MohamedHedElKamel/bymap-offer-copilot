# ByMap offer copilot (PFE 2027 test IA-02)

A small copilot for shop owners. The owner types a few words (or uploads a photo of a menu, poster or price tag). The copilot returns a structured offer and three ready-to-publish posts (French, Arabic, Derja). **Nothing counts as published until the owner reviews, edits and approves it.**

Extensions done: **photo to offer** and **cost** (estimate and a measured reduction).

## Screenshots

**Text request.** The owner's words give a proposal with a warning, a field to complete (red), and three posts. After approval, the history keeps every offer.

| Review screen | History of proposed and approved offers |
|---|---|
| <img src="docs/screenshots/proposal.png" width="380"> | <img src="docs/screenshots/history.png" width="380"> |

**Photo request.** The poster on the left (`evaluation/photos/14.jpeg`, generated with Google Gemini) is uploaded. The copilot reads the text, flags "free while a purchase is required", and leaves the dates "to complete" because the poster only says "Friday".

| Photo uploaded | Proposal the owner reviews | Demo video |
|---|---|---|
| <img src="evaluation/photos/14.jpeg" width="260"> | <img src="docs/screenshots/photo.png" width="340"> | [Watch the demo](docs/demo.mp4) |

## How to run

Requires Python 3.11+ and a Gemini API key (free tier is enough).

```
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # then put your key in .env
python -m pytest -q
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. The key lives only in `.env`, which is git-ignored.

In `.env`, set `GEMINI_MODEL=gemini-3.6-flash` (the model used for all results below). Optional: `THINKING_LEVEL=low`.

Evaluation (from the repo root):

```
python -m evaluation.run_eval                 # 20 text requests, 10 shops
python -m evaluation.run_photo_eval           # 8 photos
python -m evaluation.rebuild_table evaluation/results_default.json
python -m evaluation.cost_report evaluation/results_default.json evaluation/results_low_thinking.json evaluation/results_photos_default.json
```

## Architecture

```
owner's words / photo
        |
   app/generate.py, app/photo.py     call the LLM with a versioned prompt (prompts/*.txt),
        |                            JSON schema enforced (Pydantic)
   app/guardrails.py                 the model is never trusted: every value must be traced
        |                            back to the owner's words (or the photo's transcript)
   app/main.py (FastAPI)  <->  static/index.html   review screen: edit, fix red fields, approve
        |
   app/approval.py + app/db.py       approval refused while a field is "to complete";
                                     SQLite keeps the generated AND every approved version
```

**How the guardrails work**

- The model must quote the owner's words as evidence for each price, discount and condition. If the quote is not in the input, the value is removed.
- **Dates are computed by the code**, not the model: the model only points to a phrase such as "this weekend", and Python resolves it. Weekend = Saturday and Sunday. Weekday names, "this week" and "next ..." stay "to complete".
- A price is accepted only with a currency (DT, TND, dinar).
- Numbers in the generated posts must come from the owner's words or the resolved dates, otherwise a warning is raised.
- Misleading wording is flagged by auditable regular expressions: "free" while a purchase is required, and superlatives such as "the cheapest" or "the best".
- For photos, the model first transcribes the visible text. The same checks run against that transcript, and the owner sees the transcript.
- Approval is enforced on the server, not only in the page.

## Choice of model

Gemini 3.6 Flash, through the Gemini API: free tier, JSON-schema output, good French and Arabic, and image input with the same API. The provider call is isolated in `app/generate.py` and `app/photo.py`, so another model can be swapped in. Prompts are in `prompts/`, versioned by file name. Only synthetic or self-made data is sent. The free tier may use prompts to improve Google's products, so a real deployment with shop data needs the paid tier.

## Evaluation

20 fictitious requests for 10 fictitious shops (`evaluation/cases.json`), in English, French, Arabic and Derja, with expected values and deliberate traps. "Today" is fixed to 17 Dec 2026 so dates are reproducible. Five fields are scored per request (price, discount, start, end, conditions).

**Text requests**

| Measure | Default thinking | Low thinking |
|---|---|---|
| Requests answered | 20 / 20 | 20 / 20 |
| Fields extracted correctly | 99 / 100 | 99 / 100 |
| Invented values in the final offer | 1 / 50 | 1 / 50 |
| Invented values removed by the guardrails | 1 | 1 |
| Misleading wording caught | 6 / 6 | 6 / 6 |
| False alarms | 0 / 14 | 0 / 14 |
| Average response time | 22.0 s | 13.8 s |
| Estimated cost per offer (2027 price) | $0.00825 | $0.00190 |

**Photos** (8 self-made images in `evaluation/photos/`, one of them a tilted photo of a screen)

| Measure | Result |
|---|---|
| Fields extracted correctly | 39 / 40 (98%) |
| Invented values | 0 / 23 fields absent from the image |
| Misleading wording caught | 2 / 2 |
| False alarms | 0 / 6 |
| Average response time | 22.8 s |
| Estimated cost per offer (2027 price) | $0.00970 |

**What went wrong**

- Text case 17 ("Sneakers 120 DT instead of 160 DT"): the model filed "instead of 160" as a discount. This is the single miss, and it is also the single "invented" value. The guardrails prove a value comes from the owner's words, not that it was put in the right field.
- Photo `17.jpeg` (tilted photo, "free delivery today"): the model left `discount` empty. The free delivery appears in the generated posts but not in the offer form, so the owner would not see it as a promotion. The same wording as text (case 16) was recorded correctly. The guardrails catch added values, not omissions.
- Two bugs were found by the evaluation and fixed: a date range ("du 20/12 au 24/12") gave the same start and end, and "jusqu'au 31/12" was read as a start date. Both now have tests.

## Cost

Estimated from the tokens measured in the runs above (`evaluation/cost_report.md`), at Google's published paid prices: USD 0.75 per 1M input and 3.75 per 1M output tokens until 31 Dec 2026, then 1.50 and 7.50 from 1 Jan 2027. "Cost per offer" means the cost of generating one offer with the LLM. Output tokens include thinking.

| Run | Avg input tokens | Avg output tokens | Cost/offer (2027) | Monthly, 20 offers (2027) |
|---|---|---|---|---|
| Text, default thinking | 275 | 1045 | $0.00825 | $0.165 |
| Text, low thinking | 275 | 199 | $0.00190 | $0.038 |
| Photo, default thinking | 1358 | 1022 | $0.00970 | $0.194 |

Output tokens are about 95% of the cost, mostly thinking. **Lowering the thinking level cut output tokens by 81%, the cost by 77% and the time from 22 s to 14 s, with the same accuracy on the 20 cases.** Other levers, not measured here:

1. Try a smaller, cheaper model on the same 20 cases.
2. Generate only the languages the shop asks for, since three posts are most of the output.
3. Cache identical requests.

## Limits

- Small, hand-made sets, one run each. 99% is not a general accuracy, and results vary between runs (default response time ranged from about 17 s to 71 s across my runs).
- Only the text path was tested with low thinking, not the photo path.
- Conditions are scored by count, not by wording. Titles, product names and claims written inside the posts cannot be verified by code, so the owner's approval is the last check.
- A price needs a currency in dinars. Prices in euros or dollars are left "to complete".
- If the owner edits a post, the misleading-wording check is not run again on the edited text.
- Photos: the transcript can be misread by the model. The owner sees the transcript to catch it.
- "Approved" means ready to publish. Nothing is actually published anywhere.
- Derja quality was checked informally by native speakers, including me, on generated texts. There was no scoring grid and no written results, so I report no measured Derja score.
- The free tier of the API has rate limits (some evaluation calls returned 429 or 503 and were rerun).

## Assumptions

- A weekend is Saturday and Sunday.
- "Today" in the evaluation is 17 December 2026.
- "Estimated cost per offer" is the LLM cost of generating one offer.
- A discount with no numbers, like "free delivery", counts as a discount.

## Use of AI

I used Claude (Anthropic) throughout this test: to plan the architecture, write and debug the code and tests, design the evaluation set and scoring, and draft this README. I ran and checked every result myself and made the final decisions. The 8 photos are posters generated with Google Gemini (Nano Banana) from prompts that Claude helped me write, except `17.jpeg`, which is my own photo of a screen showing one of them. I checked each image against its intended text, and the expected values follow from that text. The LLM inside the product is Gemini, as described above. I can explain each of these choices in the interview.

## Sources

Gemini API pricing and documentation (Google), checked 22 December 2026.
