from datetime import date
from app import db
from app.approval import missing_fields
from app.schema import TODO, Offer, Posts

POSTS = Posts(fr="a", ar="b", derja="c")


def offer(**changes):
    base = dict(title="T", products=["x"], price=None, discount="-20%",
                start_date=date(2026, 12, 19), end_date=date(2026, 12, 20), conditions=[])
    return Offer(**(base | changes))


def test_complete_offer_has_nothing_missing():
    assert missing_fields(offer(), POSTS) == []


def test_to_complete_blocks_approval():
    missing = missing_fields(offer(price=TODO, end_date=TODO, conditions=TODO), POSTS)
    assert missing == ["price", "end date", "conditions"]


def test_history_keeps_generated_and_approved(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB", tmp_path / "t.db")
    oid = db.save_generation({"name": "S"}, "words", {"offer": {"title": "generated"}})
    db.approve(oid, {"offer": {"title": "edited"}})
    row = db.get(oid)
    assert row["status"] == "approved"
    assert "generated" in row["generated"] and "edited" in row["approved"]
