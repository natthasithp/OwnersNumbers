# SPDX-License-Identifier: MIT
import json
import subprocess
import sys

import pytest

import ownersnumbers
from ownersnumbers.cli import main


@pytest.fixture
def files(tmp_path):
    def write(name, text):
        p = tmp_path / name
        p.write_text(text, encoding="utf-8")
        return str(p)
    return write


def test_exit_codes(files, capsys):
    draft, good = files("draft.txt", "Pay 5,400 on 7 December 2026"), files("order.json", '{"total": 5400.00, "due": "2026-12-07"}')
    assert main([draft, "--source", good]) == 0
    assert capsys.readouterr().out.startswith("pass: 2 figures")
    assert main([draft, "-s", files("other.txt", "5,500")]) == 1
    assert "unsourced amount '5,400' at 4" in capsys.readouterr().out
    assert main([draft]) == 1
    assert main([draft, "-s", good, "-s", "/no/such/file"]) == 2
    assert main(["/no/such/file", "-s", good]) == 2
    assert main([draft, "-s", files("broken.json", "{")]) == 2
    assert main([draft, "-s", files("nan.json", '{"total": NaN}')]) == 2


def test_wrong_use_is_not_a_pass(files):
    for args in ([], ["x", "--date-order", "YMD"], ["x", "--pattern", "nothing"], ["x", "--today", "tomorrow"]):
        with pytest.raises(SystemExit) as e:
            main(args)
        assert e.value.code == 2
    assert main([files("t.txt", "5"), "-s", files("s.txt", "5"), "--locale", "xx"]) == 2


def test_options(files, capsys):
    s = files("s.txt", "7 December, 1000, REF 9-X")
    t = files("t.txt", "1. on 07/12/2026: 1.005,0 for ref 9-X")
    assert main([t, "-s", s, "--today", "2026-11-22", "--date-order", "DMY", "--decimal", ",", "--tolerance", "0.01", "--locale", "en",
                 "--pattern", r"ref=(?i)ref \d-\w", "--ignore-list-markers", "--json"]) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["status"] == "pass" and [f["kind"] for f in got["figures"]] == ["date", "amount", "ref"]
    assert main([files("p.txt", "page 3"), "--ignore", r"page \d+"]) == 0


def test_json_numbers_keep_their_point_with_a_decimal_comma(files):
    s = files("s.json", '{"kg": 1.234}')
    assert main([files("a.txt", "1,234"), "-s", s, "--decimal", ","]) == 0
    assert main([files("b.txt", "1234"), "-s", s, "--decimal", ","]) == 1


def run(*args, **kw):
    code = "import sys; sys.path[:0] = %r; from ownersnumbers.cli import main; sys.exit(main())" % sys.path
    return subprocess.run([sys.executable, "-c", code, *args], capture_output=True, timeout=60, **kw)


def test_standard_input_and_a_byte_order_mark(files):
    assert run("-", "-s", files("s.txt", "๕,๔๐๐")).returncode == 0        # empty text: no figure
    assert run("-", "-s", files("s.txt", "๕,๔๐๐"), input="\ufeff5400".encode()).returncode == 0
    assert run("-", "-s", files("s.txt", "๕,๔๐๐"), input="5401".encode()).returncode == 1
    assert run(files("bom.txt", "\ufeff5400"), "-s", files("bom.json", "\ufeff[5400]")).returncode == 0
    assert run("-", input=b"\xff\xfe5").returncode == 2


@pytest.mark.skipif(sys.platform == "win32", reason="no setitimer")
def test_a_slow_pattern_is_not_checked(files):
    r = run(files("t.txt", "1" * 40 + "x"), "-s", files("s.txt", "5"), "--pattern", r"slow=(1+)+$", "--timeout", "1")
    assert r.returncode == 2 and b"timeout" in r.stderr


def test_version(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0 and capsys.readouterr().out.strip() == ownersnumbers.__version__
