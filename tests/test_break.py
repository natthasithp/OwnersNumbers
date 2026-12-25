# SPDX-License-Identifier: MIT
"""Try to make it say "pass" when it should not. Every name and figure is invented."""
import datetime as dt
import random
import sys
import time
from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ownersnumbers import Reader, check

TEXT = "Pay 5,400 baht by Monday, 7 December 2026"
GOOD = {"order": "5400 baht, 2026-12-07"}


def boom():
    raise RuntimeError("database is down")


class Awkward(Exception):
    def __str__(self):
        raise RuntimeError("no text either")


def awkward():
    raise Awkward


def test_the_good_case_passes():
    assert check(TEXT, GOOD) and check(TEXT, GOOD).status == "pass"


@pytest.mark.parametrize("bad", [boom, awkward, None, b"5400", object(), float("nan"), float("inf"), Decimal("sNaN"), lambda: None, lambda: boom, lambda: lambda: "5400, 2026-12-07",
                                 lambda: b"x", ["5400", b"x"], {"a": {"b": object()}}, [boom], "9" * 200_001],
                         ids=lambda b: type(b).__name__)
def test_a_source_that_cannot_be_read_is_never_a_pass(bad):
    r = check(TEXT, {**GOOD, "second": bad})
    assert r.status == "not_checked" and not r and "second" in r.problems[0]
    alone = check(TEXT, {"only": bad})
    assert alone.status == "not_checked" and all(f.status != "unsourced" or "no such" in f.why for f in alone.findings)
    assert check("no figures", {"only": bad}).status == "not_checked"


def test_endless_nesting_is_not_checked():
    loop: list = []
    loop += [loop, loop]
    assert check(TEXT, {"s": loop}).status == "not_checked"


@pytest.mark.parametrize("empty", ["", [], {}, lambda: ""])
def test_an_empty_source_has_nothing(empty):
    r = check(TEXT, {"s": empty})
    assert r.status == "unsourced" and len(r.unsourced) == 2
    assert check(TEXT, {}).status == "unsourced"


@pytest.mark.parametrize("text", [None, 5, b"5", ["5"], "1" * 200_001])
def test_a_text_that_cannot_be_read(text):
    r = check(text, GOOD)
    assert r.status == "not_checked" and ("not a string" in r.problems[0] or "longer" in r.problems[0])


def test_a_wrong_weekday_is_wrong_even_when_a_source_is_down():
    assert check("Tuesday, 7 December 2026", {"s": boom, "t": "7 December 2026"}).status == "unsourced"


@pytest.mark.parametrize("kw", [
    {"decimal": ";"}, {"date_order": "YMD"}, {"today": "2026-12-07"}, {"locales": "en"}, {"locales": ["xx"]}, {"ignore": r"\d+"}, {"ignore": "5"},
    {"patterns": {"x": "("}}, {"no_such_setting": 1}, {"tolerance": 1}, {"tolerance": -0.1}, {"tolerance": True},
    {"tolerance": float("nan")}, {"tolerance": "0.1"}, {"max_chars": None}, {"locales": [{"months": ["("]}]}])
def test_a_wrong_setting_is_not_checked(kw):
    r = check(TEXT, GOOD, **kw)
    assert r.status == "not_checked" and r.problems


@pytest.mark.parametrize("sources", [None, "5400", [("a", "5400")], 5])
def test_wrong_sources(sources):
    assert check(TEXT, sources).status == "not_checked"


def test_a_crash_inside_is_not_checked(monkeypatch):
    monkeypatch.setattr(Reader, "figures", lambda *_: 1 / 0)
    assert check(TEXT, GOOD).status == "not_checked"
    monkeypatch.undo()
    monkeypatch.setattr(sys.modules["ownersnumbers.check"], "_judge", lambda *_: 1 / 0)
    assert check(TEXT, GOOD).status == "not_checked"


def test_unsourced_wins_over_not_checked():
    r = check("5 and 07/12/2026", {"s": "2026-12-07"})
    assert r.status == "unsourced" and len(r.not_checked) == 1
    assert "'5' at 0" in str(r)


