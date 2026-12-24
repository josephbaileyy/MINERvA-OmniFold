"""Mutation check for the step (iii) rerun files: every mutant must make tests/test_pfb_s_rerun.py fail.
Each mutant edits a scratch copy of nd-unfolding (the derived runner is regenerated from a mutated table where the
mutant is in the table). Prints one line per mutant and exits 1 if any survives or the baseline fails."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
FILES = ["sbatch_pfb_s.sh", "sbatch_pfb_s_rerun.sh", "fb_pilot_s_rerun_read.py", "fb_pilot_s_analyze.py",
         "tests/pfb_s_rerun_derived.py", "tests/test_pfb_s_rerun.py"]
TABLE, DERIVED, READ = "tests/pfb_s_rerun_derived.py", "sbatch_pfb_s_rerun.sh", "fb_pilot_s_rerun_read.py"
MUTANTS = [
    ("the derived file's --time reverted (file only)", DERIVED, "#SBATCH --time=1:15:00", "#SBATCH --time=0:50:00", False),
    ("the root reverted to 62947303's", TABLE, 'ROOT_RERUN = "/pscratch/sd/j/josephrb/pfbs-20261210"',
     'ROOT_RERUN = "/pscratch/sd/j/josephrb/pfbs-20261209"', True),
    ("the TimeLimit preflight accepts any value", TABLE, """'    [ "$TL" = "01:15:00" ] \\\\'""",
     """'    [ -n "$TL" ] || [ "$TL" = "01:15:00" ] \\\\'""", True),
    ("the projection limit back to the parent's 2,900 s", TABLE,
     'f"PROJ_LIMIT=$(( {TL_S} - (t0 - JOBT0) - {MARGIN_S} ))"', '"PROJ_LIMIT=2900"', True),
    ("the projection margin dropped", TABLE, "MARGIN_S = 300", "MARGIN_S = 0", True),
    ("the prep term dropped", TABLE, "(t0 - JOBT0) - {MARGIN_S}", "{MARGIN_S}", True),
    ("one more parent line changed (the job name)", TABLE, "    8: [\"#SBATCH --time=1:15:00\"],",
     "    8: [\"#SBATCH --time=1:15:00\"],\n    9: [\"#SBATCH --job-name=pfbs_rerun\"],", True),
    ("VOLATILE widened by a science field", READ, '"gate_seconds"})', '"gate_seconds", "pseudo_seed"})', False),
    ("arrays not compared", READ, "elif x.dtype != y.dtype or x.shape != y.shape or x.tobytes() != y.tobytes():",
     "elif False:", False),
    ("array bytes not compared (dtype and shape only)", READ, " or x.tobytes() != y.tobytes():", ":", False),
    ("a missing product skipped", READ, 'diffs.append(f"{rel}: missing in the rerun")', "pass", False),
    ("sidecar gates ignored", READ, "VOLATILE | SIDECAR_EXTRA), strip(load_json(b), VOLATILE | SIDECAR_EXTRA)",
     'VOLATILE | SIDECAR_EXTRA | {"gates"}), strip(load_json(b), VOLATILE | SIDECAR_EXTRA | {"gates"})', False),
    ("edges not compared", READ, "for rel in edges + runs:", "for rel in runs:", False),
    ("the read drops the rerun root", READ, ",\n                     root_declared=ROOT_RERUN)", ")", False),
]


def run_tests(root: Path) -> int:
    return subprocess.run([sys.executable, "tests/test_pfb_s_rerun.py"], cwd=root, capture_output=True).returncode


def regenerate(root: Path) -> None:
    code = ("import sys; sys.path.insert(0, 'tests'); import pfb_s_rerun_derived as T; "
            "open(T.DERIVED, 'w').write(T.derive(open(T.PARENT).read()))")
    subprocess.run([sys.executable, "-c", code], cwd=root, check=True)


def copy_tree(dst: Path) -> None:
    for f in FILES:
        (dst / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ND / f, dst / f)


def main() -> int:
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        base = Path(d) / "base"
        copy_tree(base)
        rc = run_tests(base)
        print(f"baseline: tests rc={rc} ({'PASS' if rc == 0 else 'FAIL'})")
        if rc != 0:
            return 1
        for i, (name, f, old, new, regen) in enumerate(MUTANTS, 1):
            m = Path(d) / f"m{i}"
            copy_tree(m)
            text = (m / f).read_text()
            if text.count(old) != 1:
                print(f"m{i} {name}: NOT APPLIED ({text.count(old)} matches)")
                bad += 1
                continue
            (m / f).write_text(text.replace(old, new))
            if regen:
                regenerate(m)
            rc = run_tests(m)
            print(f"m{i} {name}: {'KILLED' if rc != 0 else 'SURVIVED'}")
            bad += rc == 0
    print(f"{len(MUTANTS) - bad}/{len(MUTANTS)} killed")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
