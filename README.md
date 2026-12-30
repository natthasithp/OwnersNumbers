# OwnersNumbers

OwnersNumbers verifies that every figure in a text occurs in the data from which the text was written.

The input is a text and its sources. Each amount, date, weekday, time and code in the text is looked up in the sources. The check uses no model and no network and is deterministic.

## Features

- Comparison by value for amounts, units, dates, weekdays and times, and by notation for codes
- English and Thai, including Thai digits and the Buddhist calendar
- Fail-closed results: an incomplete check never counts as passed
- Configurable patterns, exclusions and locales
- No dependencies

## Install

```bash
pip install ownersnumbers
```

Python 3.10 or newer, no dependencies. English and Thai are built in.

## Quick start

```python
from ownersnumbers import check

order = {"customer": "Riverside Bakery", "total": 5400, "due": "2026-12-07"}
draft = "Please pay 5,400 baht by Tuesday, 7 December 2026."

report = check(draft, {"order": order})
if not report:                       # true only when every figure was found
    print(report)
```

```
unsourced: 2 figures, 1 unsourced, 0 not checked
  unsourced date '7 December 2026' at 34: 2026-12-07 is a Monday, not a Tuesday
```

### In an agent

The check runs on the arguments of the tool before execution. The reason is returned to the model, which can correct the text:

```python
def send_mail(body: str) -> str:
    report = check(body, {"order": order, "thread": lambda: thread_text()})
    if not report:
        return "NOT SENT. Fix these figures or ask the person: %s" % report
    return really_send(body)
```

The sources must be the data given to the agent, not earlier answers of the agent.

## Result

| `report.status` | Meaning | `bool(report)` |
|---|---|---|
| `pass` | every figure is in a source, and everything could be read | `True` |
| `unsourced` | at least one figure is in no source, or cannot be right (31 February, wrong weekday) | `False` |
| `not_checked` | the check could not be completed; to be treated as a failure | `False` |

Ambiguous input does not pass:

| What happens | Answer |
|---|---|
| a source function raises, or returns `None`, bytes or an object | `not_checked`, naming the source |
| a wrong setting, a text that is not a string, a bug in this package | `not_checked`; `check()` does not raise |
| an empty source | its figures are `unsourced` |
| `07/12/2026` against 7 December 2026 | `not_checked` until you set `date_order` |
| the source says "7 December", the text "7 December 2026" | `not_checked` until you pass `today` |
| `1.234,56`, `1 234`, `½`, `10²` | `not_checked`, unless the source has the same writing |

## What it matches

- **Amounts by value**: `5,400` = `5400.00` = `๕,๔๐๐`, `1.2 million` = `1,200,000`, `12 tonnes` = `12,000 kg`. Another unit or
  currency is not a match; `$` fits any dollar.
- **Dates by day**: `7 Dec 2026`, `December 7th, 2026`, `2026-12-07`, `7 ธ.ค. 2569` (Buddhist year). A weekday next to a date
  must be the right one; `finding.clash` reports that apart from the lookup. "7-9 December" is two dates. Two-digit years (`7/12/26`)
  need `today`.
- **Times**: `10:30 PM` = `22:30`, `10.30 น.`
- **Codes by their writing**: `INV-2026-001`; long numbers without their dashes, `123-4-56789-0` = `1234567890`.
- **Informal notation**: `850/900 บาท`, `10x50 กก.`, `28 ธ.ค.69`, `1,000.- บาท`. For a chat as a source, `typed_forms(chat, today)` writes out
  `29/09`, `8โมง` and `สองใบ`; add its text to the source.
- Digits of any script, full-width digits, and digits with invisible characters between them are read as digits.

A source is a string, a number, a `date`, `datetime` or `time`, a list or dict of these, or a function that returns one.

## Configuration

Arguments of `check(text, sources, ...)`:

