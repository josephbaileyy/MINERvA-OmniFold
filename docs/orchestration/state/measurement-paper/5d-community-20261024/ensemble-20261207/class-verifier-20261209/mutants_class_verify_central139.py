"""Mutants of class_verify_central139.py: each removes or weakens one check, and test_class_verify_central139.py must
FAIL (an assertion, not only an error) on every one.

    python3 -B mutants_class_verify_central139.py --out RECEIPT.txt [--jobs 4]

Works on mirrors in a temp directory: this package copied, everything beside it linked. The unmutated mirror must pass
first. A time limit, or a run with no assertion failure, is NO RESULT, never killed. Exit 0 only if all are killed.
"""
import argparse
import re
import subprocess
import sys
import tempfile
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
TARGET, TEST = "class_verify_central139.py", "test_class_verify_central139.py"
#: (name, old, new): old occurs exactly once in TARGET
M = [
    ("no witness is allowed without the flag", "if not witness and not a.allow_no_witness:", "if False:"),
    ("the flag drops a given witness", "witness = rf[PRODUCT] in have", "witness = rf[PRODUCT] in have and not a.allow_no_witness"),
    ("a pass with nothing compared is accepted", 'if report["C-REPEAT"]["pass"] and n != int(witness):', "if False:"),
    ("the verdict line hides 0 witnesses", '"0 witnesses, nothing compared" if not', '"1 witness compared" if not'),
    ("a failed witness is called uncompared", '"its witness was compared or refused, and did not pass")', '"0 witnesses, nothing compared")'),
    ("a failed witness is called compared", 'if x["witnesses_passed"] else', 'if True else'),
    ("the report says no witness was given", '"witness_given": witness,', '"witness_given": False,'),
    ("the run's verdict is not checked", '"roster_sha256": ROSTER_SHA, "verdict": "PASS"}', '"roster_sha256": ROSTER_SHA}'),
    ("the roster is put back only on success", 
     "    try:\n        return v.verify(v.parse(argv))\n    finally:\n        v.ROSTER, v.ROSTER_SHA = saved\n",
     "    r = v.verify(v.parse(argv))\n    v.ROSTER, v.ROSTER_SHA = saved\n    return r\n"),
    ("the repeat's side file may differ", "if (rf[SIDE], rf[COLUMN]) != (mf[SIDE], mf[COLUMN]):", "if rf[COLUMN] != mf[COLUMN]:"),
    ("the repeat's files are not compared", "if (rf[SIDE], rf[COLUMN]) != (mf[SIDE], mf[COLUMN]):", "if False:"),
    ("nodes always reported different", '"repeat_on_a_different_node": nodes[0] != nodes[1]', '"repeat_on_a_different_node": True'),
    ("copies not named", "{k: rf[k] for k in (SIDE, COLUMN)} if witness else {}", "{}"),
    ("copies claimed with no witness", "{k: rf[k] for k in (SIDE, COLUMN)} if witness else {}", "{k: rf[k] for k in (SIDE, COLUMN)}"),
    ("the job is not checked", '"slurm_job": JOBS[attempt], "mode"', '"mode"'),
    ("the mode is not checked", '"mode": "reproduction", "definition"', '"definition"'),
    ("the definition is not checked", '"definition": "139", "data_classes": [CLASS],\n', '"data_classes": [CLASS],\n'),
    ("the class is not checked", '"data_classes": [CLASS],\n', "\n"),
    ("the reference is not checked", '"reference_sha256": reference, "roster_sha256"', '"roster_sha256"'),
    ("the run's roster is not checked", '"roster_sha256": ROSTER_SHA, "verdict": "PASS"}', '"verdict": "PASS"}'),
    ("a run with no node passes", 'if not (isinstance(run.get("node"), str) and run["node"]):', "if False:"),
    ("a failed done marker passes", 'if done.get("verdict") != "PASS" or not isinstance', "if not isinstance"),
    ("extra files in the done marker pass", "or set(products) != {PRODUCT, SIDE, COLUMN, \"run.json\"}", "or False"),
    ("the marker's run.json is not checked", 'if (products["run.json"], done.get("sha256sums_sha256")) != (sha(raw["run.json"]), sha(raw["SHA256SUMS"])):',
     'if done.get("sha256sums_sha256") != sha(raw["SHA256SUMS"]):'),
    ("the marker's SHA256SUMS is not checked", 'if (products["run.json"], done.get("sha256sums_sha256")) != (sha(raw["run.json"]), sha(raw["SHA256SUMS"])):',
     'if products["run.json"] != sha(raw["run.json"]):'),
    ("a repeated fetch block passes", 'if len(hits) != 1:\n        raise Refused(f"the fetch', 'if not hits:\n        raise Refused(f"the fetch'),
    ("a fetch block off its sha256 passes", "if sha(body) != hits[0][1].decode():", "if False:"),
    ("a repeated packed file passes", 'if len(hits) != 1:\n        raise Refused(f"the committed', 'if not hits:\n        raise Refused(f"the committed'),
    ("a packed file off its sha256 passes", "if sha(body) != digest:", "if False:"),
    ("an unknown source is skipped", "if sha(raw) not in known:", "if False:"),
    ("a missing side file passes", "for k in (SIDE, COLUMN) if mf[k] not in have]", "for k in (COLUMN,) if mf[k] not in have]"),
    ("a missing column passes", "for k in (SIDE, COLUMN) if mf[k] not in have]", "for k in (SIDE,) if mf[k] not in have]"),
    ("the released reference is not checked", "sorted({reference, mf[PRODUCT], rf[PRODUCT]} & released)", "sorted({mf[PRODUCT], rf[PRODUCT]} & released)"),
    ("the released product is not checked", "sorted({reference, mf[PRODUCT], rf[PRODUCT]} & released)", "sorted({reference, rf[PRODUCT]} & released)"),
    ("the released repeat is not checked", "sorted({reference, mf[PRODUCT], rf[PRODUCT]} & released)", "sorted({reference, mf[PRODUCT]} & released)"),
    ("a second roster member passes", "if set(members) != {MEMBER}:", "if MEMBER not in members:"),
    ("the frozen roster is not put back", "        v.ROSTER, v.ROSTER_SHA = saved\n", "        pass\n"),
    ("an existing directory is used", "if os.path.lexists(p):", "if False:"),
    ("a failed member passes", 'ok = c["pass"] and r["pass"]', 'ok = r["pass"]'),
    ("a failed repeat passes", 'ok = c["pass"] and r["pass"]', 'ok = c["pass"]'),
    ("the fetch is not pinned", 'v.pinned(FETCH, FETCH_SHA, "the refree leg\'s fetch")', "FETCH.read_bytes()"),
    ("the product's fetch is not pinned", 'v.pinned(CMODEL, CMODEL_SHA, "the main product\'s fetch")', "CMODEL.read_bytes()"),
    ("the 139 roster is not pinned", 'v.pinned(ROSTER, ROSTER_SHA, "the 139 roster")', "ROSTER.read_bytes()"),
]


