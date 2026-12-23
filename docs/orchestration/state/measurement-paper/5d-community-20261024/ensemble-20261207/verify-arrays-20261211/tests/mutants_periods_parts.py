#!/usr/bin/env python3
"""Mutants of the run periods' parts (PERIODS-PARTS-1222): the hook, the guard, the login, the bound list and the part
file. Each runs the suite named beside it, in a ``git archive <rev>`` copy, never the live tree.

    python3 -B tests/mutants_periods_parts.py --rev COMMIT [--check] [--only NAME ...] [--out results.tsv]

A mutation must apply exactly once, or nothing runs. The unmutated copy must pass before and after. KILLED is a suite
that fails; a time limit is NO RESULT, never a kill. Exit 0 only when every mutant is killed.

Not declared: dropping the hook's `isinstance(names, list)`. It is equivalent: anything but a list differs from
`sorted(set(names))`, so the last condition refuses it with the same message."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
PKG = f"{ENS}/verify-arrays-20261211"
HOOK, GUARD = f"{ENS}/arrays-a-20261210/class_manifest_arrays_a.py", f"{PKG}/verify_guard.py"
LOGIN, FILL, PART = f"{PKG}/login_verify.sh", f"{PKG}/fill_verify_pins.py", f"{PKG}/parts/periods139.json"
RERUN = f"{PKG}/parts/periods139r.json"
SUITES = {"hook": [f"{ENS}/arrays-a-20261210/tests/test_class_manifest_arrays_a.py", "PeriodsHook"],
          "guard": [f"{PKG}/tests/test_verify_guard.py", "PartSandbox", "PartSandboxRerun", "PartlessSandbox", "WholeClassTakesNoPart"],
          "parts": [f"{PKG}/tests/test_periods_parts.py"]}
M = [
    ("hook-digest-unchecked", "hook", HOOK, "    if sha != want_sha:\n", "    if False:\n"),
    ("hook-schema-unchecked", "hook", HOOK, 'doc.get("schema") != PART_SCHEMA or ', ""),
    ("hook-class-unchecked", "hook", HOOK, 'or doc.get("class") != ROSTER_CLASSES[cls] ', ""),
    ("hook-pw-unchecked", "hook", HOOK, ' or doc.get("pw") != pw.name:', ":"),
    ("hook-empty-members", "hook", HOOK, "not isinstance(names, list) or not names or ", "not isinstance(names, list) or "),
    ("hook-members-any-type", "hook", HOOK, "if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names) \\\n",
     "if not isinstance(names, list) or not names \\\n"),
    ("hook-members-unsorted", "hook", HOOK, "or names != sorted(set(names)):", "or len(names) != len(set(names)):"),
    ("hook-members-repeated", "hook", HOOK, "or names != sorted(set(names)):", "or names != sorted(names):"),
    ("hook-missing-member-kept-silent", "hook", HOOK, "    if missing:\n        raise Refused(f\"{len(missing)} part",
     "    if False:\n        raise Refused(f\"{len(missing)} part"),
    ("hook-writes-every-row", "hook", HOOK, '[r for r in rows if r["member"] in names]', "list(rows)"),
    ("hook-writes-every-witness", "hook", HOOK, '[r for r in reps if r["member"] in names]', "list(reps)"),
    ("hook-count-of-kept", "hook", HOOK, '"left_out_members": len(rows) - len(kept)', '"left_out_members": len(kept)'),
    ("hook-witness-count-of-kept", "hook", HOOK, '"left_out_witnesses": len(reps) - len(wits)', '"left_out_witnesses": len(wits)'),
    ("hook-says-nothing", "hook", HOOK, '"repeats": f"{rep}:{rs}", **said}', '"repeats": f"{rep}:{rs}"}'),
    ("hook-argv-without-the-part", "hook", HOOK, "(a.part, a.expect_part_sha256) if a.part else None", "None"),
    ("hook-part-optional", "hook", HOOK, "or (a.part is not None) != (a.cls in PART_CLASSES):",
     "or (a.part is not None and a.cls not in PART_CLASSES):"),
    ("hook-part-for-any-class", "hook", HOOK, "or (a.part is not None) != (a.cls in PART_CLASSES):",
     "or (a.part is None and a.cls in PART_CLASSES):"),
    ("hook-digest-optional", "hook", HOOK, "if (a.part is None) != (a.expect_part_sha256 is None) or ", "if "),
    ("hook-rerun-not-a-part-class", "hook", HOOK, 'PART_CLASSES = ("periods139", "periods139r")', 'PART_CLASSES = ("periods139",)'),
    ("guard-no-part-is-whole", "guard", GUARD, 'if a.mode == "verify" and a.cls in PART_CLASSES:',
     'if a.mode == "verify" and a.cls in PART_FILES:'),
    ("guard-never-a-part", "guard", GUARD, 'if a.mode == "verify" and a.cls in PART_CLASSES:', "if False:"),
    ("guard-part-pinned-after-the-lock", "guard", GUARD,
     "        PART.append(part_pin(a.cls))                  # Refused: exit 2, before the first chmod\n",
     "        lock(pw, vdir); PART.append(part_pin(a.cls))\n"),
    ("guard-hook-not-given-the-part", "guard", GUARD,
     '*(["--part", part[0], "--expect-part-sha256", part[1]] if part else [])])\n    if rc_m', "])\n    if rc_m"),
    ("guard-want-without-the-part", "guard", GUARD, 'out / "class-verify.json", part)', 'out / "class-verify.json")'),
    ("guard-said-part-unchecked", "guard", GUARD,
     '\n                or info.get("part_sha256") != (part[1] if part else None)):', "):"),
    ("guard-record-without-the-part", "guard", GUARD, "    if PART:\n        rec[", "    if False:\n        rec["),
    ("guard-follows-a-link", "guard", GUARD, "return str(p), read_leaf(p)[0]",
     "return str(p), hashlib.sha256(p.read_bytes()).hexdigest()"),
    ("guard-rerun-uses-the-centrals", "guard", GUARD, '"periods139r": "parts/periods139r.json"}', '"periods139r": "parts/periods139.json"}'),
    ("guard-centrals-use-the-reruns", "guard", GUARD, '{"periods139": "parts/periods139.json"', '{"periods139": "parts/periods139r.json"'),
    ("guard-classes-not-the-hooks", "parts", GUARD, 'PART_CLASSES = ("periods139", "periods139r")', 'PART_CLASSES = ("periods139",)'),
    ("fill-part-not-bound", "parts", FILL, 'f"{PKG}/parts/periods139.json", ', ""),
    ("fill-rerun-not-bound", "parts", FILL, 'f"{PKG}/parts/periods139r.json",', ""),
    ("login-bound-unchecked", "parts", LOGIN, '  grep -qxE "[0-9a-f]{64}  $pf" "$VDIR/bound.sha256" || stop', "  true || stop"),
    ("login-pw-unchecked", "parts", LOGIN, '  grep -qxF "  \\"pw\\": \\"$PWN\\"," "$W/$pf" || stop', "  true || stop"),
    ("login-pw-a-prefix", "parts", LOGIN, 'grep -qxF "  \\"pw\\": \\"$PWN\\"," "$W/$pf"', 'grep -qF "\\"pw\\": \\"$PWN" "$W/$pf"'),
    ("login-rerun-not-checked", "parts", LOGIN, 'case "$CLS" in periods139|periods139r)', 'case "$CLS" in periods139|xperiods139r)'),
    ("login-every-class-checked", "parts", LOGIN, "  pf=$HERE/parts/$CLS.json\n",
     "  :;; esac; case x in x)\n  pf=$HERE/parts/$CLS.json\n"),
    ("login-withholds-the-rerun", "parts", LOGIN, " periods139 periods139r seeds139 ", " periods139 seeds139 "),
    ("part-a-replica-for-a-central", "parts", PART, '"5b_PC_b-_j-.npz"', '"5b_PC_b3001_j-.npz"'),
    ("part-a-central-short", "parts", PART, '"5b_PB_b-_j-.npz",\n    "5b_PC_b-_j-.npz"', '"5b_PB_b-_j-.npz"'),
    ("part-another-pw", "parts", PART, "20261219T061733Z", "20261219T061734Z"),
    ("part-the-reruns-producer", "parts", PART, "2c96065956d59b29a1ec0e7c611d52536f92a785", "a4fde1d9cae498d39161dd0478de95258db36c69"),
    ("part-the-reruns-code", "parts", PART, "d81d4f46fb55f25fdf7ce2e4b9a9a63bf876beaf754bdc250eee974579e11f5d",
     "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c"),
    ("rerun-a-central-for-a-replica", "parts", RERUN, '"5b_PC_b3001_j-.npz"', '"5b_PC_b-_j-.npz"'),
    ("rerun-a-replica-short", "parts", RERUN, '    "5b_PA_b1001_j-.npz",\n', ""),
    ("rerun-the-first-runs-pw", "parts", RERUN, '"ensemble-arraysa-periods139r-', '"ensemble-arraysa-periods139-'),
    ("rerun-another-pw", "parts", RERUN, "Z\",\n  \"members\"", "0Z\",\n  \"members\""),
    ("rerun-the-first-runs-producer", "parts", RERUN, "a4fde1d9cae498d39161dd0478de95258db36c69", "2c96065956d59b29a1ec0e7c611d52536f92a785"),
    ("rerun-the-first-runs-code", "parts", RERUN, "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
     "d81d4f46fb55f25fdf7ce2e4b9a9a63bf876beaf754bdc250eee974579e11f5d"),
    ("rerun-the-first-runs-validation", "parts", RERUN, "3b8bdc49a7cf84b263fc12af090fd9119d8d3d752bc986c522923cb6d75e469c",
     "2eae38257498b6c8e1b878901226bb90791e04badf3dfa42da4c23182b8f3c4e"),
]


def git(*args, **kw):
    return subprocess.run(["git", *args], capture_output=True, check=True, **kw).stdout


def suite(root: Path, name: str, timeout: int):
    test, *classes = SUITES[name]
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, "-B", str(root / test), "-f", *classes], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, time.time() - t0, "TIME LIMIT"
    first = next((x for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))), "")
    return r.returncode, time.time() - t0, first


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--timeout", type=int, default=120)
    a = ap.parse_args()
    repo = git("rev-parse", "--show-toplevel", text=True).strip()
    rev = git("-C", repo, "rev-parse", "--verify", a.rev + "^{commit}", text=True).strip()
    src = {f: git("-C", repo, "show", f"{rev}:{f}", text=True) for f in {m[2] for m in M}}
    todo = [m for m in M if not a.only or m[0] in a.only]
    bad = [(m[0], src[m[2]].count(m[3])) for m in todo if src[m[2]].count(m[3]) != 1]
    if bad or len({m[0] for m in M}) != len(M) or (a.only and len(todo) != len(a.only)):
        print(f"STOP: not each mutation applies exactly once, or a name is unknown or repeated: {bad}", file=sys.stderr)
        return 2
    if a.check:
        print(f"OK: {len(todo)} mutations apply at {rev}")
        return 0
    lines, gaps = [], []

    def say(*cells):
        lines.append("\t".join(map(str, cells)))
        print(lines[-1], flush=True)
    with tempfile.TemporaryDirectory(prefix="ppmut-") as td:
        root = Path(td) / "repo"
        root.mkdir()
        arc = Path(td) / "a.tar"
        arc.write_bytes(git("-C", repo, "archive", rev, f"{ENS}/verify-arrays-20261211", f"{ENS}/arrays-a-20261210",
                            f"{ENS}/class-verifier-20261209", f"{ENS}/arrays-a-run-20261211/fetch-20261219T130251Z",
                            f"{ENS}/arrays-a-run-20261211/periods139r-submit-20261222T215540Z",
                            f"{ENS}/pilot-20261208",       # the arrays-a package imports it
                            f"{ENS}/second-reader-20261211", f"{ENS}/ll5d-class-verify-20261211",       # bound files
                            f"{ENS}/f0-class-verify-20261219", "nd-unfolding/pv-ladder/readouts/h2_definition.json",
                            "nd-unfolding/ensemble", "docs/orchestration/fleet-power",
                            "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207"))
        with tarfile.open(arc) as tf:
            tf.extractall(root, filter="tar")
        arc.unlink()
        names = sorted({m[1] for m in todo})
        for when in ("baseline", "baseline-after"):
            if when == "baseline-after":
                for name, s, f, old, new in todo:
                    (root / f).write_text(src[f].replace(old, new))
                    rc, secs, first = suite(root, s, a.timeout)
                    (root / f).write_text(src[f])
                    verdict = "NO RESULT" if rc is None else "KILLED" if rc else "SURVIVED"
                    gaps += [name] * (verdict != "KILLED")
                    say(name, verdict, rc, f"{secs:.1f}", first)
            for s in names:
                rc, secs, first = suite(root, s, a.timeout)
                say(when, s, f"rc={rc}", f"{secs:.1f}s", first)
                if rc != 0:
                    print("STOP: the unmutated copy does not pass", file=sys.stderr)
                    return 2
    say(f"# rev {rev}; {len(todo)} mutants; killed {len(todo) - len(gaps)}; gaps {len(gaps)} {gaps}")
    if a.out:
        a.out.write_text("\n".join(lines) + "\n")
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
