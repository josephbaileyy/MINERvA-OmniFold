#!/usr/bin/env python3
"""Write the scripts of one step after the central value, or check them. They are this folder's submit_remote.sh and fetch_remote.sh, with the changes below.

    python3 -B mk_batch.py <step> [--check]

<step> is a key of STEPS; its folder beside this file gets submit_remote.sh and fetch_remote.sh. mk_launch.py makes the launcher once the commit is pinned."""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PK = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/"
MATCH = r"""done=$(compgen -G "$P/missmap-*/run/log/DONE") && [ "$(wc -l <<< "$done")" -eq 1 ] || stop "there isn't exactly one finished match of the missed events: [$done]"
MD=${done%/run/log/DONE}; MAP=$MCFS/${MD##*/}/miss_map.npz
MAPSUM=$(python3 -I -c 'import json, sys
r = json.load(open(sys.argv[1]))
print(r["sha256"]["miss_map.npz"] if r["passed"] is True else "not passed")' "$MD/run/report.json") || stop "the match's report"
[[ $MAPSUM =~ ^[0-9a-f]{64}$ ]] && grep -qxF "$MAPSUM  $MAP" "$MD/run/log/SHA256SUMS" || stop "the match's report and its list of sums don't name the same map: [$MAPSUM]"
[ -f "$MAP" ] && [ ! -L "$MAP" ] || stop "no map $MAP"
echo "map=$MAP sha256=$MAPSUM"
"""                                                               # as in ../missed-weights-20261226/runs/submit.tmpl
CENTRAL_PIN = "C=2225561d1a104fc87d1df1ce43916f54fe3c85d4 # the commit with these programs\n"      # the central value's: it runs without paired_replica.py
PIN = "16626bc44081ef1899048703a3f7b0190731d772"  # the commit with the programs of the steps below
PINS = {"first": "917b51ca62010cad1514e8cebc01a030dcc52a5b"}   # a step that has been submitted keeps the commit it ran from
THREADS = "  export TMPDIR=$TT OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1\n"
FLUX = """  python3 -I -B -c 'import sys; sys.path.insert(0, sys.argv[1]); import flux_universe; print("== flux_universe.py is there")' "$W/nd-unfolding" || exit 1
"""                                                               # only a flux variation imports it, and none of the tests runs one
ROOM = {"rep2000": 400}                                            # files and folders on scratch: eight per part and about 100 for the clone; 250 elsewhere
# step: title, selection, parts (nodes), time limit, last start of a run in s, node-hours at most, the step before it and that step's parts (0: the central value)
STEPS = {"first": ("one run of every class, and the five-variable check", "first", 1, "01:00:00", 1800, 1.0, "central", 0),
         "rest": ("all variations but the replicas of the run periods", "rest", 3, "03:30:00", 10800, 10.5, "first", 1),
         "periods": ("the replicas of the run periods", "periods", 1, "01:45:00", 4200, 1.75, "first", 1),
         "rep300": ("the replicas 2 to 300", "replicas:2-300", 4, "04:00:00", 12000, 16, "first", 1),
         "rep2000": ("the replicas 301 to 2,000", "replicas:301-2000", 20, "04:30:00", 13800, 90, "rep300", 4)}


def change(text, *edits):
    for old, new, count in edits:
        if text.count(old) != count:
            raise SystemExit(f"{old!r} is there {text.count(old)} times, not {count}")
        text = text.replace(old, new)
    return text


