"""Real-input check of class_verify_roster139's (A) check_free on committed reference-free 139 run records.

The arrays-a fetches print arrays-run.json, not a member's ensemble_data run.json, so no laterals139/periods139
member record is committed. The refree-leg submit fetch (refree-leg-20261210/receipts/fetch-submit-20261211T182158Z)
dumps real ensemble_data run.json files. Its wrapper head ea6d4e4c has nd-unfolding/ensemble/ensemble_data.py and
ensemble_common.py byte-identical to the arrays-a launch commit M 68273e62 (checked by git diff, printed below).

    python3 -I -B check_free_real_input.py --repo REPO --code-rev REV --rev REV

Everything is read from git blobs at --rev (record bytes, roster, input manifest) and the verifier code from a
`git archive` of --code-rev (the caller passes its root as --code-root). Each record is re-hashed against its dump
header (sha256 and byte count), so a mangled extraction fails rather than passes.

Positive cases: main and repeat r3 (definition 139) must PASS check_free against their roster row.
Negative controls (each must be refused by check_free with Incomplete):
  N1 r4's record (definition 135) against the 139 row;
  N2 r3 with mode "reproduction";
  N3 r3 with a top-level reference_sha256 added;
  N4 r3 against a wrong --expect-roster-sha256;
  N5 r3 against a wrong --expect-input-manifest-sha256;
  N6 r3 with its roster_row's task_argv_sha256 changed;
  N7 r3 with data_classes ["laterals"].
Exit 0 only if every positive passes and every control is refused; otherwise 1. Usage errors 2.
"""
import argparse
import copy
import hashlib
import json
import re
import subprocess
import sys
from types import SimpleNamespace

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
FETCH = f"{PKG}/refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out"
ROSTER = f"{PKG}/refree-leg-20261210/rosters/refree.tsv"
INPUTS = f"{PKG}/refree-leg-20261210/inputs/inputs-139.json"
VERIFIER = f"{PKG}/class-verifier-20261209"
PW = "/pscratch/sd/j/josephrb/ensemble-refree-leg-20261211"
WRAPPER = "ea6d4e4cb10621dc15f9686bd81f7b00bda19bb8"
RECORD_CODE = ("nd-unfolding/ensemble/ensemble_data.py", "nd-unfolding/ensemble/ensemble_common.py")
CLASS, STEM = "C_stat set A", "data_b51_j151"


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True).stdout


