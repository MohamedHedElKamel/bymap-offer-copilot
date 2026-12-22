import json
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db
from .approval import missing_fields
from .generate import generate
from .schema import Offer, Posts, Shop


app = FastAPI(title="ByMap offer copilot")


class GenerateIn(BaseModel):
    shop: Shop
    words: str = Field(min_length=3, max_length=500)


class ApproveIn(BaseModel):
    offer: Offer
    posts: Posts


@app.post("/api/generate")
def api_generate(body: GenerateIn):
    try:
        result = generate(body.shop, body.words)
    except Exception:
        logging.exception("Model call failed")  # details stay in the server log
        raise HTTPException(502, "The model call failed. Please try again.")
    offer_id = db.save_generation(body.shop.model_dump(), body.words, result)
    return {"id": offer_id, **result}


@app.post("/api/offers/{offer_id}/approve")
def api_approve(offer_id: int, body: ApproveIn):
    row = db.get(offer_id)
    if not row:
        raise HTTPException(404, "Unknown offer")
    # Nothing is approved while a field is still "to complete".
    if missing := missing_fields(body.offer, body.posts):
        raise HTTPException(422, detail={"missing": missing})
    db.approve(offer_id, body.model_dump(mode="json"))
    return {"status": "approved"}


@app.get("/api/offers")
def api_history():
    return db.history()

@app.get("/api/offers/{offer_id}")
def api_offer(offer_id: int):
    row = db.get(offer_id)
    if not row:
        raise HTTPException(404, "Unknown offer")
    approved = json.loads(row["approved"]) if row["approved"] else []
    return {"id": row["id"], "status": row["status"], "generated": json.loads(row["generated"]),
            "approved": approved if isinstance(approved, list) else [approved]}

app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "static", html=True))
