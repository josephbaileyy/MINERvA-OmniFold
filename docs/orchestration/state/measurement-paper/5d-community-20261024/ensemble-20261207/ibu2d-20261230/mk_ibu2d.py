#!/usr/bin/env python3
"""Write this package's files, or check them: variations.tsv and, for each step, submit_remote.sh, fetch_remote.sh and the launcher. The scripts are those of OmniFold's
step ``rest`` (../unfold2d-20261226/rest) with the changes below, so every check of the login step stays.

    python3 -B mk_ibu2d.py [--check]

C is the commit with the programs. As long as it is zero, no launcher is written."""
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OF = HERE.parent / "unfold2d-20261226"
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
C = "8f5de4d7d793b08f37f49f243fa88809c50e6624"
REST = {"submit_remote.sh": "0168ee160cd4fed4f44369dbae7efdfe8d2f402adf5a6ae76ab0f36cc5b204a5", "fetch_remote.sh": "d605cf09e01e2b8c422d53b94b11a8e2ac3afaf70e97512277faee8d82c6b0dc", "connect_fv2d_rest.sh": "2d659e95930c89c68fcde3cd03d3405739490cdb22b2f5d9d1db5dffcf4e0495"}
RUNS_SHA = "7ec169b840857efc9f2a70a12dfe90f878bd7a0f515a9c64c3c42b202fade1e5"
LEFT_OUT = ("five-check", "period-replica", "replica")            # the check in five variables; the 30 replicas of the run periods; the pattern, which ibu2.py reads itself
# step: title, selection, replicas, time limit, last start of a variation in s, node-hours at most, the step before it
STEPS = {"trial": ("the trial: one variation of each kind, the central value and three replicas", "first", "1-3", "00:30:00", 900, 0.5, None),
         "part1": ("part 1: all other variations and replicas", "rest", "4-2000", "01:00:00", 2400, 1.0, "trial")}
N_TESTS = 12


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def source(path, want):
    text = path.read_text()
    if sha(text) != want:
        raise SystemExit(f"{path} is not the file that this package was made from: {sha(text)}")
    return text


def change(text, *edits):
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"{old!r} is there {text.count(old)} times, not once")
        text = text.replace(old, new)
    return text


def between(text, a, b, new):
    i = text.index(a)
    return text[:i] + new + text[text.index(b, i):]


def variations():
    lines = source(OF / "runs.tsv", RUNS_SHA).splitlines(keepends=True)
    kind = lines[0].rstrip("\n").split("\t").index("class")
    return lines[0] + "".join(x for x in lines[1:] if x.split("\t")[kind] not in LEFT_OUT)


def submit(step):
    title, select, numbers, limit, last, hours, before = STEPS[step]
    t = source(OF / "rest/submit_remote.sh", REST["submit_remote.sh"])
    t = between(t, "# The run in pT and p-parallel", "P=/pscratch", f"""# Binned IBU in pT and p-parallel, {title}: the login step, sent on stdin as `bash -s submit`. Written by mk_ibu2d.py
# from OmniFold's step `rest` (../../unfold2d-20261226). In order: the queue against the fence, cov2d's jobs, the m5425 balance and the scratch room, all before the first
# write; one new folder on scratch, nothing in the project space; one sparse clone at the merge commit, checked; the inputs' sizes (nothing opens them here); the job's Python
# and the tests of its programs; ONE held job (ibu2d_{step}, one CPU node, {limit}), read back, then released. Any failure from sbatch on cancels that job, by name
# if sbatch gave no number. Only the tests' own folder in memory is deleted.
""")
    i, j = t.index("before=$(compgen"), t.index("done=$(compgen")
    need = "" if before is None else (f'before=$(compgen -G "$P/ibu2d-{before}-*/run/log/DONE-0" | wc -l)\n[ "$before" -eq 1 ] || stop "the step before this one, {before}, is done $before times, not once"\n')
    t = t[:i] + need + t[j:]
    t = re.sub(r"\nC=[0-9a-f]{40} ", f"\nC={C} ", t)
    t = change(t, ("J=fv2d_rest; ACC=m5425; TL=03:30:00; NODE_H=10.5\n", f"J=ibu2d_{step}; ACC=m5425; TL={limit}; NODE_H={hours}\n"),
               ("CFS=/global/cfs/cdirs/m3246/josephrb/unfold2d-20261226   # the weights: 0.13 GB per run\n", ""),
               ('met_ fv2d_rest"', 'met_ ibu2d_"'),
               ("PW=$P/fv2d-rest-$(date -u +%Y%m%dT%H%M%SZ); W=$PW/code; OUT=$PW/run; STORE=$CFS/${PW##*/}", f"PW=$P/ibu2d-{step}-$(date -u +%Y%m%dT%H%M%SZ); W=$PW/code; OUT=$PW/run"),
               ('"$P/fv2d-rest-*/run/log/part-*"', f'"$P/ibu2d-{step}-*/run/log/part-*"'),
               ('[ -d "$CFS" ] || mkdir "$CFS" || stop "could not make $CFS"\nmkdir "$STORE" || stop "could not make $STORE"\n', ""),
               (E + "unfold2d-20261226/sbatch_batch.sh\nnd-unfolding/few_vars/test_fv_batch.py\nnd-unfolding/few_vars/test_fv_member.py\"\n",
                f"{E}ibu2d-20261230/sbatch_ibu2d.sh\n{E}ibu2d-20261230/variations.tsv\ndocs/orchestration/state/next-preparation-20261009/d-id/did.py\n"
                "nd-unfolding/ibu_2d/ibu2.py\nnd-unfolding/ibu_2d/test_ibu2.py\nnd-unfolding/few_vars/test_fv_batch.py\"\n"),
               ("for t in few_vars/test_fv_member.py:18 few_vars/", f"for t in ibu_2d/test_ibu2.py:{N_TESTS} few_vars/"),
               ("--array=0-2 ", "--array=0 "), (E + "unfold2d-20261226/sbatch_batch.sh\" \"$W\" \"$C\" \"$OUT\" \"$STORE\" rest 3 10800 ", f'{E}ibu2d-20261230/sbatch_ibu2d.sh" "$W" "$C" "$OUT" {select} {numbers} {last} '),
               ('" ArrayTaskId=0-2 "', '" ArrayTaskId=0 "'), ("is not a held array 0-2 of single regular CPU nodes", "is not one held regular CPU node"),
               ("$TL array=0-2 -", "$TL array=0 -"), (" STORE=$STORE", ""))
    return t.replace("fv2d-test.", "ibu2d-test.")