| Setting | Default | Meaning |
|---|---|---|
| `date_order` | none | `"DMY"` or `"MDY"` for `07/12/2026` |
| `today` | none | a date; gives a source date without a year the nearest one |
| `patterns` | none | your own kinds: `{"part": r"P/\d+/\w+"}`, compared by their writing |
| `ignore` | none | expressions that are never judged |
| `locales` | `["en", "th"]` | built-in names, paths to JSON files or dicts, see [`en.json`](https://github.com/natthasithp/OwnersNumbers/blob/main/src/ownersnumbers/locales/en.json) |

## Limitations

- **It does not know whether the source is right**, or whether the figure is used for the right thing. "Total 500" passes when 500 stands
  anywhere in the source, also as something else. Give it narrow sources: the order, not the whole mailbox.
- **It does not read numbers written as words** ("five hundred", "ห้าร้อย"), a month alone ("in December"), a weekday without a date
  ("on Friday") or relative words ("tomorrow", "two weeks later"). A text made only of those passes.
- **It does not do sums.** A total calculated by the agent is unsourced unless the total is supplied as a source.
- It does not convert time zones or currencies. A minus sign counts only right before the number: "(500)" and "500-" are 500.
- **An amount without a unit matches the same number with any unit, and a unit it does not know counts as none**: "5 crates" matches
  "5 kg". Add your own units to a locale. Names of keys in a dict are not read, only the values.
- **A full weekday counts for the date after it** (within 25 characters: "Monday next week, 7 December"). After a date it often opens the
  next sentence, so "7 December (Tuesday)" is not judged; a short one next to the date, "7 Dec (Tue)", is.
- A range typed as "14-19/12/26" is read as the 19th and a bare 14 in the text; in a source it names both days.
- The decimal sign is a point. `1.234,56` is not checked.
- A slow expression of your own, in `patterns` or `ignore`, can block `check()`.
- `Figure.start` and `Figure.end` are places in `report.text`, the text as it was read. That can differ from your string.

## Production use

The package checks every email and chat message drafted by a model on the maintainer's production system before the owner sees the draft. The sources are the conversation to which the draft replies, the notes on the
customer and the business documents named in the draft. An unsourced figure returns the draft to the model with the reason, or adds a warning for the owner. Assignment of documents to customers and
verification of bank accounts are implemented in the surrounding system.

## Comparison with other tools

- Fact-checking with a model (groundedness or faithfulness scores) also judges sentences, and gives a score. OwnersNumbers returns a binary result, for
  figures only.
- Table and sum checkers test whether a report adds up. OwnersNumbers tests the origin of each figure.
- Schema validation checks that a field is a number. It does not detect an incorrect number.

## Releases

Every version is first published as a release candidate, numbered `rc1` and upwards. pip installs a candidate only if the exact version or `--pre` is
specified. The candidate is deployed on the maintainer's production system. If no fault occurs, the same code is published as the final version; otherwise a
corrected candidate follows. This procedure has been in effect since 29 December 2026; 0.2.0 was released before it.

Changes per version are listed in the [CHANGELOG](https://github.com/natthasithp/OwnersNumbers/blob/main/CHANGELOG.md).

## The Owners packages

Each one installs and works on its own.

- [OwnersAsk](https://github.com/natthasithp/OwnersAsk): delegates a task to a lower-cost model and returns one size-capped, draft-only packet
- [OwnersEdit](https://github.com/natthasithp/OwnersEdit): selects which past edits the next AI draft may use, separated by recipient
- [OwnersFix](https://github.com/natthasithp/OwnersFix): checks a fix generated by an AI agent for weakened tests and protected paths before it is merged
- [OwnersMask](https://github.com/natthasithp/OwnersMask): replaces personal data in PostgreSQL and MariaDB dumps with consistent synthetic values
- [OwnersNumbers](https://github.com/natthasithp/OwnersNumbers): verifies that every figure in a text occurs in its sources
- [OwnersRead](https://github.com/natthasithp/OwnersRead): converts books and documents into source-checked, searchable notes
- [OwnersSecret](https://github.com/natthasithp/OwnersSecret): masks secret values in the tool output of an AI coding agent
- [OwnersTrace](https://github.com/natthasithp/OwnersTrace): counts the library functions that a test run executes
- [OwnersUpdate](https://github.com/natthasithp/OwnersUpdate): updates a Docker Compose service and restores version and data when a check fails
- [OwnersWord](https://github.com/natthasithp/OwnersWord): permits agent actions only on an order typed by the owner

MIT licensed.

## Development

```bash
pip install -e ".[test]"
pytest
```

The examples in this README are part of the tests.
