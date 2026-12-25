# SPDX-License-Identifier: MIT
"""ownersnumbers TEXT --source FILE: exit 0 every figure has a source, 1 at least one has none, 2 not checked."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import signal
import sys
from decimal import Decimal

from . import __version__
from .check import NOT_CHECKED, PASS, UNSOURCED, check
from .figures import LIST_MARKERS

EXIT = {PASS: 0, UNSOURCED: 1, NOT_CHECKED: 2}


def _read(path: str, parse: bool = False):
    if path == "-":
        return sys.stdin.buffer.read().decode("utf-8-sig")
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh, parse_float=Decimal) if parse and path.lower().endswith(".json") else fh.read()


def _pair(text: str) -> tuple:
    name, sep, rx = text.partition("=")
    if not sep or not name or not rx:
        raise argparse.ArgumentTypeError("write it as NAME=REGEX")
    return name, rx


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ownersnumbers", description="Does every figure in a text come from a source?",
                                epilog="exit code: 0 every figure has a source, 1 at least one has none, 2 not checked")
    p.add_argument("text", help="text file, or - for standard input")
    p.add_argument("-s", "--source", action="append", default=[], metavar="FILE", help="text or .json file; repeat for more")
    p.add_argument("--json", action="store_true", help="print the full result as JSON")
    p.add_argument("--today", type=dt.date.fromisoformat, metavar="YYYY-MM-DD", help="gives dates without a year their year")
    p.add_argument("--date-order", choices=["DMY", "MDY"], help="how to read 07/12/2026 (default: not checked)")
    p.add_argument("--decimal", choices=[".", ","], default=".", help="decimal sign (default: .)")
    p.add_argument("--tolerance", type=float, default=0, metavar="SHARE", help="allowed difference of amounts, 0.01 = 1 %%")
    p.add_argument("--locale", action="append", metavar="NAME", help="en, th or a .json file; repeat for more (default: en th)")
    p.add_argument("--pattern", action="append", type=_pair, default=[], metavar="NAME=REGEX", help="your own kind of figure")
    p.add_argument("--ignore", action="append", default=[], metavar="REGEX", help="figures never judged")
    p.add_argument("--ignore-list-markers", action="store_true", help='ignore "1." and "2)" at the start of a line')
    p.add_argument("--timeout", type=float, default=30, metavar="S", help="give up as not checked (default: 30, 0 = never)")
    p.add_argument("--version", action="version", version=__version__)
    return p


def main(argv=None) -> int:
    args = _parser().parse_args(argv)                         # wrong usage exits with 2 as well

    def late(*_):                                             # a slow pattern of your own; nothing may turn this into a pass
        os.write(2, b"ownersnumbers: not checked: timeout\n")
        os._exit(2)
    if hasattr(signal, "setitimer") and args.timeout > 0:
        signal.signal(signal.SIGALRM, late)
        signal.setitimer(signal.ITIMER_REAL, args.timeout)
    try:
        report = check(_read(args.text),
                       {("%d:%s" % (i, p) if args.source.count(p) > 1 else p): (lambda p=p: _read(p, True)) for i, p in enumerate(args.source)},
                       tolerance=args.tolerance, today=args.today, date_order=args.date_order, decimal=args.decimal,
                       locales=args.locale or ["en", "th"], patterns=dict(args.pattern),
                       ignore=[*args.ignore, *([LIST_MARKERS] if args.ignore_list_markers else [])])
        print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2) if args.json else report)
        sys.stdout.flush()
        return EXIT[report.status]
    except Exception as e:  # noqa: BLE001
        print("ownersnumbers: not checked: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
