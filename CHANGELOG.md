# Changelog

## 0.1.0

First release.

- `check(text, sources)` looks up every amount, date, weekday, time and code of a text in the sources you name, and answers
  `pass`, `unsourced` or `not_checked`. A doubt is never a pass.
- English and Thai built in, Buddhist years included; other languages through a JSON file.
- Command line with exit codes 0, 1 and 2, and `assert_sourced` for tests.
- Alpha: expect "not checked" on writings it does not know yet. Please report any figure it passes and should not.
