"""Mutants of class_verify_ms139.py: each removes or weakens one check, and test_class_verify_ms139.py must FAIL on it.

    python3 -B mutants_class_verify_ms139.py --out RECEIPT.txt [--jobs 4]

The runner is mutants_class_verify_central139.py's, with this file's target, test and list. A mirror also
gets the checkout's .git pointer, because the fixtures read committed files with `git show` (as mutants_class_verify.py).
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutants_class_verify_central139 as runner  # noqa: E402

#: (name, old, new): old occurs exactly once in the target
M = [
    ("every record is checked against one validation", "own.expect_validation_sha256 = pins[f\"{roster_row['stem']}.npz\"]", "pass"),
    ("the record's own validation is its pin", "own.expect_validation_sha256 = pins[f\"{roster_row['stem']}.npz\"]",
     "own.expect_validation_sha256 = run['validation']['sha256']"),
    ("the verifier's record check is skipped", "return saved(run, roster_row, own, entries, what)", "return None"),
    ("the verifier's check is not put back", "        r139.check_free_b = saved\n", "        pass\n"),
    ("a table with fewer attempts", "if len(out) != N_MEMBERS or len", "if len"),
    ("a table with one member twice", "or len({m for m, _ in out.values()}) != N_MEMBERS:", "or False:"),
    ("two validation pins in one command", 'if head.count("--expect-validation-sha256") != 1:', "if False:"),
    ("a pin that is not 64 hex", "if not v.HEX64.fullmatch(pin):", "if False:"),
    ("a fetch that ended with an error", 'if lines[-1] != "" or not re.fullmatch(r"end=\\S+ rc=0", lines[-2]):', "if False:"),
    ("a malformed listing line is skipped", "        if m is None or m[3] in out:\n            raise", "        if m is None:\n            continue\n        if m[3] in out:\n            raise"),
    ("a path listed twice", "if m is None or m[3] in out:", "if m is None:"),
    ("a run folder with other files", "if stem is None or sorted(want.values()) != names:", "if stem is None:"),
    ("a link in the copy", "if p.is_symlink() or not", "if not"),
    ("an unknown file in the copy is skipped", 'raise Refused(f"--copy holds {rel}, which is not one of the class\'s files")', "continue"),
    ("a copy file at another sha256", "if sha(raw) != wanted[rel][0]:", "if False:"),
    ("a repeat's side file that differs is replaced", "if wanted[twin] != wanted[p]:", "if False:"),
    ("the files taken from the main run are not named", "from_main.append(p)", "pass"),
    ("the last look at every file is skipped", "if (sha(got[p]), len(got[p])) != (digest, size):", "if False:"),
    ("the last look leaves out the size", "if (sha(got[p]), len(got[p])) != (digest, size):", "if sha(got[p]) != digest:"),
    ("a repeat's product is taken from the main run", 'elif part == "product" and which == "main":', 'elif part == "product":'),
    ("the repeats are not given", 'for (w, _), r in runs.items() if w == "repeat"])', 'for (w, _), r in list(runs.items())[:7] if w == "repeat"])'),
    ("a pass with fewer than six repeats", 'if report["C-REPEAT"]["pass"] and len(report["C-REPEAT"]["witnesses"]) != N_MEMBERS:', "if False:"),
    ("a pass with other members", 'if report["C-COMPLETE"]["pass"] and set(report["members"]) != set(pins):', "if False:"),
    ("the report gives one pin", 'report["validation_sha256"] = pins', "pass"),
    ("an existing folder", "if os.path.lexists(p):", "if False:"),
    ("the verdict leaves out C-COMPLETE", 'ok = c["pass"] and r["pass"]', 'ok = r["pass"]'),
    ("the verdict leaves out C-REPEAT", 'ok = c["pass"] and r["pass"]', 'ok = c["pass"]'),
    ("a failed check exits 0", "return 0 if ok else 3", "return 0"),
    ("the code error is not said", 'if "code_error" in report:', "if False:"),
    ("the code pins are what the run says", '"--expect-code-sha256", str(a.out / "code-pins.json"), ', ""),
    ("the fetch's pin", 'v.pinned(FETCH, FETCH_SHA, "the run\'s fetch")', "FETCH.read_bytes()"),
    ("the main products' pin", 'v.pinned(CMODEL, CMODEL_SHA, "the main products\' fetch")', "CMODEL.read_bytes()"),
    ("the table's pin", 'v.pinned(TABLE, TABLE_SHA, "the run\'s table")', "TABLE.read_bytes()"),
    ("a changed code pin", '"evw5d.py": "f6f5', '"evw5d.py": "f7f5'),
]

plain_mirror = runner.mirror


def mirror(root):
    here = plain_mirror(root)
    git = runner.REPO / ".git"
    shutil.copyfile(git, root / ".git") if git.is_file() else (root / ".git").symlink_to(git)
    return here


if __name__ == "__main__":
    runner.mirror = mirror
    runner.TARGET, runner.TEST, runner.M = "class_verify_ms139.py", "test_class_verify_ms139.py", M
    sys.exit(runner.main())
