#!/usr/bin/env python3
"""LL5D-139's seed check (declaration section 2): does anything in the repository use one of this test's seeds already?

    seedcheck139.py [--ref REV] [--out F.json]

It searches the whole repository at REV with the fleet's safe search tool, which leaves the folders with version 2 values out. The ranges are the gate
sample's largest size, 9,000 from each start (they hold the pseudo-experiments), and the six other seeds of each tune's kind. A number inside a longer
one (a decimal's digits, a comma list) is not a use. Everything else must be on the reviewed list below; anything new is printed, and the exit code is 1:
a person looks at it, and only a use as a seed is a STOP.

The folders that the tool leaves out are named in the output: they are not searched.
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
#: what the search tool looks for: a little more than the ranges, with or without thousands separators. No word match: a seed also stands in names
#: (toy_all_4821000.npz, nominal_s4821000), so only a digit, a hex letter or a point before the number makes it a piece of something longer
PATTERN = r"(^|[^0-9a-fA-F.])(4[_,]?8(2[1-9]|3[0-9])[_,]?[0-9]{3}|4[_,]?840[_,]?(100|200|320|330|420|430|500|600))([^0-9A-Za-z]|$)"
WHOLE = re.compile(r"(?<![0-9a-fA-F.])4\d{6}(?![0-9A-Za-z]|\.\d)|(?<![0-9a-fA-F.,])4([_,])\d{3}\1\d{3}(?![0-9A-Za-z]|[.,]\d)")
#: reviewed on 2026-12-23 at 89f079be9: not seeds. A number, wherever it is; a text round the number; or this test's own files
NUMBERS = {4_826_302: "a file's size (the declaration)", 4_822_236: "memory use (the declaration)", 4_825_384: "memory use (the declaration)"}
COUNTER = re.compile(rb"^\d+ / 22191105\s*$")                       # MP-1's event loop printing its progress
OWN = ("docs/orchestration/state/v2-20261130/ll5d-139-20261222/", "nd-unfolding/ensemble/ll5d139/", "nd-unfolding/tests/test_ll5d139.py",
       "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/")


def ours(n: int) -> bool:
    return n in SINGLE or any(r.start <= n < r.start + GATE_MAX for r in bind139.TOY_SEEDS.values())


def uses(out: bytes, ref: str) -> list[dict]:
    """The hits in the tool's output that are whole numbers of ours and not on the reviewed list. A log's carriage returns are line ends here."""
    found, name = [], ""
    for raw in out.split(b"\n"):
        m = re.match(re.escape(ref.encode()) + rb":([^:]+):(\d+):", raw)
        if m:
            name, raw = m.group(1).decode(), raw[m.end():]
        for part in raw.split(b"\r"):
            if COUNTER.match(part) or name.startswith(OWN):
                continue
            for h in WHOLE.finditer(part.decode("utf-8", "replace")):
                n = int(re.sub(r"[_,]", "", h.group()))
                if ours(n) and n not in NUMBERS:
                    found.append({"file": name, "number": n, "text": part.decode("utf-8", "replace")[max(0, h.start() - 40):h.end() + 20]})
    return found


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--ref", default="origin/main")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    r = subprocess.run(["bash", str(TOOL), f"--ref={a.ref}", "-n", "-E", "-e", PATTERN], cwd=REPO, capture_output=True)
    if r.returncode or not r.stdout:                        # the declaration itself always matches: an empty answer means that the search did not run
        print(f"STOP the search failed (rc {r.returncode}): {r.stderr.decode()[-500:]}")
        return 2
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", a.ref], check=True, capture_output=True, text=True).stdout.strip()
    found = uses(r.stdout, a.ref)
    rec = {"schema": "ll5d139-seedcheck/1", "commit": commit, "new_hits": found, "left_out": r.stderr.decode().strip(), "verdict": "LOOK" if found else "PASS"}
    if a.out:
        with open(a.out, "x") as fh:
            fh.write(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    print(json.dumps(rec, indent=1))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