@pytest.mark.parametrize("text, source, want", [
    ("5\u200b400 baht", "5400", "pass"),                      # an invisible character does not hide a digit
    ("5\u200b401 baht", "5400", "unsourced"),
    ("5\u00ad4\u20600\ufe0f1", "5400", "unsourced"),
    ("５，４０１", "5400", "unsourced"),                       # full-width
    ("๕,๔๐๑", "5400", "unsourced"),                           # Thai
    ("٥٤٠١", "5400", "unsourced"),                             # Arabic
    ("₅₄₀₁", "5400", "not_checked"),
    ("5²", "10² 5", "not_checked"),
    ("5½", "5", "not_checked"),
    ("Ⅷ", "8", "not_checked"),
    ("USD 500 US$ 600", "USD 500, USD 600", "pass"),
    ("USD500 US$ 5 million", "USD 500, USD 5", "unsourced"),
    ("500 $600", "500 $, 600 EUR", "unsourced"),
    ("$500 USD", "500 AUD", "unsourced"),
    ("$500 USD", "500 USD", "pass"),
    ("¥500", "500 JPY", "pass"),
    ("¥500", "500 THB", "unsourced"),
    ("1234567 kg", "1234567 baht", "unsourced"),
    ("-1234567", "1234567", "unsourced"),
    ("1234567 million", "1234567", "unsourced"),
    ("1234567890", "123-4-56789-0", "pass"),
    ("10:30", "2026-12-07T10:30:45", "pass"),
    ("10:30:45", "10:30", "unsourced"),
    ("10:30:00", "10:30", "pass"),
    ("10 AM", "10:30", "unsourced"),
    ("12 AM", "00:00", "pass"),
    ("12 PM", "00:00", "unsourced"),
    ("25:61", "25 61", "not_checked"),
    ("Friday", "11 December", "not_checked"),
    ("Friday", "December 2026", "unsourced"),
    ("Friday", "07/12/2026", "not_checked"),
    ("Monday 07/12/2026", "Monday 07/12/2026", "pass"),
    ("Tuesday 07/12/2026", "Tuesday 07/12/2026", "unsourced"),
    ("Monday 07/12/2026", "07/12/2026", "not_checked"),
    ("7 December 2569", "7 December 2569", "pass"),
    ("7 December 2570", "7 December 2026", "unsourced"),
    ("29 February 2027", "29 February", "unsourced"),
    ("7 December, 1000", "7 December and 1000", "pass"),
    ("7 December, 2000 kg", "7 December, 2 tonnes", "pass"),
    ("7 December, 2000", "7 December 2026, 2000", "unsourced"),
    ("7 ธ.ค. ค.ศ. 2569", "7 ธ.ค. 2569", "unsourced"),
    ("1234567 baht", "1234567 days", "unsourced"),
    ("10-12 boxes", "10 boxes and 12 boxes", "pass"),
    ("25/12/2026", "25 December 2026", "pass"),               # there is no month 25
    ("7 December 2026 (Tuesday)", "7 December 2026, 8 December 2026", "unsourced"),
    ("$500 EUR", "500 $", "unsourced"),
    ("USD 500 US$ 600", "USD 500, EUR 600", "unsourced"),
    ("500 $600", "500 EUR, 600 $", "pass"),
    ("29 February 2028", "29 February 2028", "pass"),
])
def test_tricks(text, source, want):
    r = check(text, {"s": source})
    assert r.status == want, str(r)


def test_an_own_pattern_does_not_swallow_the_weekday():
    r = check("Tuesday 7 December 2026", {"s": "7 December 2026"}, patterns={"day": r"\d+ December \d+"})
    assert [f.status for f in r.findings] == ["unsourced", "sourced"]


def test_ignore_covers_only_what_it_matches():
    assert check("page 3 of 50", {"s": ""}, ignore=[r"page \d+"]).status == "unsourced"
    r = check("123456", {"s": ""}, ignore=["123"])
    assert not r and r.findings


