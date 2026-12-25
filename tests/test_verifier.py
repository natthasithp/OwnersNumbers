# SPDX-License-Identifier: MIT
"""Cases an independent check of 0.1.0 found before release. Every figure is invented."""
import time

import pytest

from ownersnumbers import check

DAY = "2026-12-07"                                            # a Monday
BAD = [
    *[(t, DAY) for t in ("Tue: 7 Dec 2026", "Tue - 7 Dec 2026", "Tues – 7 December 2026", "7 December 2026 - Tue", "7 December 2026/Tue",
                         "Tue | 7 Dec 2026", "Tue [7 Dec 2026]", "7 Dec 2026 [Tue]", "Tue on 7 December 2026", "**Tue** 7 Dec 2026",
                         "อ. 7 ธ.ค. 2569", "พฤ. 7 ธ.ค. 2569", "Tue. 7 Dec. 2026")],
    ("Tuesday: 7 December 2026", "2026-12-07, 2026-12-08"),
    ("Mon-Tue 7-8 December 2026", "2026-12-07, 2026-12-09"),
    ("Tue-Wed 7-8 December 2026", "2026-12-07, 2026-12-08"),
    ("Due Dec. 9", "9 boxes"), ("Jan. 5", "Order 5 units, due 3 March"), ("Sept. 7, 2026", "7 boxes, ref year 2026"),
    ("December the 9th", "9 boxes"), ("7 ธันวา", "7 กล่อง"), ("วันที่ 9 เดือนธันวาคม พ.ศ. 2569", ["2026-12-07", "ผ่อน 9 เดือน"]),
    ("5 พันล้านบาท", "5000"), ("2 หมื่นล้านบาท", "20000"), ("3 แสนล้านบาท", "300000"), ("1 ล้านล้านบาท", "1000000"),
    ("5 thousand million baht", "5000 baht"), ("5 M baht", "5 baht"), ("5 lakh", "5"), ("5 crore", "5"),
    ("$.99", "$99"), ("฿.50", "50 บาท"), ("ราคา .25 บาท", "25 บาท"), ("discount .5%", "5%"), (".5", "5"), ("-.5", "0.5"),
    *[(t, "500 บาท") for t in ("500 US dollars", "500 U.S. dollars", "500 Australian dollars", "500 Swiss francs", "USD$500", "500 $US",
                               "Rs. 500", "500 SEK", "500 สตางค์")],
    ("A$500", "US$500"), ("HK$500", "US$500"), ("500 USDT", "500 USD"), ("5 mg", "5 g"), ("5 MB", "5 GB"), ("500‰", "500%"),
    ("500 bps", "500%"), ("5 hours", "05:00"), ("12 hours", "shift starts 12:00"), ("12 tonnes", "12000000"),
    ("➖500", "500"), ("⁻500", "500"), ("₋500", "500"), ("7 December in 2027", "7 December 2026, 2027"),
    ("7 December (2027)", "7 December 2026, 2027"), ("7 ธันวาคม ปี 2570", "7 ธันวาคม 2569, 2570"), ("5000-10001 บาท", "5000 ถึง 10000 บาท"),
    ("$5m", "5"), ("$5m", "$5"), ("500₪", "500 บาท"),
]
GOOD = [
    ("Monday, Dec. 7", DAY), ("Mon: 7 Dec. 2026", DAY), ("จ. 7 ธ.ค. 2569", DAY), ("7 Dec 2026 [Mon]", DAY), ("7 ธันวา 2569", DAY),
    ("วันที่ 7 เดือนธันวาคม พ.ศ. 2569", DAY), ("December the 7th, 2026", DAY), ("7 December (2026)", DAY), ("7 ธันวาคม ปี 2569", DAY),
    ("6 December 2026, Mon-Tue 7-8 December 2026", "2026-12-06, 2026-12-07, 2026-12-08"),
    ("Mon-Tue 7-8 December 2026", "2026-12-07, 2026-12-08"), ("7 ธ.ค. จ. เชียงใหม่", "7 ธ.ค."),
    ("5 พันล้านบาท", "5000000000"), ("5 thousand million baht", "THB 5 billion"), ("2 lakh", "200000"),
    ("$.99", "$0.99"), ("wait...5 boxes", "5 boxes"), ("500 US dollars", "USD 500"), ("A$500", "AUD 500"), ("50 สตางค์", "0.50 บาท"),
    ("1500-2000 บาท", [1500, 2000]), ("5000-10000 บาท", "5000 ถึง 10000 บาท"), ("FY 2025-2026", "2025, 2026"), ("02-1234567", "021234567"),
    ("The job takes 3 hours", {"hours": 3}), ("within 2 hours", "2 ชั่วโมง"), ("24h", "24"), ("10:30 hrs", "10:30"), ("10.30 hrs", "10:30"),
    ("from 10-5 cm", "10 and 5"), ("5678-1234", "56781234"),
    ("$5m", 5000000), ("1.5M baht", 1500000), ("$1.5bn", 1500000000), ("3pcs", {"qty": 3}), ("100ml", {"ml": 100}), ("5 GB", "5GB"),
    ("เวลา 9.00-17.00 น.", "09:00 17:00"), ("14.00-16.00 น.", "14:00, 16:00"), ("12 tonnes", {"tonnes": 12}),
]


@pytest.mark.parametrize("text, source", BAD)
def test_not_a_pass(text, source):
    assert not check(text, {"s": source}), str(check(text, {"s": source}).findings)


@pytest.mark.parametrize("text, source", GOOD)
def test_no_false_alarm(text, source):
    assert check(text, {"s": source}), str(check(text, {"s": source}))


@pytest.mark.parametrize("short", ["7 ธ.ค. 69", "7 Dec 26", "Dec 7 '26", "7-Dec-26", "07/12/26", "7/12/69"])
def test_a_short_year_needs_today(short):
    import datetime as dt
    kw = {"date_order": "DMY"}
    assert check(short, {"s": DAY}, **kw).status == "not_checked"
    assert check(short, {"s": DAY}, today=dt.date(2026, 11, 22), **kw)
    assert check(short, {"s": "2025-12-07"}, today=dt.date(2026, 11, 22), **kw).status == "unsourced"
    assert check("7 Dec 26 boxes", {"s": "26 boxes on 7 Dec"})


def test_a_long_run_of_blanks_is_quick():
    for a in ("7 December", "December 7", "7", "Mon", "7 -", "USD", "10:30", "5 million", "December", "7 Dec,", "7 of"):
        for blank in (" ", "\n", ", ", "- ", "(", "*"):
            began = time.monotonic()
            check(a + blank * 40_000 + "x", {"s": "5"})
            assert time.monotonic() - began < 3, (a, blank)
