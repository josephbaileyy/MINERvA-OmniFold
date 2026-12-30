"""Faults put into this package on purpose; the tests must notice each one. Run it from the repository, with a scratch folder: faults_parts139.py DIR [JOBS [K/N]]
With K/N, only every N-th fault from the K-th on (0/N also runs the package without a fault).
The scripts' parts that boot139-20261226 has too have their own faults there. Each fault here changes the generator or a program in a copy of the repository's working files, writes the package again and runs the tests without the class Generated, which would
notice any change at once. A run that ends in another way than by failing tests counts as NO RESULT, never as noticed. Not a test file: the hosted checks don't run it."""
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
REL = PKG.relative_to(REPO)
MK, EN, BP = "mk_parts139.py", "entry_parts.py", "boot_parts.py"
FAULTS = [
    ("inputs opened plainly in the runs", EN, "noatime139.install()\n\n\ndef", "\n\ndef"),
    ("a rounding line may resample too", EN, 'or any(x.split(":")[0] not in ("--pairs=-", "-") for a in argv if a.startswith("--pairs") for x in a.split(","))', ""),
    ("a rounding line needs no shift", EN, 'not any(x.startswith("--pairs=-:") for x in argv) or ', ""),
    ("every line varies all streams", BP, "part_replica.part_replica(exp, b, streams)", 'part_replica.part_replica(exp, b, ["data", "simulation", "background"])'),
    ("the record names no streams", BP, ', "varied_streams": streams}', "}"),
    ("the record lacks part_replica.py", BP, '"part_replica.py": s5n_pseudo.sha256_path(Path(part_replica.__file__).resolve()), ', ""),
    ("background varied with the simulation", MK, '{"data": "data,background", "simulation": "simulation"}', '{"data": "data", "simulation": "simulation,background"}'),
    ("record's streams not checked", MK, r', varied_streams=opt(a, \"--vary\").split(\",\"))))', "))) # "),
    ("record's shift not checked", MK, "bootstrap_seed=b, jitter_seed=j,\\n", "bootstrap_seed=b,\\n"),
    ("record's precision not checked", MK, r', coords=\"float64\", varied', ", varied"),
    ("the wrapper isn't demanded", MK, r'(\"boot_parts.py\", \"part_replica.py\"))}', "())}"),
    ("the control's result ignored", MK, "    bad += why is not None\\n", ""),
    ("the control compares nothing with the stored product", MK, "    if joint != want:\\n", "    if False:\\n"),
    ("the control ignores equal parts", MK, "any(x[0] == want[0] for x in parts) or parts[0][0] == parts[1][0]", "False"),
    ("the control ignores the true cross section", MK, "all(x[1] == want[1] for x in parts)", "True"),
    ("the stored product isn't hashed again", MK, "if sha(stored) == pin else", "if True else"),
    ("a failed job packs too", MK, r'if [ \"$c\" -eq 0 ]; then ', "if true; then "),
    ("the second pseudo-experiment is a tested one", MK, "(819200, 50)]", "(816000, 50)]"),
    ("the second group has 45", MK, "(819200, 50)]", "(819200, 45)]"),
    ("another study's rounding seeds", MK, "range(819901, 819921)", "range(819301, 819321)"),
    ("each line resamples itself", MK, '"--pseudo-seed": str(p), ', '"--pseudo-seed": str(a), '),
    ("rounding of the other pseudo-experiment", MK, '"--pseudo-seed", str(GROUPS[0][0]),', '"--pseudo-seed", str(GROUPS[1][0]),'),
    ("a seed range not looked at", MK, "if any(x <= b and a <= y for a, b in new):", "if False:"),
    ("rounding seeds not looked at", MK, 'for x in re.findall(r"\\d+", q)]', "for x in ()]"),
    ("only 64 lines run", MK, 'f"NTASK={LINES}; LANES=8\\n"', '"NTASK=64; LANES=8\\n"'),
    ("one program not copied", MK, 'NEW = "entry_parts.py boot_parts.py noatime139.py part_replica.py"', 'NEW = "entry_parts.py boot_parts.py noatime139.py"'),
    ("fetch ignores the control", MK, r"""&& grep -qx 'CONTROL passes' \"$PW/logs/job-$id.out\" """, ""),
    ("fetch ignores the check's count", MK, "f\"grep -qx 'PRODUCTS {N} of {N} pass'", "f\"grep -q 'PRODUCTS'"),
    ("fetch ignores the names", MK, r'f"[ \"$n\" -eq {N} ] && ', 'f"'),
    ("fetch ignores the archive's sum", MK, " && sha256sum -c --quiet --strict products.tar.sha256 )", " )"),
    ("fetch's names one too many", MK, "|100)|819200", "|10[01])|819200"),
    ("products into boot139's closed folder", MK, '"CLOSEDROOT=/home/agent/ibu-chi-data/parts139-closed\\n"', '"CLOSEDROOT=/home/agent/ibu-chi-data/boot139-closed\\n"'),
    ("unpacker's closed folder is boot139's", MK, r'"CLOSED = Path(\"/home/agent/ibu-chi-data/parts139-closed\")\n"', r'"CLOSED = Path(\"/home/agent/ibu-chi-data/boot139-closed\")\n"'),
    ("unpacker accepts 320", MK, "== len(out) == {N},", ">= {N} - 1,"),
]


