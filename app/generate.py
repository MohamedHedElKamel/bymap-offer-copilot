import json
import os
import sys
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from .guardrails import check
from .schema import Draft, Shop

load_dotenv()
THINKING = os.getenv("THINKING_LEVEL")  # optional: "low" = less thinking, faster and cheaper
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
PROMPT_VERSION = "extract_v1"
PROMPT = (Path(__file__).parent.parent / "prompts" / f"{PROMPT_VERSION}.txt").read_text(encoding="utf-8")


def generate(shop: Shop, words: str, today: date | None = None) -> dict:
    client = genai.Client()  # reads GEMINI_API_KEY from the environment (.env), never from code
    config = types.GenerateContentConfig(
        system_instruction=PROMPT,
        response_mime_type="application/json",
        response_schema=Draft,
    )
    if THINKING:
        config.thinking_config = types.ThinkingConfig(thinking_level=THINKING)
    start = time.perf_counter()
    response = client.models.generate_content(
        model=MODEL,
        contents=f"Shop: {shop.model_dump_json()}\nOwner's words: {words}",
        config=config,
    )
    seconds = time.perf_counter() - start
    # Schema validation first, then guardrails: the model's output is only a draft.
    draft = Draft.model_validate_json(response.text)
    offer, warnings = check(draft, words, today or date.today())
    usage = response.usage_metadata
    return {
        "offer": offer.model_dump(mode="json"),
        "posts": draft.posts.model_dump(),
        "warnings": warnings,
        "meta": {"model": MODEL, "prompt": PROMPT_VERSION, "seconds": round(seconds, 2),
                 "input_tokens": usage.prompt_token_count,
                 "output_tokens": (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)},
    }


if __name__ == "__main__":
    words = " ".join(sys.argv[1:]) or "tuna pizza buy 2 get 1 free this weekend"
    shop = Shop(name="Pizza Test", category="pizzeria", city="Sidi Bouzid")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(generate(shop, words), ensure_ascii=False, indent=2))