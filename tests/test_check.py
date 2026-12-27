# SPDX-License-Identifier: MIT
"""What passes and what does not. Every name and figure is invented."""
import datetime as dt
from decimal import Decimal

import pytest

from ownersnumbers import check, readable, typed_forms

TODAY = dt.date(2026, 11, 22)


def assert_sourced(text, sources, **kw):
    report = check(text, sources, **kw)
    assert report, str(report)


def status(text, source, **kw):
    return check(text, {"s": source}, **kw).status


PASSES = [
    ("Delivery on Monday, 7 December 2026 at 10:30 AM.", "mon 7 Dec 2026, 10:30"),
    ("Delivery on December 7th, 2026", "2026-12-07"),
    ("Total $1,234.50", "total: 1234.5"),
    ("Total USD 1,234.50", "$1234.50"),
    ("12 tonnes", "12,000 kg"),
    ("about 1.2 million baht", "THB 1,200,000"),
    ("10%", "ten percent is 10 percent"),
    ("Invoice INV-2026-001", "see inv-2026-001"),
    ("Account 123-4-56789-0", "account 1234567890"),
    ("version 1.2.3 and 7/12", "1.2.3, 7/12"),
    ("7-9 December", "7 December, 9 December"),
    ("December 2026", "7 December 2026"),
    ("See you on Friday", "2026-12-10"),                      # a weekday alone is not a figure
    ("7 December 2026. Tuesday we call", "7 December 2026"),    # it opens the next sentence
    ("no figures at all", ""),
    ("ส่งวันจันทร์ที่ ๗ ธันวาคม ๒๕๖๙ เวลา 10.30 น.", "7 Dec 2026 10:30"),
    ("ยอด 57,450 บาท", "57450"),
    ("ยอด 5 หมื่นบาท", "50,000"),
    ("7 ธ.ค. 2569", "7 ธันวาคม 2026"),
    ("7 ธ.ค. พ.ศ. 2569", "7 ธ.ค. ค.ศ. 2026"),
    ("-500", "it went down by -500"),
    ("3rd floor", "floor 3"),
]
FAILS = [
    ("7 December 2026", "8 December 2026"),
    ("7 December 2026", "7 December 2025"),
    ("Tuesday, 7 December 2026", "7 December 2026"),
    ("7 December 2026 (Tue)", "7 December 2026"),
    ("วันอังคารที่ 7 ธันวาคม 2569", "7 ธันวาคม 2569"),
    ("31 February 2026", "31 February 2026"),
    ("10:30 PM", "10:30"),
    ("$1,234.50", "$1,234.60"),
    ("1.234", "1,234"),
    ("500 kg", "500 litres"),
    ("USD 500", "EUR 500"),
    ("5 million", "5"),
    ("5k", "5"),
    ("INV-2026-001", "INV-2026-010 and 2026 and 001"),
    ("123-4-56789-0", "123-4-56789-1"),
    ("-500", "500"),
    ("5%", "5 days"),
    ("COVID-19", "19"),
    ("7 ธ.ค. พ.ศ. 2026", "7 ธ.ค. 2026"),
    ("007", "7"),
    ("10-12 boxes", "10 boxes"),
]
CANNOT_TELL = [
    ("07/12/2026", "7 December 2026"),
    ("7 December 2026", "07/12/2026"),
    ("7 December 2026", "7 December"),
    ("Monday, 7 December", "7 December"),
    ("1.234,56", "1234.56"),
    ("10,00", "1000"),
    ("1 234", "1 and 234"),
    ("10²", "10"),
    ("½", "0.5"),
    ("7/12", "7 and 12"),
    ("3.4.5", "3 4 5"),
]


@pytest.mark.parametrize("text, source", PASSES)
def test_sourced(text, source):
    assert_sourced(text, {"s": source})


@pytest.mark.parametrize("text, source", FAILS)
def test_unsourced(text, source):
    assert status(text, source) == "unsourced"


@pytest.mark.parametrize("text, source", CANNOT_TELL)
def test_not_checked(text, source):
    assert status(text, source) == "not_checked"


def test_settings_settle_a_doubt():
    assert status("07/12/2026", "7 December 2026", date_order="DMY") == "pass"
    assert status("07/12/2026", "7 December 2026", date_order="MDY") == "unsourced"
    assert status("7 December 2026", "7 December", today=TODAY) == "pass"
    assert status("Monday, 7 December", "7 December", today=TODAY) == "pass"
    assert status("Tuesday, 7 December", "7 December", today=TODAY) == "unsourced"
    assert status("5 January 2026", "5 January", today=TODAY) == "unsourced"      # the nearest one is 2027
    assert status("7/12/26", "2026-12-07", date_order="DMY", today=TODAY) == "pass"
    assert status("7/12/69", "2026-12-07", date_order="DMY", today=TODAY) == "pass"
    assert status("7 December 2569", "7 December 2026", locales=["en"]) == "unsourced"


