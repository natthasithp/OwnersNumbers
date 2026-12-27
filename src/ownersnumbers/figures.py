# SPDX-License-Identifier: MIT
"""Find every figure in a text. No digit is ever dropped: what cannot be read comes back as kind "other"."""
from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal, InvalidOperation

from .writings import readable, unit_of, weekday_before, without_weekdays

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locales")
_LIST_KEYS = ("months", "weekdays", "weekdays_short", "weekdays_before", "weekday_joiners", "month_joiners",
              "year_joiners", "range_words", "time_24h", "time_24h_with_minutes")
_NUMBER = frozenset("0123456789.,/")
_A = "A-Za-zÀ-ɏ"
# where a figure may start: not inside a word, a code (AB-12) or another number
_B = r"(?<![%s0-9])(?<![%s][-_])(?<![0-9][.,:/'])" % (_A, _A)
# a sign that several currencies share
SHARED_SIGNS = {"$": {"USD", "AUD", "CAD", "SGD", "HKD", "NZD"}, "¥": {"JPY", "CNY"}}


@dataclass(frozen=True)
class Figure:
    kind: str                      # date · time · amount · code · other · or the name of your own pattern
    raw: str                       # as written in the text
    start: int
    end: int
    norm: str = ""                 # the same with plain digits, single spaces and no invisible characters
    value: Decimal | None = None   # amount, in the base unit
    number: Decimal | None = None  # amount as written: 12 for "12 kg", whose value is 12000 g
    unit: str = ""                 # amount: "%", "THB", "g" ... or "" when none was recognised · code, other: the unit right after it
    dates: frozenset = frozenset() # date: every possible (year or None, month, day or None); more than one = ambiguous
    weekday: int | None = None     # 0 = Monday: a short one next to the date, "Mon 7 Dec"
    said: int | None = None        # 0 = Monday: a full one named before the date, "Monday next week, 7 December"
    time: tuple = ()               # (hour, minute) or (hour, minute, second)
    digits: str = ""               # code made of digits: compared without its separators

    def on(self, today: date) -> tuple | None:
        """(year, month, day) of a date; without a year the nearest one to `today` · None = it names no day"""
        y, m, d = min(self.dates, key=lambda x: (x[0] or 0, x[1], x[2] or 0), default=(None, 0, None))
        if not d:
            return None
        return y or min((today.year + k for k in (-1, 0, 1)), key=lambda c: _days_off(c, m, d, today)), m, d


def load_locale(name) -> dict:
    """A built-in name ("en", "th"), a path to a JSON file, or a dict with the same keys."""
    if isinstance(name, dict):
        return name
    path = name if str(name).endswith(".json") else os.path.join(HERE, "%s.json" % name)
    with open(path, encoding="utf-8") as fh:
        got = json.load(fh)
    if not isinstance(got, dict):
        raise ValueError("a locale must be a JSON object")
    return got


def normalise(text: str) -> tuple:
    """(plain text, positions): any script's digits become 0-9, odd spaces and dashes plain ones, invisible characters go.
    positions[i] = where plain[i] stands in the original."""
    out, pos = [], []
    for i, c in enumerate(text):
        cat = unicodedata.category(c)
        if cat == "Cf" or c == "\u034f" or "\ufe00" <= c <= "\ufe0f":
            continue
        if cat == "Nd":
            c = str(unicodedata.decimal(c))
        elif cat == "Zs" or c == "\t":
            c = " "
        elif c in "\u2010\u2011\u2012\u2013\u2014\u2212\ufe63\uff0d\u2796\u207b\u208b":
            c = "-"
        elif c in "\u2019\u02bc":
            c = "'"
        elif "\uff01" <= c <= "\uff5e":                       # full-width signs, as in １，０００
            c = chr(ord(c) - 0xFEE0)
        elif c in "\u066b\u066c":                             # Arabic decimal and thousands signs
            c = "." if c == "\u066b" else ","
        out.append(c)
        pos.append(i)
    return "".join(out), pos


def same_unit(a: str, b: str) -> bool:
    """an amount without a unit fits any unit"""
    return not a or not b or a == b or a in SHARED_SIGNS.get(b, ()) or b in SHARED_SIGNS.get(a, ())


def _alt(words) -> str:
    return "|".join("(?:%s)" % w for w in words) or r"(?!)"


def _word(alts: str) -> str:
    """a locale word may stand right after a digit, but not run on into more Latin letters"""
    return r"(?:%s)(?![%s])" % (alts, _A)


