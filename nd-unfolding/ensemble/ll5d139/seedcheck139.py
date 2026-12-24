#!/usr/bin/env python3
"""LL5D-139's seed check (declaration section 2): does anything in the repository use one of this test's seeds already?

    seedcheck139.py [--ref REV] [--out F.json]

It searches the whole repository at REV, resolved to one commit first, with the fleet's safe search tool, which leaves the folders with version 2 values
out. The ranges are the gate sample's largest size, 9,000 from each start (they hold the pseudo-experiments), and the eight single seeds. A digit, a
decimal point or a longer grouped number round it makes a hit a piece of something else. EVERY other hit is in the output: under ``reviewed`` if its file and
number are on the list below, under ``new_hits`` if not. A new hit gives exit code 1: a person looks at it, and only a use as a seed is a STOP.

NOT SEARCHED: the folders and masked lines that the tool names (``left_out``), binary files, and a seed that is not written as a whole number (hex, an
exponent, a sum).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402

REPO = _HERE.parents[2]
TOOL = Path("/home/agent/director-tools/hub/repo_grep_safe.sh")
GATE_MAX = 9_000
SINGLE = {*bind139.STAT_SEED.values(), *bind139.NULL_SEED.values(), *bind139.NULL_SEED_B.values(), *bind139.CAL_SEED.values()}
#: Python takes an underscore between any two digits; a thousands separator is a comma, a point, a space, an apostrophe or LaTeX's {,} and \\,
_SEP = r"([,. ']|[{],[}]|\\,)"
_NUMBER = (r"4_?8_?(2_?[1-9]|3_?[0-9])_?[0-9]_?[0-9]_?[0-9]|4_?8_?4_?0_?[1-6]_?[0-9]_?0|4" + _SEP + r"8(2[1-9]|3[0-9])" + _SEP + r"[0-9][0-9][0-9]|4" + _SEP + "840" + _SEP
           + r"[1-6][0-9]0")
#: what the tool looks for: a little more than the ranges. No word match: a seed also stands in names (toy_all_4821000.npz, nominal_s4821000). Only a digit,
#: a decimal's point or two hex digits before the number, or a digit or a letter after it, make it a piece of something longer
PATTERN = r"(^|[^0-9a-f.]|(^|[^0-9])[.]|(^|[^0-9a-f])[a-f])(" + _NUMBER + r")([^0-9A-KM-Za-z]|$)"
WHOLE = re.compile(r"(?<![0-9])(?<![0-9]\.)(?<![0-9a-f]{2})(?:" + _NUMBER + r")(?![0-9A-KM-Za-z]|\.(?!0+(?![0-9]))[0-9])")
_FD, _MP = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/", "docs/orchestration/state/measurement-paper/phase1/mp2/s2-receipts/"
_LEDGER = _FD + "receipts-ref-c2c1/step2/units-replicas/completion-attempt-1/rename-ledger/"
#: reviewed on 2026-12-23 at c2b53daf0, by file and number: not seeds (the declaration's section 2)
REVIEWED = {(_FD + "receipts-ibub/rm-ibub-20261123/inventory.txt", 4_826_302): "a file's size", (_FD + "receipts-ibub/rm-ibub-20261123/session.out.txt", 4_826_302): "a file's size",
            (_LEDGER + "measure-after.txt", 4_826_302): "a file's size", (_LEDGER + "measure-before.txt", 4_826_302): "a file's size",
            (_MP + "harm_b.failed-60101977.s2_harmonize.json", 4_822_236): "memory use", (_MP + "harm_b.failed-60102169.s2_harmonize.json", 4_825_384): "memory use"}
DECLARATION = "docs/orchestration/state/v2-20261130/ll5d-139-20261222/DECLARATION.md"
#: the only files of this test that may name its seeds
OWN = (DECLARATION, "nd-unfolding/ensemble/ll5d139/bind139.py", "nd-unfolding/ensemble/ll5d139/seedcheck139.py", "nd-unfolding/tests/test_seedcheck139.py")
_LOGS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/receipts/"
#: and the logs of its calibration and its two gates, which record the seeds they drew. By exact name: any other log is a new hit
OWN_LOGS = tuple(f"{_LOGS}fetch-{x}/s.out.txt" for x in ("20261223T121704Z", "20261223T233739Z", "20261223T234009Z"))


def ours(n: int) -> bool:
    return n in SINGLE or any(r.start <= n < r.start + GATE_MAX for r in bind139.TOY_SEEDS.values())


def in_a_longer_one(text: str, start: int, end: int) -> bool:
    """Is this grouped number a piece of a longer one with the same separator? With spaces that can't be told, so such a hit is shown."""
    sep = re.sub(r"[0-9]+$", "", text[start + 1:end - 3])
    if not sep.strip():
        return False
    sep = re.escape(re.split(r"[0-9]", sep)[0])
    return bool(re.search(r"[0-9]" + sep + "$", text[:start]) or re.match(sep + r"[0-9]{3}(?![0-9])", text[end:]))


def uses(out: bytes, ref: str) -> tuple[list[dict], list[dict]]:
    """The whole numbers of ours in the tool's output: the new ones, and the reviewed ones. A log's carriage returns are line ends here."""
    found, reviewed, name = [], [], ""
    for raw in out.split(b"\n"):
        m = re.match(re.escape(ref.encode()) + rb":([^:]+):(\d+):", raw)
        if m:
            name, raw = m.group(1).decode(), raw[m.end():]
        for part in raw.split(b"\r"):
            text = part.decode("utf-8", "replace")
            for h in WHOLE.finditer(text):
                n = int(re.sub(r"[^0-9]", "", h.group()))
                if not ours(n) or not re.fullmatch(r"[0-9_]+", h.group()) and in_a_longer_one(text, h.start(), h.end()):
                    continue
                why = "this test's own file" if name in OWN else "this test's own log" if name in OWN_LOGS else REVIEWED.get((name, n))
                (reviewed if why else found).append({"file": name, "number": n, "text": text[max(0, h.start() - 40):h.end() + 20], **({"why": why} if why else {})})
    return found, reviewed


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--ref", default="origin/main")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    git = lambda *x: subprocess.run(["git", "-C", str(REPO), *x], capture_output=True, text=True)  # noqa: E731
    commit = git("rev-parse", "--verify", "--quiet", f"{a.ref}^{{commit}}").stdout.strip()       # one commit from here on: a branch may move while we search
    if not commit or git("cat-file", "-e", f"{commit}:{DECLARATION}").returncode:
        print(f"STOP {a.ref} is not a commit that has this test's declaration")
        return 2
    r = subprocess.run(["bash", str(TOOL), f"--ref={commit}", "-n", "-E", "-e", PATTERN], cwd=REPO, capture_output=True)
    found, reviewed = uses(r.stdout, commit)
    if r.returncode or not any(x["file"] == DECLARATION for x in reviewed):                       # the declaration always matches: without it the search did not run
        print(f"STOP the search failed (rc {r.returncode}): {r.stderr.decode()[-500:]}")
        return 2
    rec = {"schema": "ll5d139-seedcheck/2", "commit": commit, "new_hits": found, "reviewed": reviewed, "left_out": r.stderr.decode().strip(), "verdict": "LOOK" if found else "PASS"}
    if a.out:
        with open(a.out, "x") as fh:
            fh.write(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    print(json.dumps(rec, indent=1))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
