"""Faults put into this package on purpose; the tests must notice each one. Run it from the repository, with a scratch folder: faults_boot139.py DIR [JOBS [K/N]]
With K/N, only every N-th fault from the K-th on (0/N also runs the package without a fault).
The scripts' parts that shapes139-20261225 has too have their own faults there. Each fault here changes the generator or a program in a copy of the repository's working files, writes the package again and runs the tests without the class Generated, which would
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
MK, EN, UN = "mk_boot139.py", "entry139.py", "unpack139.py"
FAULTS = [
    ("inputs opened plainly in the runs", EN, "noatime139.install()\nimport", "import"),
    ("record's pseudo-experiment not checked", MK, 'pseudo_seed=int(opt(a, \\"--pseudo-seed\\")),', 'schema_=0,'),
    ("record's resampling seed not checked", MK, '" ' + ' ' * 32 + 'bootstrap_seed=s, ', '" ' + ' ' * 32),
    ("driver's other settings not checked", MK, 'eavail_ratio_sha256=None, permute_seed=None, no_background=False, prior_matches_truth=False)))', ')))'),
    ("s5e_candidate.py not demanded", MK, 'if \\"s5e_candidate.py\\" not in got:', 'if False:'),
    ("a tested pseudo-experiment", MK, "WAS, NOW = 700000, 819000", "WAS, NOW = 700000, 816000"),
    ("the seeds of 135 MeV", MK, 'vals["--bootstrap-seeds"] = f"{NOW + b}:{NOW + b + 4}"', 'vals["--bootstrap-seeds"] = f"{b}:{b + 4}"'),
    ("each line resamples itself", MK, 'vals["--bootstrap-seeds"] = f"{NOW + b}:{NOW + b + 4}"', 'vals["--bootstrap-seeds"] = f"{NOW + b}:{NOW + b + 4}"; vals["--pseudo-seed"] = str(NOW + b)'),
    ("a line does four", MK, 'vals["--bootstrap-seeds"] = f"{NOW + b}:{NOW + b + 4}"', 'vals["--bootstrap-seeds"] = f"{NOW + b}:{NOW + b + 3}"'),
    ("old entry program", MK, '"\\t".join([name, "entry139.py", *args])', '"\\t".join([name, "s5e_candidate.py", *args])'),
    ("only 16 lines run", MK, '"NTASK=20; LANES=8\\n"', '"NTASK=16; LANES=8\\n"'),
    ("one program not copied", MK, '"for f in entry139.py noatime139.py; do"', '"for f in entry139.py; do"'),
    ("a seed range not looked at", MK, "if int(x) <= last and first <= int(y or x):", "if False:"),
    ("fetch ignores the check's count", MK, "\"grep -qx 'PRODUCTS 100 of 100 pass'", "\"grep -q 'PRODUCTS'"),
    ("fetch ignores the job's verdict", MK, "&& grep -qE '^BOOT139 rc=[01] ' \\\"$PW/logs/job-$id.out\\\" ", ""),
    ("fetch ignores the names", MK, '"[ \\"$n\\" -eq 100 ] && ', '"'),
    ("fetch ignores the number of rows", MK, '"[ \\"$n\\" -eq 100 ] && [ \\"$(wc -l < \\"$PW/products.sha256\\")\\" -eq 100 ]', '"[ \\"$n\\" -ge 99 ]'),
    ("fetch's names one too many", MK, "|100)\\.npz", "|10[01])\\.npz"),
    ("products into shapes139's closed folder", MK, '"CLOSEDROOT=/home/agent/ibu-chi-data/boot139-closed\\n"', '"CLOSEDROOT=/home/agent/ibu-chi-data/shapes139-closed\\n"'),
    ("unpacker's closed folder is shapes139's", MK, '"CLOSED = Path(\\"/home/agent/ibu-chi-data/boot139-closed\\")\\n"', '"CLOSED = Path(\\"/home/agent/ibu-chi-data/shapes139-closed\\")\\n"'),
    ("unpacker accepts 99", MK, "len(set(out)) == len(out) == 100", "len(set(out)) == len(out) >= 99"),
]


R = "Remote.test_"
STAGES = [["Lines"], [R + "submit_job_fetch_and_unpack", R + "a_product_that_names_other_code_or_settings_fails"],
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
            r = subprocess.run([sys.executable, "-B", str(d / REL / "tests/test_boot139.py"), *stage], capture_output=True, text=True, timeout=400)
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