@dataclass
class Reader:
    """The settings of one check, compiled once."""
    locales: tuple = ("en", "th")
    date_order: str | None = None
    today: date | None = None
    patterns: dict = field(default_factory=dict)
    ignore: tuple = ()

    def __post_init__(self):
        if self.date_order not in (None, "DMY", "MDY"):
            raise ValueError('date_order must be "DMY", "MDY" or None')
        if self.today is not None and not isinstance(self.today, date):
            raise ValueError("today must be a date")
        if isinstance(self.locales, (str, dict)) or isinstance(self.ignore, str):
            raise ValueError("locales and ignore must be lists")
        locs = [load_locale(x) for x in self.locales]
        words = {k: [w for loc in locs for w in loc.get(k, ())] for k in _LIST_KEYS}
        self._months = [(re.compile(m, re.I), i % 12 + 1) for i, m in enumerate(words["months"])]
        self._weekdays = [(re.compile(w, re.I), i % 7) for i, w in enumerate(words["weekdays"])]
        self._weekdays += [(re.compile(w, re.I), i % 7) for k in ("weekdays_short", "weekdays_before") for i, w in enumerate(words[k])]
        self._buddhist = any(loc.get("buddhist_era") for loc in locs)
        be, ce = (_alt([loc[k] for loc in locs if loc.get(k)]) for k in ("era_buddhist", "era_christian"))
        self._scales = [(re.compile(k, re.I), Decimal(v)) for loc in locs for k, v in loc.get("scales", {}).items()]
        self._units = [(re.compile(k, re.I), v, Decimal(1)) for loc in locs for k, v in loc.get("currencies", {}).items()]
        self._units += [(re.compile(k, re.I), v[0], Decimal(v[1])) for loc in locs for k, v in loc.get("units", {}).items()]
        month = _word(_alt(words["months"]))
        # every run of blanks is limited: an unlimited one makes a long blank text take hours
        rng = r"(?:\s{0,3}(?:-|,|&|%s)\s{0,3})" % _alt(words["range_words"])
        # "7 December, 1000" and "7 December, 2000 kg" hold no year
        counted = _word(_alt([k for loc in locs for part in ("scales", "currencies", "units") for k in loc.get(part, {})]))
        year = (r"(?:,?[\s(]{0,3}(?:(?:%s)\s{0,3})?(?:(?P<be>%s)|(?P<ce>%s))?\s{0,3}(?P<y>(?:19|2[014-6])\d\d)(?![\d]|[.,:/]\d|\s?(?:%s))"
                % (_alt(words["year_joiners"]), be, ce, counted))
        # "7 Dec 26": two digits are a year only behind ' or -, or when nothing follows that they could count
        short = r"|\s?'(?P<yy>\d\d)(?!\d)"
        shorter = short + r"|(?:-|(?<=-))(?P<yy2>\d\d)(?!\d)|\s{1,3}(?P<yy3>\d\d)(?=\s{0,3}(?:[.,;:)\]](?!\d)|\n|$))"
        day = r"[0-3]?\d(?:st|nd|rd|th)?"
        self._dm = re.compile(_B + r"(?P<days>(?:%s%s){0,4}%s)\s{0,3}(?:(?:%s)\s{0,3})?-?(?P<mon>%s)-?%s%s)?"
                              % (day, rng, day, _alt(words["month_joiners"]), month, year, shorter), re.I)
        self._md = re.compile(r"(?<![%s])(?P<mon>(?!may\b)(?i:%s))\s{0,3}(?:the\s{1,3})?(?P<days>%s(?:%s%s){0,4})(?![\d]|[.,:/]\d|\s?%%)(?i:%s%s)?)"
                              % (_A, month, day, rng, day, year, short))
        self._my = re.compile(r"(?<![%s])(?P<mon>%s)%s)" % (_A, month, year), re.I)
        self._ymd = re.compile(_B + r"(?P<y>[12]\d{3})(?P<s>[-/.])(?P<m>[01]?\d)(?P=s)(?P<d>[0-3]?\d)(?!\d|[-/.]\d)")
        self._num_date = re.compile(_B + r"(?<!\d-)(?P<a>[0-3]?\d)(?P<s>[-/.])(?P<b>[0-3]?\d)(?P=s)(?P<y>[12]\d{3}|\d\d)(?!\d|[-/.]\d)")
        full, short = _word(_alt(words["weekdays"])), _word(_alt(words["weekdays_short"]))
        before = _word(_alt(words["weekdays_before"]))
        junk = r"[\s,:|/\[\](){}*_~\"'-]"
        self._wd_before = re.compile(r"(?<![%s])(?P<w>%s|%s|%s)(?:%s|\.){0,12}(?:(?:%s)\s{0,3})?(?:the\s{1,3})?$"
                                     % (_A, full, short, before, junk, _alt(words["weekday_joiners"])), re.I)
        self._wd_range = re.compile(r"(?<![%s])(?P<w>%s|%s|%s)\.?%s$" % (_A, full, short, before, rng), re.I)
        self._wd_after = re.compile(r"%s{0,12}(?P<w>%s|%s)" % (junk, full, short), re.I)
        h24 = _word(_alt(words["time_24h"]))
        self._time = re.compile(r"(?:%s|(?<=\dT))(?P<h>[01]?\d|2[0-3])(?:(?P<s>[:.])(?P<m>[0-5]\d)(?::(?P<sec>[0-5]\d)(?:\.\d+)?)?)?"
                                r"(?:\s{0,3}(?:(?P<ap>[ap])\.?m\b\.?|(?P<h24>%s)|(?P<h24m>%s)|(?P<rng>(?=%s\d\d?\.\d\d\s?(?:%s)))))?(?![\d]|[.,:/]\d)"
                                % (_B, h24, _word(_alt(words["time_24h_with_minutes"])), rng, h24), re.I)
        cur = _alt([k for loc in locs for k in loc.get("currencies", {})])
        unit = _word(_alt([k for loc in locs for k in (*loc.get("currencies", {}), *loc.get("units", {}))]))
        scale = _word(_alt([k for loc in locs for k in loc.get("scales", {})]))
        self._amount = re.compile(
            r"(?:(?<![%s0-9])(?:(?<![0-9)])(?P<s1>-))?(?P<cur>%s)\s?(?P<s2>-)?|%s(?:(?<![0-9)])(?P<s3>-)(?=[.,]?\d))?)"
            r"(?P<n>(?:(?<![.,])\.)?\d+(?:[.,']\d+)*)(?![/:]\d)(?:(?:st|nd|rd|th)(?![%s]))?(?:\s?(?P<sc>%s(?:\s?%s){0,2}|(?(cur)m(?![%s])|(?!))))?"
            # "USD 500 US$ 600" and "500 $600": that second sign belongs to the next number
            r"(?:(?(cur)(?!\s?(?:%s)\s?-?\d)|(?!\s?(?:%s)-?\d))\s?(?P<u>%s))?(?![%s0-9])"
            % (_A, cur, _B, _A, scale, scale, _A, cur, cur, unit, _A), re.I)
        self._code = re.compile(r"(?<![%s0-9])(?:[%s]+[-_]?\d|\d+[%s])[%s0-9]*(?:[-_/.][%s0-9]+)*" % ((_A,) * 5))
        self._account = re.compile(_B + r"(?:\+?\d+(?:-\d+)+|[+0]\d*(?:[ -]\d+)+|\+\d+)(?![%s0-9]|[.,:/]\d)" % _A)
        self._spaced = re.compile(_B + r"\d{1,3}(?: \d{3})+(?![\d])(?:[.,]\d+)?")
        self._scale_words = re.compile("|".join("(?P<s%d>%s)" % (i, k.pattern) for i, (k, _) in enumerate(self._scales)) or r"(?!)", re.I)
        self._own = [(str(k), re.compile(p)) for k, p in dict(self.patterns).items()]
        self._ignored = [re.compile(p) for p in self.ignore]

    def read(self, text: str) -> tuple:
        """(text, figures): the text in a readable writing, and every figure with its place in that text. A date carries
        the weekday named before it."""
        if not isinstance(text, str):
            raise TypeError("text must be a string, not %s" % type(text).__name__)
        text, out, after = readable(text), [], 0
        for f in self.figures(without_weekdays(text)):
            if f.kind == "date" and all(d for _y, _m, d in f.dates):
                said, after = weekday_before(text, f.start, after), f.end
                f = replace(f, said=said)
            elif f.kind in ("code", "other"):
                f = replace(f, unit=unit_of(text, f.raw, f.end))
            out.append(f)
        return text, out

    # ---- reading ---------------------------------------------------------------------------------------------
    def figures(self, text: str) -> list:
        """Every figure, in the order of the text."""
        if not isinstance(text, str):
            raise TypeError("text must be a string, not %s" % type(text).__name__)
        plain, pos = normalise(text)
        out, taken = [], bytearray(len(plain))

        def add(kind, a, b, **kw):
            while a < b and plain[a].isspace():
                a += 1
            while b > a and plain[b - 1].isspace():
                b -= 1
            if a == b or any(taken[a:b]):
                return False
            taken[a:b] = b"\1" * (b - a)
            s, e = pos[a], pos[b - 1] + 1
            out.append(Figure(kind, text[s:e], s, e, " ".join(plain[a:b].split()), **kw))
            return True

        for rx in self._ignored:
            for m in rx.finditer(plain):
                taken[m.start():m.end()] = b"\1" * (m.end() - m.start())
        for kind, rx in self._own:
            for m in rx.finditer(plain):
                add(kind, m.start(), m.end())
        for i, c in enumerate(plain):                         # ½, ², ①, Ⅷ: with the digits they are written on
            if c > "\x7f" and unicodedata.category(c) in ("No", "Nl") and not taken[i]:
                a, b = i, i + 1
                while a and plain[a - 1] in _NUMBER and not taken[a - 1]:
                    a -= 1
                while b < len(plain) and (plain[b] in _NUMBER or unicodedata.category(plain[b]) in ("No", "Nl")) and not taken[b]:
                    b += 1
                add("other", a, b)
        dated = self._dates(plain, add)
        self._weekday_words(plain, taken, dated, add)
        for m in self._time.finditer(plain):
            if m["ap"] or m["h24"] or m["s"] == ":" or (m["s"] and (m["h24m"] or m["rng"] is not None)):
                h = int(m["h"])
                if m["ap"] and not 1 <= h <= 12:
                    continue
                if m["ap"]:
                    h = h % 12 + (12 if m["ap"] in "pP" else 0)
                add("time", m.start(), m.end(), time=(h, int(m["m"] or 0)) + ((int(m["sec"]),) if m["sec"] else ()))
        for m in self._account.finditer(plain):
            digits = re.sub(r"\D", "", m[0])
            two = re.fullmatch(r"([1-9]\d*)-([1-9]\d*)", m[0])
            if two and int(two[1]) < int(two[2]) and len(two[2]) < 9:
                continue                                      # 5000-10000 is a range
            if len(digits) >= 7:
                add("code", m.start(), m.end(), digits=digits)
        amounts = list(self._amount.finditer(plain))
        k = 0
        for m in self._code.finditer(plain):                  # "1.5bn" and "3kg" are amounts, not codes
            while k < len(amounts) and amounts[k].end() < m.end():
                k += 1
            if k == len(amounts) or amounts[k].start() > m.start():
                add("code", m.start(), m.end())
        for m in self._spaced.finditer(plain):                # "1 234": one number or two? only the same writing counts
            add("other", m.start(), m.end())
        for m in amounts:
            value = self._number(m["n"])
            if value is None:
                continue
            if len(m["n"]) > 1 and m["n"][0] == "0" and m["n"].isdigit():
                add("code", m.start(), m.end(), digits=m["n"])
                continue
            unit, near = "", plain[max(0, m.start() - 1):m.start()] + plain[m.end():m.end() + 1]
            if any(unicodedata.category(c) == "Sc" or c in "‰‱°" for c in near) and not (m["cur"] or m["u"]):
                continue                                      # a sign nobody taught it: "other"
            if m["sc"] in ("m", "M"):
                value *= 1000000
            else:
                for w in self._scale_words.finditer(m["sc"] or ""):
                    value *= self._scales[int(w.lastgroup[1:])][1]
            number = value
            names = [x for x in (m["cur"], m["u"]) if x]
            for name in names:
                got, factor = next((u, f) for rx, u, f in self._units if rx.fullmatch(name))
                value *= factor
                if not unit or got in SHARED_SIGNS.get(unit, ()):
                    unit = got                                # "$500 USD"
                elif not same_unit(unit, got):
                    unit = "%s %s" % (unit, got)
            if m["s1"] or m["s2"] or m["s3"]:
                value, number = -value, -number
            long = m["n"].isdigit() and len(m["n"]) >= 7 and not unit and value == Decimal(m["n"])
            add("amount", m.start(), m.end(), value=value, number=number, unit=unit, digits=m["n"] if long else "")
        for m in re.finditer(r"\d(?:[\d.,:/'-]*\d)?", plain):  # whatever is left: nothing with a digit goes unseen
            a = m.start()
            while a < m.end():
                b = a
                while b < m.end() and not taken[b]:
                    b += 1
                if any(c.isdigit() for c in plain[a:b]):
                    add("other", a, b)
                a = b + 1
        return sorted(out, key=lambda f: f.start)

    def _number(self, raw: str) -> Decimal | None:
        """None when it is written another way: 1.234,56 is not read as something else."""
        raw = "0" + raw if raw[0] in ".," else raw
        if not re.fullmatch(r"(?:\d+|\d{1,3}(?:[,']\d{3})+)(?:\.\d+)?", raw):
            return None
        try:
            return Decimal(re.sub("[,']", "", raw))
        except InvalidOperation:
            return None

    def _year(self, m) -> int | None:
        g = m.groupdict()
        if not g.get("y"):
            return None
        y = int(g["y"])
        if g.get("be") or (self._buddhist and not g.get("ce") and 2400 <= y <= 2699):
            y -= 543
        return y

    def _dates(self, plain, add) -> list:
        """Add every date; returns [(start, end, index)] for the weekday step."""
        found = []

        def put(m, days):
            found.append((m.start(), m.end(), frozenset(days)))

        for m in self._ymd.finditer(plain):
            put(m, [(self._year(m), int(m["m"]), int(m["d"]))])
        for m in self._num_date.finditer(plain):
            a, b = int(m["a"]), int(m["b"])
            years = [self._year(m)] if len(m["y"]) == 4 else self._short_years(int(m["y"]))
            ways = {"DMY": [(b, a)], "MDY": [(a, b)], None: [(b, a), (a, b)]}[self.date_order]
            days = {(y, mo, d) for y in years for mo, d in ways}
            real = {x for x in days if _real(*x)}
            put(m, real or days)
        for rx in (self._dm, self._md):
            for m in rx.finditer(plain):
                mon = next(i for r, i in self._months if r.fullmatch(m["mon"]))
                g = m.groupdict()
                yy = g.get("yy") or g.get("yy2") or g.get("yy3")
                years = self._short_years(int(yy)) if yy else [self._year(m)]
                for n in re.finditer(r"\d+", m["days"]):
                    s = m.start("days") + n.start()
                    first, last = n.start() == 0, n.end() >= len(m["days"].rstrip("stndrhSTNDRH"))
                    a = m.start() if (first and rx is self._md) or (first and last) else s
                    b = m.end() if last else s + len(n[0])
                    found.append((a, b, frozenset((y, mon, int(n[0])) for y in years)))
        for m in self._my.finditer(plain):
            if m["y"]:
                put(m, [(self._year(m), next(i for r, i in self._months if r.fullmatch(m["mon"])), None)])
        done, used = [], bytearray(len(plain))
        for a, b, days in found:
            if not any(used[a:b]):
                used[a:b] = b"\1" * (b - a)
                done.append((a, b, days))
        return sorted(done, key=lambda x: x[0])

    def _short_years(self, yy: int) -> list:
        years = [2000 + yy] + ([2500 + yy - 543] if self._buddhist else [])
        return [min(years, key=lambda y: abs(y - self.today.year))] if self.today else years

    def _weekday_words(self, plain, taken, dated, add) -> None:
        """A weekday right before a date belongs to it, else right after it; any other is not a figure."""
        used = []
        names = {}
        for i, (a, b, _d) in enumerate(dated):
            w = self._wd_before.search(plain, max(0, a - 40, dated[i - 1][1] if i else 0), a)
            if w and i not in names:
                names[i] = w
                used.append(w.span("w"))
                first = self._wd_range.search(plain, max(0, w.start("w") - 30, dated[i - 1][1] if i else 0), w.start("w"))
                if first and i + 1 < len(dated) and dated[i + 1][0] - b < 8:     # "Mon-Tue 7-8 December"
                    names[i], names[i + 1] = first, w
                    used.append(first.span("w"))
        for i, (a, b, _d) in enumerate(dated):
            w = self._wd_after.match(plain, b)
            if i not in names and w and w.span("w") not in used:
                names[i] = w
                used.append(w.span("w"))
        for i, (a, b, days) in enumerate(dated):
            wd = next((n for r, n in self._weekdays if r.fullmatch(names[i]["w"])), None) if i in names else None
            if add("date", a, b, dates=days, weekday=wd) and i in names:
                x, y = names[i].span("w")
                taken[x:y] = b"\1" * (y - x)


def _real(y, m, d) -> bool:
    try:
        date(y or 2024, m, d or 1)
        return True
    except ValueError:
        return False


def _days_off(y: int, m: int, d: int, today: date) -> int:
    try:
        return abs((date(y, m, d) - today).days)
    except ValueError:                                        # 29 February
        return 10 ** 6
