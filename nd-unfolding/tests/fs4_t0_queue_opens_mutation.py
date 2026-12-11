#!/usr/bin/env python3
"""Mutation check of tests/test_fs4_t0_queue_opens.py, in the pattern of tests/fs4t1_readout_mutation.py.

Each mutation plants one defect in a copy of one file and must make the NAMED test fail. The run is on a mirror tree
outside the live one: the mutated files and the test files are copies, everything else is a symlink. Exit 0 only if

* the unmutated suite passes in the mirror with the expected test count, none skipped;
* every mutation's anchor occurs exactly once, and the mutated file still compiles (else the mutant is INVALID);
* every mutation is killed by its named test, which is the only test run for it.

    OMP_NUM_THREADS=1 nice -n 19 python3 -B nd-unfolding/tests/fs4_t0_queue_opens_mutation.py [--only LABEL] [--jobs 1]
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
EN, QU, RD, TR, NX, PN, MF = ("fs4_t0_entry.py", "fs4_t0_queue.py", "fs4_readout.py", "s5p_truths.py", "s5p_nullexp.py",
                              "s5n_pseudo.py", "fs4_manifest.py")
FILES = (EN, QU, RD, TR, NX, PN, MF)
T = "test_fs4_t0_queue_opens"
COPIED_TESTS = (f"{T}.py", "fs4_t0_queue_opens_mutation.py", "test_fs4_readout.py")  # it resolves its own path
EXPECTED_TESTS = 11

MUTATIONS = [  # (label, file, anchor, replacement, the test that must fail)
    # the guard: a consumer that opens a new JSON-named path, or a runner that changes its consumer call
    ("guard: the fine consumer also opens numerator.path", TR, '    path = Path(ratio["rho_npz"]["path"])\n',
     '    sha256(Path(ratio["numerator"]["path"]))\n    path = Path(ratio["rho_npz"]["path"])\n',
     "test_the_declared_fields_are_exactly_the_recorded_opens"),
    ("guard: the fine consumer stops opening rho_npz", TR,
     '    if sha256(path) != ratio["rho_npz"]["sha256"]:\n        raise ValueError(f"{path}: digest differs from the fine-ratio file\'s")\n'
     '    return np.asarray(np.load(path, allow_pickle=False)["rho"], float)\n',
     '    return np.ones(1)\n', "test_the_declared_fields_are_exactly_the_recorded_opens"),
    ("guard: the runner's alternative call changes", NX,
     "        r_h = r_h * s5n_pseudo.truth_weight(a.alternative_truth, base, a.alternative_amplitude, alt)",
     "        r_h = r_h * s5n_pseudo.truth_weight(a.alternative_truth, inputs, a.alternative_amplitude, alt)",
     "test_the_runners_still_make_the_consumer_calls_the_guard_repeats"),
    ("guard: build_pseudo's truth call changes", PN, "    r = truth_weight(truth, inputs, amplitude, ratio)",
     "    r = truth_weight(truth, inputs, amplitude, None if ratio is None else dict(ratio))",
     "test_the_runners_still_make_the_consumer_calls_the_guard_repeats"),
    # (i) the argv
    ("argv: a row keeps the original --bkg", QU,
     '    argv = set_opt(set_opt(argv, "--npz", staged["npz"]), "--bkg", staged["bkg"])',
     '    argv = set_opt(argv, "--npz", staged["npz"])',
     "test_every_row_opens_only_staged_paths_outside_every_forbidden_root"),
    # (ii) the hook
    ("hook: the forbidden check dropped", EN, '        if touches(p, staged["forbid"]):\n', "        if False:\n",
     "test_each_class_opens_through_the_bound_hook_with_the_map"),
    # anchored in tier3's T0 fix (lane/step4-t0-fix-20261210)
    ("smoke: the last uncovered class is not added", QU,
     '            covered.add(c)\n            smoke_ids.append(r["id"])\n',
     '            covered.add(c)\n            smoke_ids.append(r["id"]) if len(covered) < 12 else None\n',
     "test_the_smoke_holds_a_row_of_every_class"),
    ("map: the first F null's rho is left unmapped", EN, '        out[rho["path"]] = (staged, f["sha256"])\n',
     '        out.update({rho["path"]: (staged, f["sha256"])} if out else {})\n',
     "test_the_map_covers_every_fine_ratio_a_row_names_and_nothing_else"),
    ("map: a staged rho carries a wrong sha256", EN, '        out[rho["path"]] = (staged, f["sha256"])\n',
     '        out[rho["path"]] = (staged, f["sha256"][::-1])\n',
     "test_every_mapped_ratio_is_in_the_readouts_pinned_map_with_the_same_digest"),
    ("readout: add_ratios adds no digest", RD, '        digest[f["staged"]] = f["sha256"]\n', "        pass\n",
     "test_every_mapped_ratio_is_in_the_readouts_pinned_map_with_the_same_digest"),
    ("readout: add_ratios adds no root", RD,
     '    return {**staged, "roots": {**staged["roots"], "ratios": root}, "digest": digest}\n',
     '    return {**staged, "digest": digest}\n',
     "test_every_mapped_ratio_is_in_the_readouts_pinned_map_with_the_same_digest"),
    ("entry: opened_roots omits the ratio root", EN,
     '    return {"bank": staged["bank"], "detector_dir": staged["detector_dir"], "ratios": staged["ratios_root"]}\n',
     '    return {"bank": staged["bank"], "detector_dir": staged["detector_dir"]}\n',
     "test_every_mapped_ratio_is_in_the_readouts_pinned_map_with_the_same_digest"),
    ("hook: opens under the ratio root are not recorded", EN,
     '    recorded = [staged["bank"], staged["detector_dir"]] + ([staged["ratios_root"]] if staged.get("ratios_root") else [])\n',
     '    recorded = [staged["bank"], staged["detector_dir"]]\n',
     "test_each_class_opens_through_the_bound_hook_with_the_map"),
    # tier3's item 4: the smoke manifest and readout on the fixed smoke's rows
    ("manifest: the smoke queue keeps no closure row", MF,
     '            products = [p for p in products if p["task_id"] in set(ids)]\n',
     '            products = [p for p in products if p["task_id"] in set(ids) and (p["family"] != "B" or p["witness"])]\n',
     "test_the_smoke_manifest_and_readout_accept_every_smoke_row"),
    ("readout: an opened file needs no pinned digest", RD,
     '        elif not M._HEX.match(str(staged["digest"].get(p))):\n', "        elif False:\n",
     "test_the_smoke_manifest_and_readout_accept_every_smoke_row"),
]


def mirror(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir()
    for e in REPO.iterdir():
        if e.name != "nd-unfolding":
            (repo / e.name).symlink_to(e)
    nd = repo / "nd-unfolding"
    nd.mkdir()
    for e in ND.iterdir():
        if e.name in FILES or e.name == "tests":
            continue
        if e.suffix == ".py" and e.is_file() and not e.is_symlink():
            (nd / e.name).write_bytes(e.read_bytes())  # a copy, so the mirror's modules import the mirror's files
        else:
            (nd / e.name).symlink_to(e)
    for f in FILES:
        (nd / f).write_bytes((ND / f).read_bytes())
    tests = nd / "tests"
    tests.mkdir()
    for e in HERE.iterdir():
        if e.name in COPIED_TESTS:
            (tests / e.name).write_bytes(e.read_bytes())
        elif e.name != "__pycache__":
            (tests / e.name).symlink_to(e)
    return nd


def run_suite(nd: Path, only=None):
    env = {"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "OPENBLAS_NUM_THREADS": "1"}
    if os.environ.get("TMPDIR"):
        env["TMPDIR"] = os.environ["TMPDIR"]
    cmd = [sys.executable, "-B", "-W", "ignore", "-m", "unittest", f"nd-unfolding/tests/{T}.py"]
    if only:
        cmd += ["-k", only]
    p = subprocess.run(cmd, cwd=nd.parent, capture_output=True, text=True, timeout=3600, env=env)
    return p.returncode, p.stdout + p.stderr


def failing(out: str) -> set:
    return set(re.findall(r"^(?:FAIL|ERROR): (\w+)", out, re.M))


def test_names() -> set:
    return set(re.findall(r"^    def (test_\w+)\(", (HERE / f"{T}.py").read_text(), re.M))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    labels = [m[0] for m in MUTATIONS]
    names = test_names()
    unknown = sorted({m[4] for m in MUTATIONS} - names)
    prefixes = sorted(m[4] for m in MUTATIONS if any(n != m[4] and m[4] in n for n in names))
    if len(set(labels)) != len(labels) or unknown or prefixes:
        print(f"THE TABLE: a label is repeated, or named tests do not exist {unknown} or select more than one {prefixes}")
        return 1
    with tempfile.TemporaryDirectory() as d:
        rc, out = run_suite(mirror(Path(d)))
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    if rc != 0 or not ran or int(ran.group(1)) != EXPECTED_TESTS or "skipped" in out:
        print(f"UNMUTATED SUITE: rc {rc}, ran {ran.group(1) if ran else '?'} of {EXPECTED_TESTS} expected tests\n" + out[-3000:])
        return 1
    print(f"unmutated suite: {ran.group(1)} tests OK, none skipped, in the mirrored tree", flush=True)
    todo = [m for m in MUTATIONS if not a.only or a.only in m[0]]
    ok = True

    def one(m):
        label, fname, old, new, test = m
        src = (ND / fname).read_text()
        if src.count(old) != 1:
            return label, test, None, f"NOT APPLIED: anchor occurs {src.count(old)} times"
        mutated = src.replace(old, new)
        try:
            compile(mutated, fname, "exec")
        except SyntaxError as exc:
            return label, test, None, f"INVALID: the mutated file does not compile ({exc.msg}, line {exc.lineno})"
        with tempfile.TemporaryDirectory() as d:
            nd = mirror(Path(d))
            (nd / fname).write_text(mutated)
            _, out = run_suite(nd, only=test)
        ran = re.search(r"^Ran (\d+) tests?", out, re.M)
        if not ran or int(ran.group(1)) != 1 or "_FailedTest" in out or "setUpModule" in out:
            return label, test, None, "INVALID: the named test did not run alone (import or fixture failure)\n" + out[-600:]
        return label, test, failing(out), ""

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for label, test, fails, why in ex.map(one, todo):
            if fails is None:
                print(f"MUTATION {why}  [{label}]", flush=True)
                ok = False
                continue
            killed = test in fails
            ok &= killed
            print(f"{'KILLED' if killed else 'SURVIVED':8s}  {label:58s} by {test}"
                  + ("" if killed else f"  (failing: {sorted(fails)})"), flush=True)
    print("MUTATION CHECK ::", "PASS" if ok else "FAIL", f"({len(todo)} mutations)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
