# OwnersNumbers

Checks that every figure in a text stands in the data the text was written from.

It takes a text and its sources and looks up each amount, date, weekday, time and code. It uses no model and no network, so the same input
always gives the same answer.

Our own system runs it on every mail and chat message an AI drafts, before the owner sees the draft. The sources are the conversation the
draft answers, the notes about that customer and the business documents it names. A figure that no source has sends the draft back to the
AI with the reason, or puts a warning next to it for the owner. Deciding which documents belong to whom, and checking bank accounts, is our
own code around the package.

## Install

```bash
pip install ownersnumbers
```

Python 3.10 or newer, no dependencies. English and Thai are built in.

## Example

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

Run it on the arguments of the tool, before anything goes out. The model gets the reason back and can correct itself:

```python
def send_mail(body: str) -> str:
    report = check(body, {"order": order, "thread": lambda: thread_text()})
    if not report:
        return "NOT SENT. Fix these figures or ask the person: %s" % report
    return really_send(body)
```

Give it the data the agent was handed, not the agent's own earlier answers.

## The answer

| `report.status` | Meaning | `bool(report)` |
|---|---|---|
| `pass` | every figure is in a source, and everything could be read | `True` |
| `unsourced` | at least one figure is in no source, or cannot be right (31 February, wrong weekday) | `False` |
| `not_checked` | the check could not be done or finished: treat it as a no | `False` |

When in doubt it does not pass:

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
- **What people type**: `850/900 บาท`, `10x50 กก.`, `28 ธ.ค.69`, `1,000.- บาท`. For a chat as a source, `typed_forms(chat, today)` writes out
  `29/09`, `8โมง` and `สองใบ`; add its text to the source.
- Digits of any script, full-width digits, and digits with invisible characters between them are read as digits.

A source is a string, a number, a `date`, `datetime` or `time`, a list or dict of these, or a function that returns one.

## Settings

Arguments of `check(text, sources, ...)`:

| Setting | Default | Meaning |
|---|---|---|
| `date_order` | none | `"DMY"` or `"MDY"` for `07/12/2026` |
| `today` | none | a date; gives a source date without a year the nearest one |
| `patterns` | none | your own kinds: `{"part": r"P/\d+/\w+"}`, compared by their writing |
| `ignore` | none | expressions that are never judged |
| `locales` | `["en", "th"]` | built-in names, paths to JSON files or dicts, see [`en.json`](https://github.com/natthasithp/OwnersNumbers/blob/main/src/ownersnumbers/locales/en.json) |

## Limits

- **It does not know whether the source is right**, or whether the figure is used for the right thing. "Total 500" passes when 500 stands
  anywhere in the source, also as something else. Give it narrow sources: the order, not the whole mailbox.
- **It does not read numbers written as words** ("five hundred", "ห้าร้อย"), a month alone ("in December"), a weekday without a date
  ("on Friday") or relative words ("tomorrow", "two weeks later"). A text made only of those passes.
- **It does not do sums.** A total your agent added up itself is unsourced until you hand in the total.
- It does not convert time zones or currencies. A minus sign counts only right before the number: "(500)" and "500-" are 500.
- **An amount without a unit matches the same number with any unit, and a unit it does not know counts as none**: "5 crates" matches
  "5 kg". Add your own units to a locale. Names of keys in a dict are not read, only the values.
- **A full weekday counts for the date after it** (within 25 characters: "Monday next week, 7 December"). After a date it often opens the
  next sentence, so "7 December (Tuesday)" is not judged; a short one next to the date, "7 Dec (Tue)", is.
- A range typed as "14-19/12/26" is read as the 19th and a bare 14 in the text; in a source it names both days.
- The decimal sign is a point. `1.234,56` is not checked.
- A slow expression of your own, in `patterns` or `ignore`, can block `check()`.
- `Figure.start` and `Figure.end` are places in `report.text`, the text as it was read. That can differ from your string.

## How this differs

- Fact-checking with a model (groundedness or faithfulness scores) also judges sentences, and gives a score. This gives a yes or no, for
  figures only.
- Table and sum checkers test whether a report adds up. This tests where each figure came from.
- Schema validation checks that a field is a number. It cannot tell that the number is the wrong one.

## Releases

A new version is published as a trial first, with a number that ends in `rc1`. pip gives you a trial only when you ask for it, by that exact number or
with `--pre`. We run the trial on our own server. If nothing breaks, the same code is published as the real version. If something does, we fix it and
publish the next trial. We started this on 29 December 2026; 0.2.0 came out before that.

What changed in each version is in the [CHANGELOG](https://github.com/natthasithp/OwnersNumbers/blob/main/CHANGELOG.md).

## The Owners packages

Each one installs and works on its own.

- [OwnersAsk](https://github.com/natthasithp/OwnersAsk): hands a whole task to a cheaper model and returns one small packet
- [OwnersEdit](https://github.com/natthasithp/OwnersEdit): picks which past edits the next AI draft may see
- [OwnersFix](https://github.com/natthasithp/OwnersFix): checks a fix an AI made by itself before it goes in
- [OwnersMask](https://github.com/natthasithp/OwnersMask): turns a database dump into a copy with made-up people in it
- [OwnersNumbers](https://github.com/natthasithp/OwnersNumbers): checks that every figure in a text stands in its sources
- [OwnersRead](https://github.com/natthasithp/OwnersRead): turns books and documents into checked, searchable notes
- [OwnersSecret](https://github.com/natthasithp/OwnersSecret): hides secret values in what an AI coding agent reads back
- [OwnersTrace](https://github.com/natthasithp/OwnersTrace): counts the library functions your tests really call
- [OwnersUpdate](https://github.com/natthasithp/OwnersUpdate): updates a Docker Compose service, and rolls it back with its data when the check fails
- [OwnersWord](https://github.com/natthasithp/OwnersWord): lets an AI agent act only on an order the owner typed

MIT licensed.

## Development

```bash
pip install -e ".[test]"
pytest
```

The examples in this README are part of the tests.
