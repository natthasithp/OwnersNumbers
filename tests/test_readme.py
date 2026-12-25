# SPDX-License-Identifier: MIT
"""The README is run, so it cannot drift from the code."""
import os
import re

README = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md"), encoding="utf-8").read()


def test_the_examples_run(capsys):
    first, agent, tests = re.findall(r"```python\n(.*?)```", README, re.S)
    shown = re.search(r"```\n(unsourced: .*?)```", README, re.S)[1]
    names: dict = {"thread_text": lambda: "", "really_send": lambda body: "sent"}
    exec(first, names)
    assert capsys.readouterr().out == shown
    exec(agent + tests, names)
    assert names["send_mail"]("5,400").startswith("sent") and names["send_mail"]("5,401").startswith("NOT SENT")
    names["test_summary"]()


def test_the_values_it_calls_equal_are_equal():
    from ownersnumbers import check
    part = README[README.index("## What it matches"):README.index("A source is a string")]
    pairs = re.findall(r"`([^`]+)` = `([^`]+)`(?: = `([^`]+)`)?", part)
    assert len(pairs) == 5
    for a, *others in pairs:
        for b in filter(None, others):
            assert check(a, {"s": b}) and check(b, {"s": a}), (a, b)
    for same in ("December 7th, 2026", "2026-12-07", "7 ธ.ค. 2569"):
        assert check(same, {"s": "7 Dec 2026"})