def scripts(step):
    title, select, parts, limit, last, hours, before, n_before = STEPS[step]
    tasks = "0" if parts == 1 else f"0-{parts - 1}"
    done = (f'before=$(compgen -G "$P/fv2d-{before}-*/run/log/DONE{"-*" if n_before else ""}" | wc -l)\n'
            f'[ "$before" -eq {n_before or 1} ] || stop "the step before this one, {before}, has $before parts done, not {n_before or 1}"\n')
    submit = change((HERE / "submit_remote.sh").read_text(),
                    ("# The run in pT and p-parallel, first step: the login step", f"# The run in pT and p-parallel, {title}: the login step", 1),
                    ("Derived from prior-norm-20261223/launch.", "Written by mk_batch.py.", 1),
                    (CENTRAL_PIN, f"C={PINS.get(step, PIN)} # the commit with these programs\n", 1),
                    ("ONE held job (fv2d_central,\n# one CPU node, 0:30)", f"ONE held array job (fv2d_{step},\n# {parts} CPU node(s), {limit})", 1),
                    ("J=fv2d_central; ACC=m5425; TL=00:30:00; NODE_H=0.5\n", f"J=fv2d_{step}; ACC=m5425; TL={limit}; NODE_H={hours}\n", 1),
                    ("NEED_INODES=250                  # 2 GiB, 250 files", f"NEED_INODES={ROOM.get(step, 250)}                  # 2 GiB, {ROOM.get(step, 250)} files", 1),
                    ("the weights: 0.13 GB", "the weights: 0.13 GB per run", 1),
                    ('array=- -"           # the task list, for cov2d\'s guard: "-" is a job without an array', f'array={tasks} -"           # the task list, for cov2d\'s guard', 1),
                    ("   # the weights: 0.13 GB per run\n", "   # the weights: 0.13 GB per run\nMCFS=/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226   # the map of the missed events\n", 1),
                    ("fv2d-central-*/run/log", f"fv2d-{step}-*/run/log/part-*", 1),
                    ("PW=$P/fv2d-central-", f"PW=$P/fv2d-{step}-", 1),
                    ("met_ fv2d_\"", f"met_ fv2d_{step}\"", 1),
                    (PK + "sbatch_central.sh\n", "nd-unfolding/flux_universe.py\n" + "".join(f"nd-unfolding/one_program/{x}.py\n" for x in ("paired_replica", "check_paired_events", "test_paired_replica"))
                     + f"nd-unfolding/few_vars/fv_batch.py\n{PK}runs.tsv\n{PK}sbatch_batch.sh\nnd-unfolding/few_vars/test_fv_batch.py\n", 1),
                    ("\nfenced\nsa=$(sacct", f"\n{done}{MATCH}fenced\nsa=$(sacct", 1),
                    ('"$PW/tmp" "$OUT" ||', '"$PW/tmp" "$OUT" "$OUT/log" ||', 1),
                    (THREADS, THREADS + FLUX, 1),
                    ("for t in few_vars/test_fv_member.py:17; do", "for t in few_vars/test_fv_member.py:18 few_vars/test_fv_batch.py:10 one_program/test_paired_replica.py:8; do", 1),
                    ("--hold -A", f"--hold --array={tasks} -A", 1),
                    ("job-%j.out", "job-%a.out", 1), ("job-%j.err", "job-%a.err", 1),
                    (PK + 'sbatch_central.sh" "$W" "$C" "$OUT" "$STORE")', PK + f'sbatch_batch.sh" "$W" "$C" "$OUT" "$STORE" {select} {parts} {last} "$MAP" "$MAPSUM")', 1),
                    ('[[ $kv != *" ArrayJobId="* ]]', f'[[ $kv == *" ArrayTaskId={tasks} "* ]]', 1),
                    ("is not one held regular CPU node", f"is not a held array 0-{parts - 1} of single regular CPU nodes", 1))
    ks = "0" if parts == 1 else "{" + ",".join(map(str, range(parts))) + "}"
    fetch = change((HERE / "fetch_remote.sh").read_text(),
                   ("# The run in pT and p-parallel, first step: the read-only fetch", f"# The run in pT and p-parallel, {title}: the read-only fetch", 1),
                   ("if the job wrote DONE, the products, records and side files (all small) as base64", "each part's table and the archive of its small files (records, products, logs) as base64", 1),
                   ("fv2d-central-", f"fv2d-{step}-", 1),
                   ('logs/job-"$id".out logs/job-"$id".err run/log/{STOP,DONE,env.log,copy.log,{five,two,again,seed45}.{log,time},equal.log,SHA256SUMS}',
                    f"logs/job-{ks}.{{out,err}} run/log/{{STOP,DONE}}-{ks} run/log/part-{ks}/{{env.log,SHA256SUMS}}", 1))
    a, b = fetch.index('if [ -f "$PW/run/log/DONE" ]'), fetch.index('echo "== SIZES"')
    fetch = fetch[:a] + f'for f in run/part-{ks}.{{tsv,tar}}; do send "$f" base64; done   # a part that failed is wanted, too\n' + fetch[b:]
    return {"submit_remote.sh": submit, "fetch_remote.sh": fetch}


def main(argv):
    if len(argv) not in (1, 2) or argv[0] not in STEPS or argv[1:] not in ([], ["--check"]):
        raise SystemExit(f"usage: mk_batch.py {'|'.join(STEPS)} [--check]")
    folder, rc = HERE / argv[0], 0
    for name, text in scripts(argv[0]).items():
        p = folder / name
        if argv[1:]:
            same = p.is_file() and p.read_text() == text
            rc |= not same
            print("OK" if same else "DIFFERS", f"{argv[0]}/{name}", hashlib.sha256(text.encode()).hexdigest())
        else:
            folder.mkdir(exist_ok=True)
            p.write_text(text)
            p.chmod(0o755)
            print("wrote", f"{argv[0]}/{name}", hashlib.sha256(text.encode()).hexdigest())
    return int(rc)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