def fetch(step):
    title, _, numbers = STEPS[step][:3]
    t = source(OF / "rest/fetch_remote.sh", REST["fetch_remote.sh"])
    t = between(t, "# The run in pT", "P=/pscratch", f"""# Binned IBU in pT and p-parallel, {title}: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. Written by
# mk_ibu2d.py. It prints sacct, the job's logs, every file's size, and the tables and archives as base64, for unpack_ibu2d.py at home. It opens no result.
""")
    return change(t, ("^fv2d-rest-", f"^ibu2d-{step}-"),
                  ("logs/job-{0,1,2}.{out,err} run/log/{STOP,DONE}-{0,1,2} run/log/part-{0,1,2}/{env.log,SHA256SUMS}", "logs/job-0.{out,err} run/log/{STOP,DONE}-0 run/log/part-0/{env.log,SHA256SUMS,memory.txt}"),
                  ("run/part-{0,1,2}.{tsv,tar}", f"run/part-0.{{tsv,tar}} run/results.tar run/part-replicas-{numbers}.{{tsv,tar}}"))


def connect(step, sub, fet):
    t = source(OF / "rest/connect_fv2d_rest.sh", REST["connect_fv2d_rest.sh"])
    t = change(t, ("The run in pT and p-parallel at 139.57 MeV, all variations but the replicas of the run periods", f"Binned IBU in pT and p-parallel at 139.57 MeV, {STEPS[step][0]}"),
               ("(unfold2d-20261226)", "(ibu2d-20261230)"), ("by mk_launch.py from small139-20261222's launcher; do not hand-edit. One gate more: the hub's NERSC-STOP file.",
                                                          "by mk_ibu2d.py from OmniFold's launcher of the step rest; do not hand-edit. Its gates are unchanged."),
               ("/ens-build-data/fv2d\n", "/ibu-chi-data/ibu2d\n"))
    for var, body in (("SL_SHA", sub), ("SF_SHA", fet)):
        t = change(t, (re.search(rf"\n{var}=[0-9a-f]{{64}}\n", t)[0], f"\n{var}={sha(body)}\n"))
    return t.replace("connect_fv2d_rest", f"connect_ibu2d_{step}").replace("fv2d-rest", f"ibu2d-{step}")


def files():
    out = {"variations.tsv": variations()}
    for step in STEPS:
        s, f = submit(step), fetch(step)
        out |= {f"{step}/submit_remote.sh": s, f"{step}/fetch_remote.sh": f}
        if C != "0" * 40:
            out[f"{step}/connect_ibu2d_{step}.sh"] = connect(step, s, f)
    return out


def main(argv):
    if argv not in ([], ["--check"]):
        raise SystemExit("usage: mk_ibu2d.py [--check]")
    rc = 0
    for name, text in files().items():
        p = HERE / name
        if argv:
            same = p.is_file() and p.read_text() == text
            rc |= not same
        else:
            p.parent.mkdir(exist_ok=True)
            p.write_text(text)
            p.chmod(0o755 if name.endswith(".sh") else 0o644)
        print("wrote" if not argv else "OK" if same else "DIFFERS", name, sha(text))
    return int(rc)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
