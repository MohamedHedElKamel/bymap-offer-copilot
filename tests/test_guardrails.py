from datetime import date
from app.guardrails import check
from app.schema import TODO, Draft, Fact, Posts

TODAY = date(2026, 12, 17)  # Thursday
WORDS = "tuna pizza buy 2 get 1 free this weekend"


def draft(**changes):
    base = dict(title="Tuna pizza", products=["tuna pizza"], price=None,
                discount=Fact(value="buy 2 get 1 free", evidence="buy 2 get 1 free"),
                start_phrase="this weekend", end_phrase="this weekend", conditions=[],
                posts=Posts(fr="Pizza au thon", ar="بيتزا بالتن", derja="بيتزا بالتن"))
    return Draft(**(base | changes))


def test_weekend_and_free():
    offer, warnings = check(draft(), WORDS, TODAY)
    assert (offer.start_date, offer.end_date) == (date(2026, 12, 19), date(2026, 12, 20))
    assert offer.conditions == TODO
    assert any("free" in w for w in warnings)


def test_invented_price_is_removed():
    offer, warnings = check(draft(price=Fact(value="12", evidence="12 DT")), WORDS, TODAY)
    assert offer.price is None
    assert any("Price removed" in w for w in warnings)


def test_missing_price_and_date():
    offer, _ = check(draft(discount=None, start_phrase=None, end_phrase=None), WORDS, TODAY)
    assert offer.price == offer.start_date == offer.end_date == TODO


def test_invented_number_in_post():
    posts = Posts(fr="Seulement 15 DT", ar="بيتزا", derja="بيتزا")
    _, warnings = check(draft(posts=posts), WORDS, TODAY)
    assert any("numbers you did not give" in w for w in warnings)


def test_real_price_is_kept():
    words = "makloub 8,5 DT today"
    offer, _ = check(draft(price=Fact(value="8.5", evidence="8,5 DT"), discount=None,
                           start_phrase="today", end_phrase="today"), words, TODAY)
    assert offer.price == 8.5 and offer.start_date == TODAY


def test_free_without_purchase_is_not_flagged():
    _, warnings = check(draft(discount=None), "free coffee with any pizza today", TODAY)
    assert not any("free" in w for w in warnings)


def test_superlative_is_flagged():
    _, warnings = check(draft(), "the cheapest pizza in Tunisia", TODAY)
    assert any("superlative" in w for w in warnings)

def test_date_range_start_first_end_last():
    d = draft(start_phrase="du 20/12 au 24/12", end_phrase="du 20/12 au 24/12", discount=None)
    offer, _ = check(d, "pizza du 20/12 au 24/12", TODAY)
    assert (offer.start_date, offer.end_date) == (date(2026, 12, 20), date(2026, 12, 24))

def test_until_gives_only_an_end_date():
    d = draft(start_phrase="jusqu'au 31/12", end_phrase="jusqu'au 31/12", discount=None)
    offer, _ = check(d, "-20% jusqu'au 31/12", TODAY)
    assert offer.start_date == TODO and offer.end_date == date(2026, 12, 31)
