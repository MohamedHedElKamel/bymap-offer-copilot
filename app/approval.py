from .schema import TODO, Offer, Posts


def missing_fields(offer: Offer, posts: Posts) -> list[str]:
    """Fields the owner must still complete. Approval is refused while this list is not empty."""
    checks = {"price": offer.price, "start date": offer.start_date,
              "end date": offer.end_date, "conditions": offer.conditions}
    missing = [name for name, value in checks.items() if value == TODO]
    if not offer.title.strip():
        missing.append("title")
    missing += [f"post ({lang})" for lang, text in posts.model_dump().items() if not text.strip()]
    return missing
