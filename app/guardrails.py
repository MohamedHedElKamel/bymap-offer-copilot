"""Guardrails: check everything the model produced against the owner's own words.

Principle: the model is never trusted. A value survives only if it can be traced
back to the input; otherwise it is removed or marked "to complete".
"""
import re
from datetime import date, timedelta
from .schema import TODO, Draft, Offer

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
CURRENCY = r"(dt\b|tnd\b|dinars?\b|د\.?ت|دينار|دنانير)"
FREE = r"\bfree\b|\bgratuite?s?\b|\boffert|مجان|بلاش|فابور"
PURCHASE = r"\bbuy\b|\bpurchase\b|\bachet|اشتري|اشري|اشتر|شراء|\bchri\b"
SUPERLATIVE = r"\bcheapest\b|\bbest\b|moins chers?\b|\bmeilleure?s?\b|أرخص|ارخص|أحسن|احسن|أفضل"


def norm(text: str) -> str:
    return " ".join(text.translate(DIGITS).lower().split())


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", norm(text))}


def misleading(text: str) -> list[str]:
    """Flag wording a shop could be blamed for. Rules are plain regexes so they are easy to audit."""
    found = []
    # "free" is only misleading when something must be bought to get it.
    if re.search(FREE, text) and re.search(PURCHASE, text):
        found.append("'free' while a purchase is required")
    if re.search(SUPERLATIVE, text):
        found.append("unprovable superlative (cheapest, best...)")
    return found


def quoted(evidence: str, source: str) -> bool:
    return bool(evidence.strip()) and norm(evidence) in norm(source)


def resolve_dates(phrase: str | None, source: str, today: date, end: bool) -> date | str:
    """Dates are computed here, never by the model. Weekend = Saturday and Sunday."""
    if not phrase or not quoted(phrase, source):
        return TODO
    p = norm(phrase)
    matches = list(re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", p))
    if matches:
        # One date with "until" gives only an end; with "from" it gives only a start.
        if len(matches) == 1 and not end and re.search(r"jusqu|until|\btill\b|حتى", p):
            return TODO
        if len(matches) == 1 and end and re.search(r"à partir|a partir|\bfrom\b|\bdès\b|depuis|ابتداء", p):
            return TODO
        # "du 20/12 au 24/12": the start is the first date, the end is the last one.
        m = matches[-1] if end else matches[0]
        try:
            d = date(int(m[3] or today.year), int(m[2]), int(m[1]))
            return d.replace(year=d.year + 1) if not m[3] and d < today else d
        except ValueError:
            return TODO
    if re.search(r"next|prochain|الجاي", p):
        return TODO  # ambiguous: ask the owner
    if re.search(r"week-?end|ويكاند|نهاية الأسبوع|آخر الأسبوع", p):
        if today.weekday() == 6:
            return today
        saturday = today + timedelta(days=5 - today.weekday())
        return saturday + timedelta(days=1) if end else saturday
    if re.search(r"today|aujourd|اليوم", p):
        return today
    if re.search(r"tomorrow|demain|غدوة|غدا", p):
        return today + timedelta(days=1)
    return TODO


def check(draft: Draft, source: str, today: date) -> tuple[Offer, list[str]]:
    warnings = []

    def supported(fact):
        # A fact is kept only if the quote is really in the input and the numbers match the quote.
        return quoted(fact.evidence, source) and numbers(fact.value) <= numbers(fact.evidence)

    price = None
    if f := draft.price:
        has_currency = re.search(CURRENCY, norm(f.evidence))
        if supported(f) and has_currency and len(numbers(f.value)) == 1:
            price = numbers(f.value).pop()
        else:
            warnings.append(f"Price removed, not clearly stated: {f.value}")

    discount = None
    if f := draft.discount:
        if supported(f):
            discount = f.value
        else:
            warnings.append(f"Discount removed, not in your words: {f.value}")

    if price is None and discount is None:
        price = TODO

    conditions = [c.value for c in draft.conditions if supported(c)]
    warnings += [f"Condition removed, not in your words: {c.value}"
                 for c in draft.conditions if not supported(c)]

    # Dates: the model only points at a phrase; the code computes the real date.
    start = resolve_dates(draft.start_phrase, source, today, end=False)
    stop = resolve_dates(draft.end_phrase, source, today, end=True)
    if TODO not in (start, stop) and stop < start:
        warnings.append("End date is before start date")
        stop = TODO

    # Posts may only contain numbers the owner gave, plus the resolved dates.
    allowed = numbers(source)
    for d in (start, stop):
        if d != TODO:
            allowed |= {d.day, d.month, d.year}

    posts = draft.posts.model_dump()
    for lang, text in posts.items():
        if extra := numbers(text) - allowed:
            warnings.append(f"Post ({lang}) contains numbers you did not give: {sorted(extra)}")

    # Check the owner's words AND the generated posts: the model may add a claim of its own.
    everything = norm(" ".join([source, *posts.values()]))
    warnings += [f"Misleading wording: {w}" for w in misleading(everything)]

    offer = Offer(title=draft.title, products=draft.products, price=price, discount=discount,
                  start_date=start, end_date=stop, conditions=conditions or TODO)
    return offer, warnings