R = "Remote.test_"
STAGES = [["Lines"], [R + "submit_job_fetch_and_unpack", R + "a_product_that_names_other_code_or_settings_fails", R + "the_control"],
          [R + "what_the_job_reports_when_something_is_wrong"], ["Launcher", R + "the_real_import_guard_accepts_the_added_programs", R + "each_refusal_comes_before_any_job",
           R + "a_changed_input_code_tag_or_cap_stops_before_any_job", R + "a_job_that_reads_back_wrong_is_cancelled", R + "a_job_that_sbatch_did_not_number_is_cancelled_by_name",
           R + "the_fetch_refuses_other_names"]]


def one(k, fault, base):
    name, f, old, new = fault
    d = base / f"f{k:02d}"
    shutil.copytree(REPO, d, symlinks=True)
    p = d / REL / f
    try:
        t = p.read_text()
        if t.count(old) != 1:
            return name, f"NO RESULT: the text is there {t.count(old)} times"
        p.write_text(t.replace(old, new))
        mk = d / REL / MK
        g = subprocess.run([sys.executable, "-B", str(mk)], capture_output=True, text=True, timeout=120)
        if g.returncode:
            return name, "noticed: the generator stops: " + (g.stderr.strip().splitlines() or ["?"])[-1][:110] if "Traceback" not in g.stderr else "NO RESULT: " + g.stderr[-200:]
        failed = []
        for stage in STAGES:                             # the quick tests first; the next ones only if nothing has failed
            r = subprocess.run([sys.executable, "-B", str(d / REL / "tests/test_parts139.py"), *stage], capture_output=True, text=True, timeout=400)
            end = r.stderr.strip().splitlines()[-1]
            failed = sorted(set(re.findall(r"(?m)^(?:FAIL|ERROR): (\w+)", r.stderr)))
            if end.startswith("FAILED") and failed:
                return name, f"noticed: {', '.join(failed)}"
            if not end.startswith("OK"):
                return name, "NO RESULT: " + end[:100]
        return name, "NOT NOTICED"
    except subprocess.TimeoutExpired:
        return name, "NO RESULT: time limit"
    finally:
        shutil.rmtree(d)


def main():
    base, jobs = Path(sys.argv[1]).resolve(), int(sys.argv[2]) if len(sys.argv) > 2 else 4
    k, n = map(int, sys.argv[3].split("/")) if len(sys.argv) > 3 else (0, 1)
    plain = ("nothing changed", MK, "import re\n", "import re\n")
    todo = [*([plain] if k == 0 else []), *FAULTS[k::n]]
    with ThreadPoolExecutor(jobs) as ex:
        got = list(ex.map(lambda a: one(a[0], a[1], base), enumerate(todo)))
    for name, what in got:
        print(f"{name}: {what}")
    faults = [w for (name, w) in got if name != plain[0]]
    good = sum(w.startswith("noticed") for w in faults)
    print(f"{good} of {len(faults)} faults noticed")
    return 0 if good == len(faults) and dict(got).get(plain[0], "NOT NOTICED") == "NOT NOTICED" else 1


if __name__ == "__main__":
    sys.exit(main())
