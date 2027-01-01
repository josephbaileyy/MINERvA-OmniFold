#!/usr/bin/env python3
"""Write the split job's list of runs, and the two scripts and the launcher that make its task 3 again, or check them.

    python3 -B mk_split.py --repo <a clone with main> [--check]

The job: 200 replicas in which only the data vary, 200 in which only the simulated sample varies, and 100 runs with only the shift of the coordinates, in all five variables. On 31 December 2026 tasks 0 to 2 ended well; task 3 stopped
before any calculation (README.md). What this file writes now submits and fetches task 3 alone: the same quarter of the same list, with the same programs but for sbatch_split.sh's check of the job's name. submit_remote.sh and
fetch_remote.sh are the ones that ../mk_batch.py makes for an array step, with the changes below; the launcher is ../mk_launch.py's. split.tsv takes its rows from
../runs.tsv: version 2's replica 1, which must come out bit for bit on every node before anything else starts there, and the replicas' pattern, once for each kind of run."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import mk_batch as MB  # noqa: E402
import mk_launch as MK  # noqa: E402

PIN = "c59f80760e173e993a60a0b4269f9c81470c9c63"  # the commit with the programs of this job: those of 5511c28c, but for sbatch_split.sh
STEP, PARTS, LAST = "split", 4, 12900             # name, parts of the list, last start of a run in s after the job's start
ONLY, FIRST = 3, "fv2d-split-20261231T193403Z"    # the one part that runs, and the folder of the job whose parts 0 to 2 are done
SELECT = "streams:1-200"
# as in mk_batch.STEPS; nothing has to run before this job, so the last two are cut out again below
MB.STEPS[STEP] = ("and beside it a job in five variables with the data, the simulation and the shift varied separately, its task 3 again", SELECT, PARTS, "04:00:00", LAST, 4, "central", 0)
# name: --pairs, varied streams, shift, last b. The background template comes from the simulated sample.
KINDS = {"data_b{B}_j-": ("{B}:-", ["data"], "none", 200), "simulation_b{B}_j-": ("{B}:-", ["simulation", "background"], "none", 200), "shift_b-_j{J}": ("-:{J}", [], "{J}", 100)}
CHECK, CHECK_WEIGHTS = "five_b1_j101", "ensemble-arraysa-setA139-20261222T091021Z/main/task-0/data_b1_j101/product/ensemble-columns/data_b1_j101.w.npz"


def runs():
    lines = (HERE.parent / "runs.tsv").read_text().splitlines()
    cols, rows = lines[0].split("\t"), [x.split("\t") for x in lines[1:]]
    check, pattern = rows[0], rows[-1]
    if check[0] != CHECK or pattern[0] != "data_b{B}_j{J}" or json.loads(check[cols.index("known")])["weights"] is not True:
        raise SystemExit("../runs.tsv has other first and last rows")
    if json.loads(check[cols.index("released")])[0] != MB_PS + CHECK_WEIGHTS or check[cols.index("argv")].replace("1:101", "{B}:{J}") != pattern[cols.index("argv")]:
        raise SystemExit("the check isn't the pattern's replica 1")
    i = {n: cols.index(n) for n in ("run", "class", "first", "variables", "argv")}
    out = [[*check, "null"]]
    for name, (pairs, streams, shift, last) in KINDS.items():
        r = list(pattern)
        r[i["run"]], r[i["class"]], r[i["first"]], r[i["variables"]] = name, name.split("_")[0] + "-only", "0", check[i["variables"]]
        r[i["argv"]] = MB.change(r[i["argv"]], ("--pairs={B}:{J}", f"--pairs={pairs}", 1))
        out.append([*r, json.dumps({"streams": streams, "shift": shift, "to": last})])
    return "\t".join([*cols, "vary"]) + "\n" + "".join("\t".join(r) + "\n" for r in out)


MB_PS = "/pscratch/sd/j/josephrb/"
OLD = """old=$(compgen -G "$P/fv2d-split-*/run/log/part-*") && stop "this test's job has already started: $old"
"""
AGAIN = f"""FIRST=$P/{FIRST}/run   # the job whose parts 0 to 2 are done; its task {ONLY} has to have stopped before its first calculation
[ -f "$FIRST/log/STOP-{ONLY}" ] && [ ! -e "$FIRST/log/part-{ONLY}/env.log" ] && [ ! -e "$FIRST/check-{ONLY}" ] && [ ! -e "$FIRST/part-{ONLY}.tsv" ] || stop "task {ONLY} of $FIRST is not as it was on 31 December 2026"
old=$(compgen -G "$P/fv2d-split-*/run/log/part-*" | grep -vF "$FIRST/") && stop "task {ONLY} has already been repeated: $old"
"""
FEW, ONE = "nd-unfolding/few_vars/", "nd-unfolding/one_program/"


def cut(text, start, end):
    """Removes everything from the one place of ``start`` up to the next ``end``."""
    if text.count(start) != 1:
        raise SystemExit(f"{start!r} is there {text.count(start)} times, not once")
    a = text.index(start)
    return text[:a] + text[text.index(end, a):]


def scripts():
    s = MB.scripts(STEP)
    submit = MB.change(s["submit_remote.sh"],
                       ("Written by mk_batch.py.", "Written by mk_split.py.", 1),
                       (f"C={MB.PIN} ", f"C={PIN} ", 1),
                       ("; one new folder on scratch\n# and one in the project space, for the weights; one sparse\n", "; one new folder on scratch; one sparse\n", 1),
                       ("; STORE=$CFS/${PW##*/}\n", "\n", 1), (" STORE=$STORE\"", '"', 1),
                       (f"{MB.PK}runs.tsv\n{MB.PK}sbatch_batch.sh\n", f"{MB.PK}split/split.tsv\n{MB.PK}split/sbatch_split.sh\n", 1),
                       (f"{ONE}check_paired_events.py\n{ONE}test_paired_replica.py\n", f"{ONE}part_replica.py\n{ONE}test_part_replica.py\n", 1),
                       (f"{FEW}test_fv_batch.py\n", f"{FEW}test_fv_batch.py\n{FEW}test_fv_five.py\n{FEW}test_fv_split.py\n", 1),
                       ("one_program/test_paired_replica.py:8; do", "one_program/test_part_replica.py:5 few_vars/test_fv_split.py:9; do", 1),
                       ('data_b-_j-.w.npz"\n', f'data_b-_j-.w.npz $P/{CHECK_WEIGHTS}"\n', 1),
                       (f'{MB.PK}sbatch_batch.sh" "$W" "$C" "$OUT" "$STORE" {SELECT} {PARTS} {LAST} "$MAP" "$MAPSUM")', f'{MB.PK}split/sbatch_split.sh" "$W" "$C" "$OUT" {SELECT} {PARTS} {LAST})', 1),
                       (f"# {PARTS} CPU node(s), 04:00:00)", f"# task {ONLY} of 0-{PARTS - 1} alone, one CPU node, 04:00:00)", 1),
                       (f"--hold --array=0-{PARTS - 1} -A", f"--hold --array={ONLY} -A", 1),
                       (f'*" ArrayTaskId=0-{PARTS - 1} "*', f'*" ArrayTaskId={ONLY} "*', 1),
                       (f"is not a held array 0-{PARTS - 1} of single regular CPU nodes", f"is not task {ONLY} alone, held, on one regular CPU node", 1),
                       (f'array=0-{PARTS - 1} -"', f'array={ONLY} -"', 1),
                       (OLD, AGAIN, 1))
    submit = cut(submit, "\nCFS=", "\nMAX_KIB=")
    submit = cut(submit, '[ -d "$CFS" ] ||', "export SCRATCH=")
    submit = cut(submit, "before=$(compgen", "fenced\nsa=$(sacct")
    ks = "{" + ",".join(map(str, range(PARTS))) + "}"
    fetch = MB.change(s["fetch_remote.sh"], (f"run/log/part-{ks}/{{env.log,SHA256SUMS}}", f"run/log/part-{ks}/{{env.log,SHA256SUMS}} run/check-{ks}/part-0.tsv", 1), (ks, str(ONLY), 5))
    for w in ("$STORE", "$CFS", "$MAP", "MCFS"):
        if w in submit:
            raise SystemExit(f"{w} is still in the login script")
    return {"split.tsv": runs(), "submit_remote.sh": submit, "fetch_remote.sh": fetch}


def files(repo):
    out = {k: v.encode() for k, v in scripts().items()}
    if PIN != "0" * 40:
        out["connect_fv2d_split.sh"] = MK.launcher(STEP, MK.small139(repo, PIN), out["submit_remote.sh"], out["fetch_remote.sh"])
    return out


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_split.py --repo <clone> [--check]")
    bad = 0
    for name, body in files(argv[1]).items():
        p = HERE / name
        if argv[2:]:
            same = p.is_file() and p.read_bytes() == body
            bad += not same
        else:
            p.write_bytes(body)
            if name.endswith(".sh"):
                p.chmod(0o755)
        print("wrote" if not argv[2:] else "OK" if same else "DIFFERS", name, hashlib.sha256(body).hexdigest())
    if PIN == "0" * 40:
        print("no launcher: the commit with the programs isn't pinned yet")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