def mirror(root):
    here = root / HERE.relative_to(REPO)
    here.parent.mkdir(parents=True)
    for p in HERE.parent.iterdir():
        if p != HERE:
            (here.parent / p.name).symlink_to(p)
    for p in HERE.parent.parent.iterdir():
        if p != HERE.parent:
            (here.parent.parent / p.name).symlink_to(p)
    for top in ("nd-unfolding", "2d-unfolding", "tools"):
        (root / top).symlink_to(REPO / top)
    here.mkdir()
    for p in HERE.glob("*.py"):
        shutil.copyfile(p, here / p.name)
    return here


def run(here):
    try:
        r = subprocess.run([sys.executable, "-B", TEST], cwd=here, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return None, "time limit"
    fails = sorted(set(re.findall(r"^FAIL: (\w+)", r.stderr, re.M)))
    ran = re.search(r"^Ran (\d+) tests", r.stderr, re.M)
    return (r.returncode, fails) if ran else (None, r.stderr[-300:])


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    text = (HERE / TARGET).read_text()
    bad = [n for n, old, new in M if text.count(old) != 1 or old == new]
    if bad or len({n for n, *_ in M}) != len(M):
        print(f"STOP: anchors {bad}")
        return 2
    with tempfile.TemporaryDirectory(prefix="central139-mut-") as tmp, a.out.open("x") as out:
        def say(s):
            print(s, flush=True)
            out.write(s + "\n")
        base = run(mirror(Path(tmp) / "base"))
        say(f"BASELINE {'PASS' if base == (0, []) else 'FAIL ' + str(base)}")
        if base != (0, []):
            return 2

        def one(i):
            here = mirror(Path(tmp) / f"m{i}")
            (here / TARGET).write_text(text.replace(M[i][1], M[i][2]))
            return run(here)
        killed = 0
        with ThreadPoolExecutor(a.jobs) as ex:
            for (name, *_), (rc, info) in zip(M, ex.map(one, range(len(M)))):
                state = "NO RESULT" if rc is None or (rc and not info) else "KILLED" if rc else "SURVIVED"
                killed += state == "KILLED"
                say(f"{state} {name}: {info if isinstance(info, str) else ' '.join(info)}")
        say(f"{killed}/{len(M)} killed")
        return 0 if killed == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