def test_a_very_long_text_is_quick():
    line = "Pay 5,400 baht by Monday, 7 December 2026 at 10:30, INV-2026-001, 1 234, "
    began = time.monotonic()
    r = check((line * 900)[:60_000], {"s": (line * 900)[:60_000]})
    assert time.monotonic() - began < 20 and len(r.findings) > 4_000
    for nasty in ("1" * 199_000, "1," * 90_000, "1 000" * 30_000, "a1-" * 60_000, "7 - " * 40_000, "Mon " * 40_000, " " * 199_000):
        began = time.monotonic()
        check(nasty, {"s": "5"})
        assert time.monotonic() - began < 20, nasty[:6]


# ---- any input -------------------------------------------------------------------------------------------------
@settings(max_examples=300, deadline=None)
@given(st.text(max_size=80), st.text(max_size=80))
def test_never_raises_and_never_passes_a_digit_nobody_has(text, source):
    r = check(text, {"s": source})
    assert r.status in ("pass", "unsourced", "not_checked")
    seen = set()
    for f in r.findings:
        assert text[f.figure.start:f.figure.end] == f.figure.raw
        seen |= set(range(f.figure.start, f.figure.end))
    assert all(i in seen for i, c in enumerate(text) if c.isdecimal())          # no digit goes unseen
    if any(c.isdecimal() for c in text) and not any(c.isnumeric() for c in source):
        assert r.status != "pass"


ALPHABET = "0123456789 .,:/-%$k฿๑๒ncAPM\u200b½"


@settings(max_examples=500, deadline=None)
@given(st.text(alphabet=ALPHABET, max_size=30))
def test_every_digit_is_seen_and_a_copy_passes_or_is_doubted(text):
    r = check(text, {"s": text})
    seen = {i for f in r.findings for i in range(f.figure.start, f.figure.end)}
    assert all(i in seen for i, c in enumerate(text) if c.isdecimal() or c == "½")
    assert r.status == "pass" or any("no such date" in f.why for f in r.unsourced), str(r)


@settings(max_examples=300, deadline=None)
@given(st.integers(0, 10**12), st.integers(0, 99), st.data())
def test_one_changed_digit_is_caught(whole, cents, data):
    text = "%s.%02d" % (format(whole, ","), cents)
    assert check("total " + text, {"s": Decimal("%d.%02d" % (whole, cents))})
    i = data.draw(st.sampled_from([i for i, c in enumerate(text) if c.isdigit()]))
    other = data.draw(st.sampled_from([c for c in "0123456789" if c != text[i]]))
    assert check("total " + text[:i] + other + text[i + 1:], {"s": Decimal("%d.%02d" % (whole, cents))}).status == "unsourced"


@settings(max_examples=300, deadline=None)
@given(st.dates(dt.date(1957, 1, 1), dt.date(2099, 12, 31)), st.integers(-400, 400), st.integers(0, 6))
def test_dates_in_any_writing(day, shift, weekday):
    thai = "มกราคม กุมภาพันธ์ มีนาคม เมษายน พฤษภาคม มิถุนายน กรกฎาคม สิงหาคม กันยายน ตุลาคม พฤศจิกายน ธันวาคม".split()
    names = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
    english = day.strftime("%B ") + str(day.day) + ", " + str(day.year)
    writings = [english, "%d %s %d" % (day.day, thai[day.month - 1], day.year + 543), day.isoformat(),
                "%s %d/%d/%d" % (names[day.weekday()], day.day, day.month, day.year)]
    for w in writings:
        assert check(w, {"s": day}, date_order="DMY"), w
        other = day + dt.timedelta(shift)
        assert check(w, {"s": other}, date_order="DMY").status == ("pass" if shift == 0 else "unsourced"), w
    assert bool(check(names[weekday] + ", " + english, {"s": day})) == (weekday == day.weekday())


def test_shuffled_figures_are_all_found():
    parts = ["5,400 baht", "7 December 2026", "10:30", "INV-7", "12%", "3 kg"]
    for seed in range(20):
        mixed = random.Random(seed).sample(parts, len(parts))
        assert len(check("; ".join(mixed), {"s": " | ".join(parts)}).findings) == 6
        assert check("; ".join(mixed), {"s": " | ".join(parts)})
