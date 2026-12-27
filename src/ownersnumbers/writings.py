# SPDX-License-Identifier: MIT
"""How people really write figures in Thai and English mail and chat, put into the writing the Reader knows.

"14-19/12/69" · "10x50 กก." · "850/900 บาท" · "12 500 กก." · "28 ธ.ค.69" · "20 ธ.ค. 2569 ใบ" (2569 pieces, no year)"""
from __future__ import annotations

import re
from datetime import date

_MONTH = (r"(?:(?:ม\.ค|ก\.พ|มี\.ค|เม\.ย|พ\.ค|มิ\.ย|ก\.ค|ส\.ค|ก\.ย|ต\.ค|พ\.ย|ธ\.ค)\.?|[ก-ฮเ]\S{2,9}(?:คม|ยน|พันธ์)"
          r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?)")
_UNIT = (r"\s?(?:บาท|฿|THB|baht|กก|กิโล(?!เมตร)|kgs?\b|ตัน|tons?\b|MT\b|กระสอบ|ถุง|bags?\b|ลัง|กล่อง|ฟอง|ลิตร|ขวด|แพ็ค|ชิ้น"
         r"|ใบ(?!เสนอ|แจ้ง|ส่ง|เสร็จ|สั่ง|ลด|รับ|กำกับ)|ซอง|แผ่น|ม้วน|pcs\b|pieces?\b|units?\b)")
_RE_UNIT = re.compile(r"(?<=\d)" + _UNIT, re.I)
_DAY_SPAN = re.compile(r"(?<![\d/.-])(\d{1,2})-(?=\d{1,2}(/\d{1,2}(?:/\d{2,4})?)(?![\d/]))")
_REWRITE = (
    (_DAY_SPAN, r"\1 "),
    (re.compile(r"(\d" + _UNIT + r"\.?)(?=\d)", re.I), r"\1 "),                                # "2 ตัน6 ใบ"
    (re.compile(r"(?<=\d)\.-(?=\s?บาท)"), ""),
    # an account number in Thai bank writing, followed by another figure
    (re.compile(r"(?:(?<=\d)\s+)?(?<![\d-])(\d{3}-\d-\d{5}-\d|\d{3}-\d{6}-\d)(?=[\s,])"), r" ; \1 ;"),
    (re.compile(r"(?<=\d)[xX×*](?=\d)"), " x "),
    (re.compile(r"(?<![\d/.,])(\d[\d,.]*)/(?=\d[\d,.]*" + _UNIT + ")", re.I), r"\1 / "),
    (re.compile(r"(?<=\d) (?=\d{3}(?:\.\d+)?" + _UNIT + ")", re.I), " · "),
    (re.compile("(" + _MONTH + r")(?=\d\d(?:\d\d)?(?!\d))", re.I), r"\1 "),
    (re.compile("(" + _MONTH + r"(?:\s?\d{1,2})?,?\s?(?:พ\.ศ\.\s?)?(?:20|25)\d\d)(?=\s?[^\W\d])", re.I), r"\1 ·"),
)
_WEEKDAYS = (("จันทร์", "mon"), ("อังคาร", "tue"), ("พุธ", "wed"), ("พฤหัส", "thu"), ("ศุกร์", "fri"), ("เสาร์", "sat"), ("อาทิตย์", "sun"))
_RE_WEEKDAY = re.compile(r"วัน(จันทร์|อังคาร|พุธ|พฤหัส|ศุกร์|เสาร์|อาทิตย์)|\b(mon|tues|wednes|thurs|fri|satur|sun)day\b", re.I)
_RE_WEEKDAY_BARE = re.compile("|".join(th for th, _en in _WEEKDAYS))                    # "28 ธ.ค. ศุกร์นี้เก็บเงิน"

_NUM_WORDS = {"สอง": "2", "สาม": "3", "สี่": "4", "ห้า": "5", "หก": "6", "เจ็ด": "7", "แปด": "8", "เก้า": "9", "สิบ": "10"}
_RE_NUM_WORD = re.compile("(%s)\\s?(ใบ|ตัน|กระสอบ|ถุง|ลัง|กล่อง)" % "|".join(_NUM_WORDS))
_RE_SHORT_DAY = re.compile(r"(?<![\d/.,-])(\d{1,2})(?:\s?-\s?(\d{1,2}))?/(\d{1,2})(/\d{2,4})?(?![\d/])")
_RE_MORNING = re.compile(r"(?<!\d)(6|7|8|9|10|11)\s?โมง(?!\s?เย็น)")


def readable(text: str) -> str:
    """the text in a writing the Reader reads right"""
    for rx, to in _REWRITE:
        text = rx.sub(to, text)
    return text


def readable_source(text: str) -> str:
    """the same for a source, where "14-19/12/69" names both the 14th and the 19th"""
    return "\n".join([readable(text), *(a + b for a, b in _DAY_SPAN.findall(text))])


def without_weekdays(text: str) -> str:
    """full weekday names blanked at the same length: the word after a date often opens the next sentence"""
    for rx in (_RE_WEEKDAY, _RE_WEEKDAY_BARE):
        text = rx.sub(lambda m: "·" * len(m[0]), text)
    return text


def weekday_before(text: str, start: int, after: int) -> int | None:
    """the last weekday named within 25 characters before a date ("วันจันทร์หน้า 29 ธ.ค."), never one from before `after`"""
    said = _RE_WEEKDAY.findall(text[max(0, start - 25, after):start])
    word = (said[-1][0] or said[-1][1]).lower() if said else ""
    return next((i for i, (th, en) in enumerate(_WEEKDAYS) if word and (word == th or word.startswith(en))), None)


def unit_of(text: str, raw: str, end: int) -> str:
    """the unit of a number that cannot be read as one, "45O00 บาท" """
    m = _RE_UNIT.search(raw) or _RE_UNIT.match(text, end)
    return m[0].strip() if m else ""


def typed_forms(text: str, today: date) -> str:
    """For a chat as a source: what people type and the Reader does not know, written out. "29/09" · "14 -18/9/69" · "8โมง" · "สองใบ" """
    more = []
    for a, b, mo, y in _RE_SHORT_DAY.findall(text):
        for d in (a, b):
            if d and y:
                more.append("%s/%s%s" % (d, mo, y))
            elif d:
                try:
                    days = [date(today.year + k, int(mo), int(d)) for k in (-1, 0, 1)]
                except ValueError:                                # no such day in one of the years: not a date to add
                    continue
                more.append(min(days, key=lambda x: abs((x - today).days)).strftime("%d/%m/%Y"))
    more += ["%02d:00 น." % int(h) for h in _RE_MORNING.findall(text)]
    more += ["%s %s" % (_NUM_WORDS[n], unit) for n, unit in _RE_NUM_WORD.findall(text)]
    return "\n".join(more)
