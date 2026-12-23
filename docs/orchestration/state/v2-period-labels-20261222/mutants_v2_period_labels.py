#!/usr/bin/env python3
"""Broken copies of nd-unfolding/v2_period_labels.py, each run against its tests in a scratch folder; the working tree isn't changed.
    python3 -B mutants_v2_period_labels.py        exit 0 when the tests pass and every broken copy fails them"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ND = ROOT / "nd-unfolding"
M = [
    ("another kind of audit passes", 'au.get("schema") == "fd-ct-5b-audit/1" and ', ""),
    ("version 1's audit passes", ' and au.get("definition") == "139"', ""),
    ("an audit made by another program passes", '\n         and au["code_sha256"].get(AUDITOR.name) == hashlib.sha256(AUDITOR.read_bytes()).hexdigest()', ""),
    ("only the audit program's name is looked at", 'au["code_sha256"].get(AUDITOR.name) == hashlib.sha256(AUDITOR.read_bytes()).hexdigest()', 'AUDITOR.name in au["code_sha256"]'),
    ("a fired stop condition passes", 'sc["stop"] is False and ', ""),
    ("a listed reason passes", ' and sc["which"] == []', ""),
    ("other thresholds pass", 'sc["thresholds"] == THRESHOLDS', "True"),
    ("another rank passes", 'au["item4_rank_two"]["rank"] == 2', "True"),
    ("a single name passes", 'len(pair["candidates"]) == len(set(pair["candidates"])) == 2 and ', ""),
    ("the same mode twice passes", ' == len(set(pair["candidates"]))', ""),
    ("one amplitude passes", ' and all(len(pair[X]["a"]) == 2 for X in PERIODS)', ""),
    ("only one group's amplitudes are counted", 'all(len(pair[X]["a"]) == 2 for X in PERIODS)', 'len(pair["PA"]["a"]) == 2'),
    ("another 2D term passes", 'au["inputs_sha256"]["playlist_npz"] == ct.PINS["playlist_npz"]', "True"),
    ("a number that isn't finite passes", "type(x) is float and math.isfinite(x)", "type(x) is float"),
    ("a whole number passes", "type(x) is float and math.isfinite(x)", "isinstance(x, (int, float)) and math.isfinite(x)"),
    ("the interval is turned round", "low, high = i2", "high, low = i2"),
    ("an empty list stays empty", ' or "none"', ""),
    ("the pair's names are swapped", 'pair["candidates"][0], "pair_2": pair["candidates"][1]', 'pair["candidates"][1], "pair_2": pair["candidates"][0]'),
    ("the largest amplitude has a sign", "num(abs(a), ", "num(a, "),
    ("an amplitude that isn't finite passes", 'max((num(abs(a), ".2f") for X in PERIODS for a in pair[X]["a"]), key=float)', 'num(max(abs(a) for X in PERIODS for a in pair[X]["a"]), ".2f")'),
    ("the largest amplitude is PA's first", 'for a in pair[X]["a"]), key', 'for a in pair[X]["a"][:1]), key'),
    ("E is given for chi2", 'num(pair[X]["chi2_res"], ".1f")', 'num(pair[X]["E"], ".1f")'),
    ("chi2 has two decimals", 'num(pair[X]["chi2_res"], ".1f")', 'num(pair[X]["chi2_res"], ".2f")'),
    ("5A and 5B are swapped", 'num(100 * i3[X]["mean_offset"][k]', 'num(100 * i3[X]["mean_offset"]["5A" if k == "5B" else "5B"]'),
    ("a fraction is called percent", "num(100 * i3[X]", "num(1 * i3[X]"),
    ("no sign", '"+.3f") + "%"', '".3f") + "%"'),
    ("the text's list of sources isn't compared", 'set(v) == set(text["sources"]) == set()', "set(v) == set()"),
    ("the blanks aren't compared", "== set().union(*map(blanks, text[\"labels\"].values()))", ""),
    ("other labels pass", "{k: type(x) for k, x in out.items()} == {k: type(x) for k, x in A.LABELS.items()}", "True"),
    ("only the labels' names are compared", "{k: type(x) for k, x in out.items()} == {k: type(x) for k, x in A.LABELS.items()}", "set(out) == set(A.LABELS)"),
    ("the chain's control isn't asked", "            A.check_labels(out, au)", "            pass"),
    ("the control's numbers are printed", "contextlib.redirect_stdout(io.StringIO())", "contextlib.nullcontext()"),
    ("the text's sha256 isn't checked", "pinned(TEXT, TEXT_SHA256)", "TEXT.read_bytes()"),
    ("the audit's sha256 isn't checked", "pinned(*a.audit)", "Path(a.audit[0]).read_bytes()"),
    ("an old output is replaced", 'need(not os.path.lexists(a.out), f"{a.out} exists already")', "a.out.unlink(missing_ok=True)"),
    ("labels already there are replaced", "now == TODO or now == {k: TODO for k in A.LABELS}", "True"),
    ("half-filled labels are replaced", "now == {k: TODO for k in A.LABELS}", "(isinstance(now, dict) and TODO in now.values() and set(now) <= set(A.LABELS))"),
    ("the labels' names aren't looked at", "now == {k: TODO for k in A.LABELS}", "(isinstance(now, dict) and set(now.values()) == {TODO})"),
    ("one $todo for all is refused", "now == TODO or ", ""),
    ("five $todo are refused", " or now == {k: TODO for k in A.LABELS}", ""),
    ("the unfinished file stays", "        part.unlink(missing_ok=True)", "        pass"),
    ("a file made meanwhile is replaced", "os.link(part, a.out) ", "os.replace(part, a.out) "),
    ("another report is named", '"V2-RUN-PERIOD-BLOCK-REPORT.md"', '"FD-CT-5B-REPORT.md"'),
]


def run(text):
    with tempfile.TemporaryDirectory(prefix="v2pl-") as t:
        t = Path(t)
        for p in ROOT.iterdir():
            if p.name not in ("nd-unfolding", ".git"):
                (t / p.name).symlink_to(p)
        (t / "nd-unfolding").mkdir()
        for p in ND.iterdir():
            if p.suffix == ".py":                                    # copies: a linked module would put the real folder on the path
                shutil.copy(p, t / "nd-unfolding")
            elif p.name not in ("tests", "__pycache__"):
                (t / "nd-unfolding" / p.name).symlink_to(p)
        (t / "nd-unfolding/tests").mkdir()
        for p in (ND / "tests").glob("test_*.py"):
            shutil.copy(p, t / "nd-unfolding/tests")
        (t / "nd-unfolding/v2_period_labels.py").write_text(text)
        where = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path[:0] = ['tests']; import test_v2_period_labels as T; print(T.L.__file__)"],
                               cwd=t / "nd-unfolding", capture_output=True, text=True)
        if where.stdout.strip() != str(t / "nd-unfolding/v2_period_labels.py"):
            sys.exit(f"STOP: the tests import {where.stdout.strip() or where.stderr[-600:]}, not the broken copy")
        r = subprocess.run([sys.executable, "-B", "tests/test_v2_period_labels.py"], cwd=t / "nd-unfolding", capture_output=True, text=True, timeout=120,
                           env={**os.environ, "OPENBLAS_NUM_THREADS": "1"})
        return r.returncode, [ln for ln in r.stderr.splitlines() if ln.startswith(("FAIL:", "ERROR:", "Ran"))]


src = (ND / "v2_period_labels.py").read_text()
rc, said = run(src)
print("unbroken:", rc, said)
bad = rc
for name, a, b in M:
    if src.count(a) != 1:
        sys.exit(f"STOP: {name}: its text is there {src.count(a)} times")
    rc, said = run(src.replace(a, b))
    ok = rc != 0 and said and said[-1].startswith("Ran")
    bad += not ok
    print("CAUGHT  " if ok else "MISSED  ", name, "|", said[0][:110] if said else "")
print("all caught" if not bad else "NOT all caught", f"({len(M)} broken copies)")
sys.exit(bool(bad))
