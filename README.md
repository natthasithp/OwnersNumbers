# OwnersNumbers

**Your AI wrote a figure. Is it in the data you gave it?** OwnersNumbers takes a text and the sources it was written from,
and looks up every amount, date, weekday, time and code. No model, no network, no dependencies: the same input always gives
the same answer.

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

`pip install ownersnumbers` · Python 3.10 or newer · MIT · English and Thai built in

## What it does not do

- **It does not know whether the source is right**, or whether the figure is used for the right thing. "Total 500" passes when
  500 stands anywhere in the source, also as something else. Give it narrow sources: the order, not the whole mailbox.
- **It does not read numbers written as words** ("five hundred", "ห้าร้อย"), a month alone ("in December"), a short weekday
  without a date ("on Fri") or relative words ("tomorrow", "two weeks later"). A text made only of those passes.
- **It does not do sums.** A total your agent added up itself is unsourced until you hand in the total.
- It does not convert time zones or currencies. A minus sign counts only right before the number: "(500)" and "500-" are 500.
- **An amount without a unit matches the same number with any unit, and a unit it does not know counts as none**: "5 crates"
  matches "5 kg". Add your own to a locale. Names of keys in a dict are not read, only the values.
- A weekday apart from its date ("on Tuesday we meet, 7 December") only has to be the weekday of some date in a source.

## Three answers, not two

| `report.status` | Meaning | `bool(report)` |
|---|---|---|
| `pass` | every figure is in a source, and everything could be read | `True` |
| `unsourced` | at least one figure is in no source, or cannot be right (31 February, wrong weekday) | `False` |
| `not_checked` | the check could not be done or finished: treat it as a no | `False` |

A doubt is never a pass:

| What happens | Answer |
|---|---|
| a source function raises, or returns `None`, bytes or an object | `not_checked`, naming the source |
| a wrong setting, a text that is not a string, a bug in this package | `not_checked`; `check()` does not raise |
| an empty source | its figures are `unsourced` |
| `07/12/2026` against 7 December 2026 | `not_checked` until you set `date_order` |
| the source says "7 December", the text "7 December 2026" | `not_checked` until you pass `today` |
| `1.234,56` while the decimal sign is a point, `1 234`, `½`, `10²` | `not_checked`, unless the source has the same writing |

## What it matches

- **Amounts by value**: `5,400` = `5400.00` = `๕,๔๐๐`, `1.2 million` = `1,200,000`, `12 tonnes` = `12,000 kg`. Another unit or
  currency is not a match; `$` fits any dollar.
- **Dates by day**: `7 Dec 2026`, `December 7th, 2026`, `2026-12-07`, `7 ธ.ค. 2569` (Buddhist year). A weekday next to a date
  must be the right one. "7-9 December" is two dates. Two-digit years (`7/12/26`) need `today`.
- **Times**: `10:30 PM` = `22:30`, `10.30 น.`
- **Codes by their writing**: `INV-2026-001`; long numbers without their dashes, `123-4-56789-0` = `1234567890`.
- Digits of any script, full-width digits, and digits with invisible characters between them are read as digits.

A source is a string, a number, a `date`, `datetime` or `time`, a list or dict of these, or a function that returns one.

| Setting | Default | |
|---|---|---|
| `date_order` | none | `"DMY"` or `"MDY"` for `07/12/2026` |
| `today` | none | a date; gives a source date without a year the nearest one |
| `decimal` | `"."` | or `","` |
| `tolerance` | 0 | allowed relative difference of amounts, `0.01` = 1 % |
| `patterns` | none | your own kinds: `{"part": r"P/\d+/\w+"}`, compared by their writing |
| `ignore` | none | expressions never judged; `LIST_MARKERS` covers "1." and "2)" at the start of a line |
| `locales` | `["en", "th"]` | built-in names, paths to JSON files or dicts, see `src/ownersnumbers/locales/en.json` |

A slow expression of your own can block `check()`; the command line has a timeout for that.

## In an agent

Run it on the tool's arguments, in code, before anything goes out. The model gets the reason back and can correct itself:

```python
def send_mail(body: str) -> str:
    report = check(body, {"order": order, "thread": lambda: thread_text()})
    if not report:
        return "NOT SENT. Fix these figures or ask the person: %s" % report
    return really_send(body)
```

Give it the data the agent was handed, not the agent's own earlier answers.

## In your tests and on the command line

```python
from ownersnumbers.testing import assert_sourced

def test_summary():
    assert_sourced("5 boxes, due 7 December 2026", {"order": {"boxes": 5, "due": "2026-12-07"}})
```

```
ownersnumbers draft.txt --source order.json --source thread.txt
```

Exit code 0: every figure has a source. 1: at least one has none. 2: not checked. `--json` prints every figure with its
position and source; `ownersnumbers --help` lists the rest.

## How this differs

- **Fact-checking with a model** (groundedness or faithfulness scores) also judges sentences, and gives a score. This gives a
  yes or no for figures only, and costs nothing to run.
- **Table and sum checkers** test whether a report adds up. This tests where each figure came from.
- **Schema validation** checks that a field is a number. It cannot tell that the number is the wrong one.

Part of the same family: [OwnersWord](https://github.com/natthasithp/OwnersWord) (the person's yes before an agent acts) and
[OwnersTrace](https://github.com/natthasithp/OwnersTrace) (did your tests call the library you upgrade?). None needs another.