def test_own_patterns_and_locale(tmp_path):
    assert status("order 55/2026-X", "ORDER 55/2026-x", patterns={"order": r"(?i)order \d+/\d+-\w"}) == "pass"
    r = check("order 56/2026-X", {"s": "order 55/2026-X"}, patterns={"order": r"order \d+/\d+-\w"})
    assert [(f.figure.kind, f.status) for f in r.findings] == [("order", "unsourced")]
    german = {"months": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
                         "November", "Dezember"], "units": {"Kisten?": ["box", "1"]}}
    assert status("7 Dezember 2026, 5 Kisten", ["2026-12-07", "5 Kisten"], locales=[german]) == "pass"
    path = tmp_path / "de.json"
    path.write_text(__import__("json").dumps(german), encoding="utf-8")
    assert status("5 Kisten", "5 kg", locales=[str(path), "en"]) == "unsourced"


def test_structured_sources():
    src = {"order": {"total": 1234.5, "when": dt.datetime(2026, 12, 7, 10, 30), "open": True, "note": None,
                     "lines": [{"qty": 3, "price": Decimal("411.50")}]}}
    assert_sourced("3 pieces at 411.50 = 1,234.50 on 7 December 2026, 10:30", src)
    assert check("1", {"s": True}).status == "unsourced"
    assert_sourced("at 9:15", {"s": dt.time(9, 15)})
    assert_sourced("12", {"s": lambda: [12]})


def test_position_and_source_name():
    text = "Pay ๑,๒๐๐ บาท by 10:00"
    r = check(text, {"mail": "1200", "chat": "10:00"})
    assert [(r.text[f.figure.start:f.figure.end], f.source) for f in r.findings] == [("๑,๒๐๐ บาท", "mail"), ("10:00", "chat")]


def test_weekday_belongs_to_its_own_date():
    r = check("Monday 7 December 2026 and 8 December 2026, Wednesday 9 December 2026", {"s": "2026-12-07 2026-12-08 2026-12-09"})
    assert r, str(r)


DMY = {"date_order": "DMY", "today": TODAY}
HOW_PEOPLE_WRITE = [
    ("ส่ง 14/12/69 และ 19/12/69", "ขอวันที่ 14-19/12/69", "pass"), ("ส่ง 15/12/69", "ขอวันที่ 14-19/12/69", "unsourced"),
    ("14-19/12/69", "14-19/12/69", "pass"), ("14-20/12/69", "14-19/12/69", "unsourced"),
    ("10x50 กก.", "50 กก. 10 ถุง", "pass"), ("10x55 กก.", "50 กก. 10 ถุง", "unsourced"),
    ("850/900 บาท", "850 บาท 900 บาท", "pass"), ("850/950 บาท", "850 บาท 900 บาท", "unsourced"),
    ("28 ธ.ค.69", "2026-12-28", "pass"), ("29 ธ.ค.69", "2026-12-28", "unsourced"),
    ("2 ตัน6 ใบ", "2 ตัน, 6 ใบ", "pass"), ("2 ตัน7 ใบ", "2 ตัน, 6 ใบ", "unsourced"),
    ("1,000.- บาท", "1000", "pass"), ("1,001.- บาท", "1000", "unsourced"),
    ("วันจันทร์หน้า 7 ธ.ค.", "7 ธ.ค.", "pass"), ("วันอังคารหน้า 7 ธ.ค.", "7 ธ.ค.", "unsourced"),
    ("Tuesday next week, 7 December", "7 December", "unsourced"), ("7 ธ.ค. ศุกร์นี้เก็บเงิน", "7 ธ.ค.", "pass"),
]


@pytest.mark.parametrize("text, source, want", HOW_PEOPLE_WRITE)
def test_how_people_write(text, source, want):
    assert status(text, source, **DMY) == want


def test_a_wrong_weekday_is_said_apart_from_the_lookup():
    (f,) = check("Tuesday 7 December 2026", {"s": "7 December 2026"}).findings
    assert f.status == "sourced" and f.clash == "2026-12-07 is a Monday, not a Tuesday"
    (f,) = check("Monday 7 December 2026", {"s": "7 December 2026"}).findings
    assert f.status == "sourced" and not f.clash


def test_a_number_that_cannot_be_read_keeps_its_unit():
    r = check("45O00 บาท, A-7", {"s": "45000"})
    assert [(f.figure.kind, f.figure.unit) for f in r.findings][-1] == ("code", "") and "บาท" in [f.figure.unit for f in r.findings]


def test_typed_forms():
    assert typed_forms("ส่ง 5/12 ตอน 8โมง สองใบ, 14 -18/9/69", TODAY).split("\n") == ["05/12/2026", "14/9/69", "18/9/69", "08:00 น.", "2 ใบ"]
    assert typed_forms("31/2 and 8โมงเย็น", TODAY) == ""
    assert readable("5 กก.") == "5 กก."
