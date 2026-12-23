import logging
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db
from .approval import missing_fields
from .generate import generate
from .photo import generate_from_photo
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
    if row["status"] == "approved":
        raise HTTPException(409, "Already approved")
    # Nothing is approved while a field is still "to complete".
    if missing := missing_fields(body.offer, body.posts):
        raise HTTPException(422, detail={"missing": missing})
    db.approve(offer_id, body.model_dump(mode="json"))
    return {"status": "approved"}


@app.post("/api/generate-photo")
def api_generate_photo(name: str = Form(...), category: str = Form(...), city: str = Form(...),
                       image: UploadFile = File(...)):
    if image.content_type not in ("image/jpeg", "image/png"):
        raise HTTPException(415, "Please upload a JPG or PNG image.")
    data = image.file.read()
    if len(data) > 8_000_000:
        raise HTTPException(413, "Image too large (8 MB max).")
    shop = Shop(name=name, category=category, city=city)
    try:
        result = generate_from_photo(shop, data, image.content_type)
    except Exception:
        logging.exception("Photo model call failed")
        raise HTTPException(502, "The model call failed. Please try again.")
    offer_id = db.save_generation(shop.model_dump(), f"[photo] {image.filename}", result)
    return {"id": offer_id, **result}

@app.get("/api/offers")
def api_history():
    return db.history()


app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "static", html=True))
