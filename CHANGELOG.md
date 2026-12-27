# Changelog

## 0.2.0

One set: the version its owner's system runs every day.

- Reads more of what people type: `14-19/12/69`, `10x50 กก.`, `850/900 บาท`, `28 ธ.ค.69`, `2 ตัน6 ใบ`, `1,000.- บาท`; `typed_forms` for chats.
- A full weekday counts for the date after it, also a few words before it ("Monday next week, 7 December"), and no longer for the date
  in front of it. `Finding.clash` holds a wrong weekday apart from the lookup; the report is still `unsourced`.
- `report.text`: the text as it was read. `Figure.start` and `end` are places in it.
- Removed: the command line, `ownersnumbers.testing`, `tolerance`, `decimal`, `max_chars`, `LIST_MARKERS`, `as_dict`, and weekdays that stand alone.

## 0.1.0

First release.

- `check(text, sources)` looks up every amount, date, weekday, time and code of a text in the sources you name, and answers
  `pass`, `unsourced` or `not_checked`. A doubt is never a pass.
- English and Thai built in, Buddhist years included; other languages through a JSON file.
- Command line with exit codes 0, 1 and 2, and `assert_sourced` for tests.
- Alpha: expect "not checked" on writings it does not know yet. Please report any figure it passes and should not.
