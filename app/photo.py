"""Photo to offer: read a menu, poster or price tag and build the same checked offer as for text."""
import time
from datetime import date
from pathlib import Path

from google import genai
from google.genai import types

from .generate import MODEL
from .guardrails import check
from .schema import Draft, Shop

PROMPT_VERSION = "photo_v1"
PROMPT = (Path(__file__).parent.parent / "prompts" / f"{PROMPT_VERSION}.txt").read_text(encoding="utf-8")


class PhotoDraft(Draft):
    transcript: str  # all text the model read in the image


def generate_from_photo(shop: Shop, image: bytes, mime_type: str, today: date | None = None) -> dict:
    client = genai.Client()
    start = time.perf_counter()
    response = client.models.generate_content(
        model=MODEL,
        contents=[types.Part.from_bytes(data=image, mime_type=mime_type),
                  f"Shop: {shop.model_dump_json()}"],
        config=types.GenerateContentConfig(
            system_instruction=PROMPT,
            response_mime_type="application/json",
            response_schema=PhotoDraft,
        ),
    )
    seconds = time.perf_counter() - start
    draft = PhotoDraft.model_validate_json(response.text)
    # The transcript plays the role of the owner's words: every quote must be found in it.
    # The owner sees the transcript, so a misread (not an invention) can be spotted and fixed.
    offer, warnings = check(draft, draft.transcript, today or date.today())
    if not draft.transcript.strip():
        warnings.append("No text could be read from the photo")
    usage = response.usage_metadata
    return {
        "offer": offer.model_dump(mode="json"),
        "posts": draft.posts.model_dump(),
        "transcript": draft.transcript,
        "warnings": warnings,
        "meta": {"model": MODEL, "prompt": PROMPT_VERSION, "seconds": round(seconds, 2),
                 "input_tokens": usage.prompt_token_count,
                 "output_tokens": (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)},
    }
