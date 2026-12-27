# SPDX-License-Identifier: MIT
"""Compare the figures of a text with the sources the caller hands in. Three answers: sourced, unsourced, not checked.

The rule behind every line here: a doubt is never a pass. A source that raises, a setting that makes no sense, a date that
can be read two ways or a crash in this file all end as NOT CHECKED, and check() itself never raises."""
from __future__ import annotations

import datetime as dt
import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from decimal import Decimal

from .figures import Figure, Reader, same_unit
from .writings import readable_source

SOURCED, UNSOURCED, NOT_CHECKED, PASS = "sourced", "unsourced", "not_checked", "pass"
MAX_CHARS = 200_000
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


@dataclass(frozen=True)
class Finding:
    figure: Figure
    status: str                    # sourced · unsourced · not_checked
    why: str = ""
    source: str = ""               # the name of the source that has it
    clash: str = ""                # the weekday named before a date is not that day's, whatever the sources say


@dataclass(frozen=True)
class Report:
    """True only when every figure was found in a source and everything could be read."""
    findings: tuple = ()
    problems: tuple = ()           # why the check as a whole is not complete
    text: str = ""                 # the text as it was read: the figures' places are places in this one

    @property
    def status(self) -> str:
        if self.unsourced:
            return UNSOURCED
        return NOT_CHECKED if self.problems or self.not_checked else PASS

    @property
    def unsourced(self) -> list:
        return [f for f in self.findings if f.status == UNSOURCED or f.clash]

    @property
    def not_checked(self) -> list:
        return [f for f in self.findings if f.status == NOT_CHECKED and not f.clash]

    def __bool__(self) -> bool:
        return self.status == PASS

    def __str__(self) -> str:
        lines = ["%s: %d figures, %d unsourced, %d not checked" % (
            self.status, len(self.findings), len(self.unsourced), len(self.not_checked))]
        lines += ["  %s %s %r at %d: %s" % (UNSOURCED if f.clash else f.status, f.figure.kind, f.figure.raw, f.figure.start, f.clash or f.why)
                  for f in self.findings if f.status != SOURCED or f.clash]
        return "\n".join(lines + ["  not checked: %s" % p for p in self.problems])


@dataclass
class _Source:
    name: str
    marks: set = field(default_factory=set)      # every figure as written
    amounts: dict = field(default_factory=dict)  # value -> units
    numbers: dict = field(default_factory=dict)  # number as written -> True when it stands there without a unit
    dates: dict = field(default_factory=dict)    # one figure per different date
    times: set = field(default_factory=set)
    digits: set = field(default_factory=set)

    def add(self, f: Figure) -> None:
        self.marks.add((f.kind if f.kind == "other" else "", f.norm.casefold()))
        if f.value is not None:
            self.amounts.setdefault(f.value, set()).add(f.unit)
            self.numbers[f.number] = self.numbers.get(f.number, False) or not f.unit
        if f.dates:
            self.dates[f.dates, f.weekday, f.norm] = f
        if f.kind == "time":
            self.times.add(f.time)
        if f.digits:
            self.digits.add(f.digits)


class _Unreadable(Exception):
    pass