def dumped(text, path):
    """The bytes of one '== FILE <path> sha256=<h> bytes=<n>' block, verified against its header."""
    lines = text.split("\n")
    hits = [i for i, l in enumerate(lines) if l.startswith(f"== FILE {path} ")]
    if len(hits) != 1:
        sys.exit(f"FAIL: {path} is dumped {len(hits)} times, not once")
    m = re.fullmatch(rf"== FILE {re.escape(path)} sha256=([0-9a-f]{{64}}) bytes=(\d+)", lines[hits[0]])
    if not m:
        sys.exit(f"FAIL: the header of {path} is not the dump form")
    body = []
    for l in lines[hits[0] + 1:]:
        if l.startswith("== "):
            break
        body.append(l)
    want_sha, want_n = m.group(1), int(m.group(2))
    for cand in ("\n".join(body), "\n".join(body) + "\n", "\n".join(body).rstrip("\n"), "\n".join(body).rstrip("\n") + "\n"):
        raw = cand.encode("utf-8")
        if len(raw) == want_n and hashlib.sha256(raw).hexdigest() == want_sha:
            return raw, want_sha
    sys.exit(f"FAIL: no extraction of {path} reproduces sha256={want_sha} bytes={want_n}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--rev", required=True)
    ap.add_argument("--code-root", required=True, help="root of a git archive of --code-rev")
    ap.add_argument("--code-rev", required=True)
    a = ap.parse_args()
    rev = git(a.repo, "rev-parse", "--verify", f"{a.rev}^{{commit}}").decode().strip()
    code_rev = git(a.repo, "rev-parse", "--verify", f"{a.code_rev}^{{commit}}").decode().strip()
    print(f"rev {rev}\ncode-rev {code_rev} (verifier and ensemble code from its git archive at --code-root)")

    # the record code that wrote these records is the code at M (and at code-rev)
    for other in ("68273e627981993d03c901b6ed918719edbe2532", code_rev):
        d = git(a.repo, "diff", "--stat", WRAPPER, other, "--", *RECORD_CODE).decode()
        print(f"record code {WRAPPER[:8]} vs {other[:8]}: {'IDENTICAL' if not d.strip() else 'DIFFERS'}")
        if d.strip():
            print(d)
            return 1
    for p in RECORD_CODE:
        got = hashlib.sha256((open(f"{a.code_root}/{p}", "rb").read())).hexdigest()
        want = hashlib.sha256(git(a.repo, "show", f"{code_rev}:{p}")).hexdigest()
        if got != want:
            sys.exit(f"FAIL: --code-root's {p} is not code-rev's")

    sys.path.insert(0, f"{a.code_root}/{VERIFIER}")
    import class_verify_roster139 as r  # noqa: E402
    vsha = hashlib.sha256(open(f"{a.code_root}/{VERIFIER}/class_verify_roster139.py", "rb").read()).hexdigest()
    print(f"class_verify_roster139.py sha256 {vsha}")

    text = git(a.repo, "show", f"{rev}:{FETCH}").decode("utf-8")
    print(f"fetch {FETCH} sha256 {hashlib.sha256(text.encode()).hexdigest()}")
    roster_raw = git(a.repo, "show", f"{rev}:{ROSTER}")
    roster_sha = hashlib.sha256(roster_raw).hexdigest()
    inputs_sha = hashlib.sha256(git(a.repo, "show", f"{rev}:{INPUTS}")).hexdigest()
    print(f"roster {ROSTER} sha256 {roster_sha}\ninputs {INPUTS} sha256 {inputs_sha}")
    rows = r.roster_rows_139(roster_raw, "139", CLASS)
    row = rows[f"{STEM}.npz"]
    print(f"roster rows (139, {CLASS}): {len(rows)}; row {json.dumps(row, sort_keys=True)}")
    ns = SimpleNamespace(expect_roster_sha256=roster_sha, expect_input_manifest_sha256=inputs_sha)

    recs = {}
    for leg in ("main", "repeat"):
        for m in ("r3", "r4"):
            raw, sha = dumped(text, f"{PW}/{leg}/{m}/run.json")
            recs[(leg, m)] = json.loads(raw)
            print(f"record {leg}/{m}/run.json sha256 {sha} (re-hashed from the dump)")

    bad = 0

    def case(name, run, rr, ns_, expect_pass):
        nonlocal bad
        try:
            r.check_free(run, rr, ns_, what=name)
            got = "PASS"
        except r.Incomplete as exc:
            got = f"INCOMPLETE: {exc}"
        ok = (got == "PASS") == expect_pass
        bad += not ok
        print(f"{'OK  ' if ok else 'BAD '} {name}: {got[:220]}")

    for leg in ("main", "repeat"):
        case(f"P {leg}/r3 (139)", recs[(leg, "r3")], row, ns, True)
    r3 = recs[("main", "r3")]
    case("N1 main/r4 (135) vs the 139 row", recs[("main", "r4")], row, ns, False)
    x = copy.deepcopy(r3); x["mode"] = "reproduction"
    case("N2 mode reproduction", x, row, ns, False)
    x = copy.deepcopy(r3); x["reference_sha256"] = "0" * 64
    case("N3 top-level reference_sha256", x, row, ns, False)
    case("N4 wrong roster pin", r3, row, SimpleNamespace(expect_roster_sha256="0" * 64,
                                                        expect_input_manifest_sha256=inputs_sha), False)
    case("N5 wrong input-manifest pin", r3, row, SimpleNamespace(expect_roster_sha256=roster_sha,
                                                                expect_input_manifest_sha256="0" * 64), False)
    x = copy.deepcopy(r3); x["roster_row"] = dict(x["roster_row"], task_argv_sha256="0" * 64)
    case("N6 roster_row task_argv changed", x, row, ns, False)
    x = copy.deepcopy(r3); x["data_classes"] = ["laterals"]
    case("N7 data_classes without the class", x, row, ns, False)
    print(f"RESULT: {'PASS' if not bad else 'FAIL'} ({bad} unexpected)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
