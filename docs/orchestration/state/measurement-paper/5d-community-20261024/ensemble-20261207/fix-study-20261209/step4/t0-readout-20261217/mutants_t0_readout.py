"""Mutation run for the T0 readout driver: every mutant must be killed by test_t0_readout.py.

    python3 -I -B mutants_t0_readout.py [--only NAME_SUBSTRING ...]

Each mutant is applied to a COPY of t0_readout.py, inside a temporary tree that mirrors the repo paths the tests read:
this package, fs4-t0-fleet-20261214 (reprice_t0_full.py, make_t0_fleet.py) and docs/orchestration/fleet-power. The
copy tree is not a git checkout, so the suite archives step-A's M from this repo (T0RO_M_SRC). A BASELINE (no edit)
must pass first, with the direct run running every test unittest's loader finds and skipping none. Each mutation's old
text must occur exactly once. Only a suite that ends in unittest's own FAIL/ERROR report KILLS: a suite that does
not end in 900 s, or fails without that report (a harness crash; read 1), is BAD (KI-125).
Serial. Prints one line per mutant; exit 0 only if the baseline passes and every mutant is killed.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True,
                           text=True).stdout.strip())
REL = HERE.relative_to(REPO)
FLEET = (HERE.parents[2] / "fs4-t0-fleet-20261214").relative_to(REPO)
FP = Path("docs/orchestration/fleet-power")
D = "t0_readout.py"
# R08a (run 2): read 1's exact job-log check also refuses a missing own log, so dropping the `need` entry alone was
# equivalent (it survived run 2 at 43d83f76). R08a now drops both: the `need` entry, and the exact check's refusal of no log.
_SRC = (HERE / D).read_text()
_A = 'need = [f"root/fs4_t0_{kind}_{job}.out.txt", '
_B = 'if outs != [f"root/fs4_t0_{kind}_{job}.out.txt"]:'
R08A_OLD = _SRC[_SRC.index(_A):_SRC.index(_B) + len(_B)]
R08A_NEW = R08A_OLD.replace(_A, 'need = [').replace(_B, 'if outs not in ([], [f"root/fs4_t0_{kind}_{job}.out.txt"]):')
SNAP = None

MUTANTS = [
    # R01
    ('R01a the receipt path shape is not checked', D,
     'if not re.fullmatch(r"docs/orchestration/[A-Za-z0-9._/-]+", rel) or re.search(r"(^|/)\\.\\.?(/|$)|//", rel):\n        raise Refused(f"R01',
     'if False:\n        raise Refused(f"R01'),
    ('R01b a symlink passes as a regular file', D, 'if typ != "blob" or mode not in ("100644", "100755"):', 'if typ != "blob":'),
    # R02
    ('R02a pass-check: the fetch count need not equal the tar members', D,
     'if not m or m.group(1) != m.group(2):\n        raise Refused("R02', 'if not m:\n        raise Refused("R02'),
    ('R02b fetch-rc.txt is not read', D, 'if (t.text("fetch-rc.txt") or "").rstrip("\\n") != "0":', 'if False:'),
    # R03
    ('R03a root/ may hold files the tar did not', D, '    if want != have:\n        raise Refused(f"R03',
     '    if want - have:\n        raise Refused(f"R03'),
    ('R03b root-renames.txt is not compared', D,
     'if sorted((t.text("root-renames.txt") or "").splitlines()) != renames:', 'if False:'),
    # R04
    ('R04a a full DONE of 101 (this job\'s rows only) is accepted', D,
     'not (int(dm.group(2)) == int(dm.group(3)) == len(queue_rows)):',
     'not (int(dm.group(2)) == int(dm.group(3)) and int(dm.group(2)) in (len(queue_rows), len(shard_rows))):'),
    ('R04b DONE\'s mode is not compared with the kind', D, 'if not dm or dm.group(1) != kind or not', 'if not dm or not'),
    ('R04c the queue premise at M is not checked', D,
     'if sorted(queue_rows) != sorted(expect) or len(set(expect)) != len(expect):', 'if False:'),
    # R05
    ('R05a a FAILED passes', D, 're.search(r"(^|/)(STOP|FAILED)$", n[len(L):])', 're.search(r"(^|/)(STOP)$", n[len(L):])'),
    ('R05b only a top-level STOP is seen', D, 're.search(r"(^|/)(STOP|FAILED)$", n[len(L):])',
     're.fullmatch(r"(STOP|FAILED)", n[len(L):])'),
    # R06
    ('R06a a missing node directory passes R06', D, 'if node_names != {f"node-{k}" for k in range(nodes)}:',
     'if not node_names <= {f"node-{k}" for k in range(nodes)}:'),
    ('R06b an extra node directory passes', D, 'if node_names != {f"node-{k}" for k in range(nodes)}:',
     'if not {f"node-{k}" for k in range(nodes)} <= node_names:'),
    # R07 (the director: one drops the M-regenerated per-node shard check)
    ('R07a the per-node shard check at M is dropped', D, '        if got != exp:\n            raise Refused(f"R07',
     '        if False:\n            raise Refused(f"R07'),
    ('R07b a stamp need not be one epoch number', D, '                if not rp.STAMP_RE.fullmatch(s):', '                if s is None:'),
    ('R07c an end need not follow its start', D, '            if not en[i] > st[i]:', '            if False:'),
    # R08
    ('R08a the job log is not required', D, R08A_OLD, R08A_NEW),
    ('R08b a SHA256SUMS line need not be a sha256 and an npz', D, 'bad = [s for s in sums if not SUMS_LINE.fullmatch(s)]',
     'bad = []'),
    ('R08c the smoke\'s truth control is not required', D, '        need.append(L + "truth-control.json")', '        pass'),
    # R09
    ('R09a any READOUT value passes R09', D, 'if readout_rc not in ("0", "3", "4"):', 'if False:'),
    # R10
    ('R10a the manifest\'s schema and mode are not checked', D,
     'if man.get("schema") != MANIFEST_SCHEMA or man.get("mode") != kind:', 'if False:'),
    ('R10b the manifest need not come from fs4_manifest.py at M', D,
     'if man.get("code_sha256") != {"fs4_manifest.py": at_m["fs4_manifest.py"]}:', 'if False:'),
    # R11
    ('R11a the readout\'s schema and mode are not checked', D,
     'if ro.get("schema") != READOUT_SCHEMA or ro.get("mode") != rmode:', 'if False:'),
    ('R11b the readout need not name the committed manifest', D,
     'or mref.get("sha256") != sha256(man_raw):', 'or False:'),
    ('R11c the readout need not come from the code at M', D, 'if ro.get("code_sha256") != at_m:', 'if False:'),
    # R12
    ('R12a READOUT need not agree with the verdict', D, '    if readout_rc != expect_rc:', '    if False:'),
    # read 1 (agy hydrogen-high) BLOCKER and fixes
    ('R12b read 1 BLOCKER: any verdict string passes', D, 'or verdict not in VERDICTS[kind]:', 'or False:'),
    ('R12f read 2 MAJOR: an unhashable verdict is a traceback', D, 'if not isinstance(verdict, str) or verdict', 'if verdict'),
    ('R12c read 1 BLOCKER: the verdict need not agree with the manifest', D,
     '    if (verdict == "INCOMPLETE" and mv != "INCOMPLETE") or (mv == "INCOMPLETE" and verdict not in ("INCOMPLETE", "STOP")) \\\n'
     '            or (mv not in ("BUILT", "INCOMPLETE") and verdict != "STOP"):', '    if False:'),   # read 2: whole condition
    ('R12g read 2: a manifest INCOMPLETE under a non-STOP verdict passes', D,
     ' or (mv == "INCOMPLETE" and verdict not in ("INCOMPLETE", "STOP"))', ' or False'),
    ('R12d read 1: INCOMPLETE over a BUILT manifest passes', D,
     '(verdict == "INCOMPLETE" and mv != "INCOMPLETE") or', 'False or'),
    ('R12e read 1: a manifest neither BUILT nor INCOMPLETE need not give STOP', D,
     'or (mv not in ("BUILT", "INCOMPLETE") and verdict != "STOP"):', 'or False:'),
    ('R03c read 1: a member off the fixed list passes', D,
     '    if off:\n        raise Refused(f"R03: tar-list.txt has members', '    if False:\n        raise Refused(f"R03: tar-list.txt has members'),
    ('R08d read 1: another job\'s log passes', D, 'if outs != [f"root/fs4_t0_{kind}_{job}.out.txt"]:', 'if False:'),
    ('R08e read 1: a SHA256SUMS path may hold a dot segment', D, 'runs/(?!(?:.*/)?\\.\\.?(?:/|$))', 'runs/'),
    ('R01c read 1: a non-UTF-8 file name is replaced, not refused', D,
     'r.stdout.decode("utf-8", errors="strict")', 'r.stdout.decode("utf-8", errors="replace")'),
    ('J1 read 1: NaN and Infinity are read as numbers', D, 'parse_constant=no_constant, parse_float=finite)',
     'parse_float=finite)'),
    ('J2 read 2: a number that overflows a double is read as Infinity', D, 'parse_constant=no_constant, parse_float=finite)',
     'parse_constant=no_constant)'),
    ('R11d read 1: the manifest path needs no / boundary', D, '.endswith(f"/read/fs4-manifest-{kind}.json")',
     '.endswith(f"read/fs4-manifest-{kind}.json")'),
    ('R11e read 1: a result field of the wrong type is a traceback', D, 'except (AttributeError, TypeError, OverflowError) as e:',
     'except ZeroDivisionError as e:'),
    ('R11f read 2: a huge integer in b_bkg is a traceback', D, 'except (AttributeError, TypeError, OverflowError) as e:',
     'except (AttributeError, TypeError) as e:'),
    ('F1 read 2: a falsy field of the wrong type becomes empty (`or {}`)', D, '    if v is None:\n        return typ()',
     '    if not v:\n        return typ()'),
    ('F2 read 2: a field of the wrong type is taken as is', D, '    if not isinstance(v, typ) or isinstance(v, bool):',
     '    if False:'),
    ('RS1 read 1: the early returns get made-up figure sections', D, 'if kind == "full" and "g3b" in ro:',
     'if kind == "full" and ro.get("verdict") in VERDICTS["full"]:'),
    # outcome, exit, write (the director: the driver's own summary must not feed the outcome or the exit code)
    ('O1 the b_bkg summary feeds the outcome', D,
     'rec["outcome"] = "PASS" if ro["verdict"] == c["pass_verdict"] else "RETURNS-TO-DIRECTOR"',
     'rec["outcome"] = "PASS" if ro["verdict"] == c["pass_verdict"] and (rec["results"].get("b_bkg_summary_by_this_driver")'
     ' or {"T0R": {"n": 1}})["T0R"]["n"] else "RETURNS-TO-DIRECTOR"'),
    ('O2 a non-pass verdict exits 0', D, 'return rec, (RC_OK if rec["outcome"] == "PASS" else RC_OUTCOME)', 'return rec, RC_OK'),
    ('O3 --write overwrites a record', D, 'with open(target, "x") as f:', 'with open(target, "w") as f:'),
    # R13 (DIR-RULING-T0-FULL-NO-E-1218): FULL product freshness
    ('R13a the full run skips R13', D, '    if kind == "full":\n        fresh = freshness(', '    if False:\n        fresh = freshness('),
    ('R13b a row under MIN_ROW_S passes', D, 'short = sorted(i for i in shard_rows if row_s[i] < MIN_ROW_S)', 'short = []'),
    ('R13c the 300 s boundary is exclusive', D, 'if row_s[i] < MIN_ROW_S)', 'if row_s[i] <= MIN_ROW_S)'),
    ('R13d the threshold is 60 s', D, 'MIN_ROW_S = 300 ', 'MIN_ROW_S = 60 '),
    ('R13e no smoke receipt is not refused', D, '    if not smoke_rel:\n        raise Refused(', '    if False:\n        raise Refused('),
    ('R13f the smoke receipt is not checked as a smoke', D,
     '        sm = check_receipt(repo, smoke_rel.rstrip("/"), "smoke", q, nd)',
     '        sm = {"sums": Tree(repo, smoke_rel.rstrip("/")).text("root/log-smoke/SHA256SUMS").splitlines(), '
     '"readout_rc": "0", "job": "-", "tree": Tree(repo, smoke_rel.rstrip("/"))}'),
    ('R13g the smoke READOUT need not be 0', D, '    if sm["readout_rc"] != "0":', '    if False:'),
    ('R13h a missing full product passes', D, '    if missing:\n        raise Refused(', '    if False:\n        raise Refused('),
    ('R13i a full product already in the smoke passes', D, '    if before:\n        raise Refused(', '    if False:\n        raise Refused('),
    ('R13j a changed or gone smoke product passes', D, '    if moved:\n        raise Refused(', '    if False:\n        raise Refused('),
    ('R13k a product no row made passes', D, '    if extra:\n        raise Refused(', '    if False:\n        raise Refused('),
    ('R13l a path listed twice keeps the last', D, '        if path in out:\n            raise Refused(', '        if False:\n            raise Refused('),
    ('R13m one product per row at M is not checked', D,
     '    if len(mine) != len(shard_rows) or len(set(mine)) != len(mine):', '    if False:'),
    ('R13n the CLI does not require --smoke-receipt for full', D,
     '    if (a.kind == "full") != bool(a.smoke_receipt):', '    if a.kind == "smoke" and a.smoke_receipt:'),
]


def build_tree(root):
    shutil.copytree(SNAP, root / REL, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt", "reads"))
    for rel in (FLEET, FP):
        shutil.copytree(REPO / rel, root / rel, ignore=shutil.ignore_patterns("__pycache__", "reads", "mutants-*.txt"))


def run_case(name, fname, old, new, tmpbase):
    root = Path(tempfile.mkdtemp(prefix="t0rm-", dir=tmpbase))
    try:
        build_tree(root)
        pkg = root / REL
        if fname:
            p = pkg / fname
            src = p.read_text()
            if src.count(old) != 1:
                return "BAD", f"the old text occurs {src.count(old)} times"
            p.write_text(src.replace(old, new))
        env = dict(os.environ, TMPDIR=str(tmpbase), T0RO_M_SRC=str(REPO))
        env.pop("PYTHONPATH", None)
        try:
            t = subprocess.run([sys.executable, "-I", "-B", str(pkg / "test_t0_readout.py")], capture_output=True,
                               text=True, env=env, timeout=900)
        except subprocess.TimeoutExpired:
            return "BAD", "TIMEOUT: the suite did not end in 900 s" + ("" if fname else " (baseline)")
        tail = [l for l in t.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
        if t.returncode == 0 and not fname:
            ran = re.findall(r"(?m)^Ran (\d+) tests? in ", t.stderr)
            code = ("import sys, unittest; sys.path.insert(0, sys.argv[1]); import test_t0_readout as t; "
                    "print(unittest.defaultTestLoader.loadTestsFromModule(t).countTestCases())")
            c = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(pkg)], capture_output=True, text=True,
                               env=env, cwd=pkg, timeout=300)
            seen = c.stdout.strip()
            if c.returncode != 0 or not seen.isdigit() or len(ran) != 1 or ran[0] != seen:
                return "BAD", f"the direct run ran {ran} tests, the loader finds {seen!r} (rc {c.returncode})"
            if not re.search(r"(?m)^OK$", t.stderr):
                return "BAD", "the baseline did not end in a bare OK (a skip, or another ending)"
        if t.returncode == 0:
            return "SURVIVED", ""
        if not tail or not re.search(r"(?m)^FAILED \((?:failures|errors)=", t.stderr):   # read 1: a harness crash is no kill
            return "BAD", "the suite failed without unittest's FAIL/ERROR report: " + \
                (t.stderr.strip().splitlines() or ["(no output)"])[-1][:120]
        return "KILLED", tail[0][:160]
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--only", action="append")
    a = ap.parse_args(argv)
    global SNAP
    tmpbase = Path(os.environ.get("TMPDIR", tempfile.gettempdir()))
    snapdir = Path(tempfile.mkdtemp(prefix="t0rm-snap-", dir=tmpbase))
    try:
        SNAP = snapdir / "pkg"
        shutil.copytree(HERE, SNAP, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt", "reads"))
        print("snapshot " + " ".join(f"{p.name}={hashlib.sha256(p.read_bytes()).hexdigest()[:12]}"
                                     for p in sorted(SNAP.glob("*")) if p.is_file()), flush=True)
        verdict, why = run_case("BASELINE", None, None, None, tmpbase)
        print(f"BASELINE {'PASS' if verdict == 'SURVIVED' else 'FAIL ' + why}", flush=True)
        if verdict != "SURVIVED":
            return 1
        todo = [m for m in MUTANTS if not a.only or any(o in m[0] for o in a.only)]
        bad = 0
        for m in todo:
            verdict, why = run_case(*m, tmpbase)
            print(f"{verdict:8} {m[0]}  {why}", flush=True)
            bad += verdict != "KILLED"
        print(f"mutants: {len(todo)} run of {len(MUTANTS)} defined, {bad} not killed")
        return 1 if bad else 0
    finally:
        shutil.rmtree(snapdir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