def check(text, sources, **settings) -> Report:
    """Look up every figure of `text` in `sources` and return a Report. Never raises.

    sources    {name: source}. A source is a string, number, date, time, a list or dict of these, or a function that
               returns one (it is called once; if it raises, the check is NOT CHECKED)
    settings   date_order="DMY" or "MDY", today=date, locales=["en", "th"], patterns={"invoice": r"INV-\\d+"}, ignore=[regex, ...]
    A text or source longer than MAX_CHARS is not read, and that is said."""
    findings: list = []
    problems: list = []
    read_as = ""
    try:
        reader = Reader(**settings)
        if not isinstance(text, str):
            raise TypeError("the text is %s, not a string" % type(text).__name__)
        read_as, figures = reader.read(_short(text))
        if not isinstance(sources, Mapping):
            raise TypeError("sources must be a dict of name: source")
        read = []
        for name, source in sources.items():
            got = _Source(str(name))
            try:
                _load(got, source, reader, 0)
            except Exception as e:  # noqa: BLE001 - what was read before it broke still counts, the rest is unknown
                problems.append("source %s was not read: %s" % (name, _said(e)))
            read.append(got)
        seen: dict = {}                                       # the same figure again gets the same answer
        for f in figures:
            key = replace(f, raw="", start=0, end=0)
            if key not in seen:
                seen[key] = _weekday(_judge(f, read, reader, bool(problems)), reader)
            findings.append(replace(seen[key], figure=f))
    except Exception as e:  # noqa: BLE001
        problems.append(_said(e))
    return Report(tuple(findings), tuple(problems), read_as)


def _short(text: str) -> str:
    if len(text) > MAX_CHARS:
        raise _Unreadable("the text is longer than %d characters" % MAX_CHARS)
    return text


def _weekday(got: Finding, reader: Reader) -> Finding:
    """the same answer, with what the weekday named before a date says about it"""
    f = got.figure
    if f.said is None:
        return got
    if not reader.today and not all(y for y, _m, _d in f.dates):
        return replace(got, status=NOT_CHECKED, why="the weekday needs a year: pass today=") if got.status == SOURCED else got
    days = [f.on(reader.today)] if len(f.dates) == 1 and reader.today else f.dates
    real = [x for x in (_day(*d) for d in days) if x]
    if not real or f.said in [x.weekday() for x in real]:
        return got
    return replace(got, clash="%s is a %s, not a %s" % (min(real).isoformat(), DAYS[min(real).weekday()], DAYS[f.said]))


def _said(e: Exception) -> str:
    try:
        return ("%s: %s" % (type(e).__name__, e))[:300]
    except Exception:  # noqa: BLE001 - an exception whose text raises
        return type(e).__name__


def _load(to: _Source, value, reader: Reader, depth: int) -> None:
    if depth > 50:
        raise _Unreadable("nested too deeply")
    if isinstance(value, str):
        for f in reader.figures(readable_source(_short(value))):
            to.add(f)
    elif isinstance(value, bool) or (value is None and depth):
        return                                                # true, false and an empty field hold no figure
    elif isinstance(value, (int, float, Decimal)):
        if not math.isfinite(value):
            raise _Unreadable("a number that is not finite")
        number = Decimal(str(value))
        plain = str(value)
        to.add(Figure("amount", plain, 0, 0, plain, value=number, number=number, digits=plain if len(plain) >= 7 and plain.isdigit() else ""))
    elif isinstance(value, dt.date):                          # datetime is a date too
        to.add(Figure("date", str(value), 0, 0, value.isoformat()[:10], dates=frozenset([(value.year, value.month, value.day)])))
        if isinstance(value, dt.datetime):
            to.times.add((value.hour, value.minute, value.second))
    elif isinstance(value, dt.time):
        to.times.add((value.hour, value.minute, value.second))
    elif isinstance(value, Mapping):
        for v in value.values():
            _load(to, v, reader, depth + 1)
    elif isinstance(value, (list, tuple, set, frozenset)):
        for v in value:
            _load(to, v, reader, depth + 1)
    elif callable(value) and not depth:
        got = value()
        if callable(got):
            raise _Unreadable("the function returned another function")
        _load(to, got, reader, 0)
    else:
        raise _Unreadable("%s is not something this can read" % type(value).__name__)


