# SPDX-License-Identifier: MIT
"""For your own tests: assert_sourced(text, sources) fails with the list of figures that have no source."""
from .check import Report, check


def assert_sourced(text, sources, **settings) -> Report:
    report = check(text, sources, **settings)
    if not report:
        raise AssertionError(str(report))
    return report