def _judge(f: Figure, sources: list, reader: Reader, unread: bool) -> Finding:
    if f.dates and not any(_day(*d) for d in f.dates):
        return Finding(f, UNSOURCED, "no such date")
    maybe = hint = ""
    for s in sources:
        sure, why = _found(f, s, reader)
        if sure:
            return Finding(f, SOURCED, "", s.name)
        if sure is None:
            maybe = maybe or why
        else:
            hint = hint or why
    if hint.startswith("!"):                                  # wrong whatever the sources say
        return Finding(f, UNSOURCED, hint[1:])
    if maybe:
        return Finding(f, NOT_CHECKED, maybe)
    if unread:
        return Finding(f, NOT_CHECKED, "not in the sources that could be read")
    if f.kind == "other":
        return Finding(f, NOT_CHECKED, "written in a way this cannot read, and no source has the same writing")
    return Finding(f, UNSOURCED, hint or "no source has it")


def _found(f: Figure, s: _Source, reader: Reader) -> tuple:
    """(True, "") found · (None, why) cannot tell · (False, hint) not there"""
    if f.dates:
        return _found_date(f, s, reader)
    if f.kind == "time":                                      # 10:30 fits 10:30:45, 10:30:45 does not fit 10:30
        return any(f.time == t or f.time == t[:2] or f.time == (*t, 0) for t in s.times), ""
    if f.digits and f.digits in s.digits:
        return True, ""
    if f.value is None:
        return ("other" if f.kind == "other" else "", f.norm.casefold()) in s.marks, ""
    if any(u and f.unit and same_unit(f.unit, u) for u in s.amounts.get(f.value, ())):
        return True, ""
    if f.number in s.numbers and (s.numbers[f.number] or not f.unit):         # one side has no unit: as written
        return True, ""
    return False, "a source has this number with another unit" if f.number in s.numbers else ""


def _day(y, m, d):
    try:
        return dt.date(y or 2024, m, d or 1)                  # 2024: a year with 29 February
    except ValueError:
        return None


def _resolve(d: tuple, reader: Reader) -> tuple:
    """A date without a year is the nearest one to `today`, when that was given."""
    y, m, day = d
    if y or not reader.today or not day:
        return d
    days = [x for x in (_day(reader.today.year + k, m, day) for k in (-1, 0, 1)) if x]
    return (min(days, key=lambda x: abs((x - _plain(reader.today)).days)).year, m, day) if days else d


def _plain(d: dt.date) -> dt.date:
    return dt.date(d.year, d.month, d.day)


def _found_date(f: Figure, s: _Source, reader: Reader) -> tuple:
    if f.weekday is not None and len(f.dates) == 1:
        (d,) = f.dates
        if d[0] and d[2] and _day(*d) and _day(*d).weekday() != f.weekday:
            return False, "!%s is a %s, not a %s" % (_day(*d).isoformat(), DAYS[_day(*d).weekday()], DAYS[f.weekday])
    maybe, hint = "", ""
    for x in s.dates.values():
        same = [(a, _resolve(b, reader)) for a in f.dates for b in x.dates
                if a[1] == b[1] and (a[2] == b[2] or a[2] is None)]
        same = [(a, b) for a, b in same if not a[0] or not b[0] or a[0] == b[0]]
        if not same:
            continue
        if len(f.dates) > 1 or len(x.dates) > 1:
            if f.norm != x.norm:
                maybe = "a date that can be read two ways: set date_order"
                continue
        if any(a[0] and not b[0] for a, b in same):
            maybe = maybe or "the source gives no year: pass today="
            continue
        if f.weekday is not None:
            days = {_day(a[0] or b[0], a[1], a[2]).weekday() for a, b in same if (a[0] or b[0]) and a[2] and _day(a[0] or b[0], a[1], a[2])}
            if x.weekday == f.weekday and f.norm == x.norm and (not days or f.weekday in days):
                return True, ""
            if not days and x.weekday != f.weekday:
                maybe = maybe or "the weekday needs a year: pass today="
                continue
            if days and f.weekday not in days:
                hint = "that day is a %s, not a %s" % (DAYS[min(days)], DAYS[f.weekday])
                continue
            if len(days) > 1:
                maybe = maybe or "a date that can be read two ways: set date_order"
                continue
        return True, ""
    return (None, maybe) if maybe else (False, hint)
