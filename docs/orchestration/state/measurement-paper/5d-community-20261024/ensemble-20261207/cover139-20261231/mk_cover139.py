#!/usr/bin/env python3
"""Write this package's files, or check them: reads.txt and, for each step, submit_remote.sh, fetch_remote.sh and the launcher. Login step and launcher are those of the 2D package
(../ibu2d-20261230) with the changes below, so every check that isn't named here stays. The fetch is this package's own (fetch_tail.sh): its archives go into a closed folder.

    python3 -B mk_cover139.py [--check]

C is the commit with the programs. As long as it is zero, no launcher is written."""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
sys.path.insert(0, str(HERE.parent / "ibu2d-20261230"))
import mk_ibu2d as MK2  # noqa: E402

E, NAME = MK2.E, "cover139-20261231"
C = "e83dc72779fd944484cfcdfaf15b52055afef78d"
MK2_SHA = "0dbb608bb081ec74803d40558b1ac09b7b27d25ddee84233bc85fa512cff6644"                                                  # mk_ibu2d.py: its scripts are the ones that review has read
CALIB, CALIB_SHA = E + "ll5d139-launch-20261223/inputs/calib-reads139.txt", "5c520f209d09ac643371de9f52879d6996a1e994edae4813f19aada8c41216d6"
WORLD, OWN, SHIFTED = "nd-unfolding/ensemble/ll5d139/world139.json", E + "ll5d139-own-20261227/own139.json", "nd-unfolding/ibu_cover139/shifted-muons.tsv"
# step: title, nodes, time limit, node-hours at most, KiB of scratch, files, most bytes of the archives, the 2D step whose scripts it takes
STEPS = {"trial": ("the trial: two pseudo-experiments of each tune", 1, "00:30:00", "0.5", 2097152, 250, 2 ** 26, "trial"),
         "main": ("the other 1,427 unfoldings", 2, "02:30:00", "5.0", 4194304, 600, 3 * 2 ** 30, "part1")}
TESTS = "ibu_cover139/test_ibu_cover139.py:20 ibu_cover139/test_run_cover139.py:15"
PROGRAMS = """2d-unfolding/cov2d/cov2d.py
2d-unfolding/cov2d/cov2d_receipt.py
2d-unfolding/uq/coverage_fixed_truth/score_coverage.py
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/cover139-20261231/reads.txt
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/cover139-20261231/sbatch_cover139.sh
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/inputs/manifest139.txt
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/inputs/weights139.json
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-own-20261227/own139.json
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/clip/clip_probe.py
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/clip/clip_probe2.py
docs/orchestration/state/next-preparation-20261009/d-id/did.py
docs/orchestration/state/s5c/contract.json
nd-unfolding/ensemble/ens_capture.py
nd-unfolding/ensemble/ens_ll5d_b.py
nd-unfolding/ensemble/ensemble_common.py
nd-unfolding/ensemble/ensemble_data.py
nd-unfolding/ensemble/fixval/ens_identity.py
nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py
nd-unfolding/ensemble/fixval/ens_ll5d_fix.py
nd-unfolding/ensemble/fixval/fixval_core.py
nd-unfolding/ensemble/ll5d139/bind139.py
nd-unfolding/ensemble/ll5d139/ens_ll5d_139.py
nd-unfolding/ensemble/ll5d139/offset_chance.py
nd-unfolding/ensemble/ll5d139/own139.py
nd-unfolding/ensemble/ll5d139/pins139.json
nd-unfolding/ensemble/ll5d139/read139.py
nd-unfolding/ensemble/ll5d139/table139.py
nd-unfolding/ensemble/ll5d139/world139.json
nd-unfolding/ess_e/ess_capture.py
nd-unfolding/evw5d/evw5d.py
nd-unfolding/fd_1b_c2.py
nd-unfolding/fd_1b_diag.py
nd-unfolding/fd_1b_inv.py
nd-unfolding/fd_1b_mc.py
nd-unfolding/fd_1b_null.py
nd-unfolding/fd_1b_score.py
nd-unfolding/fd_1b_tasks.py
nd-unfolding/fd_1b_toys.py
nd-unfolding/fd_f1_tasks.py
nd-unfolding/flux_universe.py
nd-unfolding/ibu1/config.json
nd-unfolding/ibu1/ibu1.py
nd-unfolding/ibu_cover139/ibu_cover139.py
nd-unfolding/ibu_cover139/ibu_cover139_read.py
nd-unfolding/ibu_cover139/run_cover139.py
nd-unfolding/ibu_cover139/shifted-muons.tsv
nd-unfolding/ibu_cover139/test_ibu_cover139.py
nd-unfolding/ibu_cover139/test_run_cover139.py
nd-unfolding/joint139/noatime139.py
nd-unfolding/ll5d.py
nd-unfolding/ll5d_b.py
nd-unfolding/ll5d_ctl.py
nd-unfolding/omnifold_nn_core.py
nd-unfolding/project_cov_nd.py
nd-unfolding/pv-ladder/pvl_lib.py
nd-unfolding/pv-ladder/readouts/h2_definition.json
nd-unfolding/ref_g1_139/config.json
nd-unfolding/ref_g1_139/ref_g1_139.py
nd-unfolding/ref_g1_139/ref_g1_139_read.py
nd-unfolding/s1_assemble.py
nd-unfolding/s5c_coverage.py
nd-unfolding/s5c_pseudo.py
nd-unfolding/s5c_samplesize.py
nd-unfolding/s5c_unfold.py
nd-unfolding/s5e_candidate.py
nd-unfolding/s5e_deform.py
nd-unfolding/s5e_trace.py
nd-unfolding/s5n_pseudo.py
nd-unfolding/s5p_nullexp.py
nd-unfolding/s5p_numerics.py
nd-unfolding/s5p_stage1_inspect.py
nd-unfolding/s5p_truths.py
nd-unfolding/s5p_universe.py
nd-unfolding/uq_math.py
nd-unfolding/writer_temp.py
nd-unfolding/xsec_nd.py
setup_salloc_env.sh""".split()                                   # what the programs opened in their tests, and what only a real run opens: the two lists of ll5d139-launch, the environment, this job

sha, change = MK2.sha, MK2.change


def reads() -> str:
    """Every file on NERSC's disks that the jobs open: OmniFold's list for the same variations, the map, the clipping files and the shifted-muon files."""
    raw = (ROOT / CALIB).read_text()
    if sha(raw) != CALIB_SHA:
        raise SystemExit("OmniFold's list of files isn't the one that this package was made from")
    rows = [tuple(x.split("  ", 1)) for x in raw.splitlines() if not x.startswith("#")]
    rows += [(v["sha256"], v["path"]) for v in json.loads((ROOT / WORLD).read_text())["clip_prep"].values()]
    m = json.loads((ROOT / OWN).read_text())["map"]
    rows.append((m["sha256"], m["path"]))
    for r in csv.DictReader((ROOT / SHIFTED).read_text().splitlines(), delimiter="\t"):
        rows += [(r["events_sha256"], r["events"]), (r["background_sha256"], r["background"])]
    return "".join(f"{h}  {p}\n" for h, p in rows)


def renamed(t: str, step: str) -> str:
    two = STEPS[step][7]
    t = t.replace("ibu2d-20261230", NAME).replace("mk_ibu2d.py", "mk_cover139.py").replace("Binned IBU in pT and p-parallel", "Coverage of binned IBU in five observables")
    t = t.replace(MK2.STEPS[two][0], STEPS[step][0])
    return re.sub(rf"(ibu2d)([-_]){two}\b", rf"cover139\g<2>{step}", t).replace("ibu2d-trial-", "cover139-trial-").replace("ibu2d-test.", "cover139-test.")


def submit(step: str) -> str:
    title, nodes, limit, hours, kib, files, _, two = STEPS[step]
    was = MK2.STEPS[two]
    t = MK2.submit(two)
    t = MK2.between(t, "done=$(compgen", "fenced\nsa=", {
        "trial": "NODE1=none\n",
        "main": 'NODE1=$(cat "$P"/cover139-trial-*/run/node-0.txt) && [[ $NODE1 =~ ^nid[0-9]{6}$ ]] || stop "the trial\'s node is unreadable: [$NODE1]"\n'
                'echo "the trial ran on $NODE1: this job must not"\n'}[step])      # the map of the missed events is pinned in own139.json: the program checks it
    listed = re.search(r'\nFILES="([^"]*)"\n', t)[1]
    two_nodes = nodes == 2
    t = change(t, (listed, "\n".join(PROGRAMS)), (f"\nC={MK2.C} ", f"\nC={C} "), ("\n# from OmniFold's step `rest` (../../unfold2d-20261226). In order", f"\n# from the 2D package's step `{two}`. In order"),
               (f"; ACC=m5425; TL={was[3]}; NODE_H={was[5]}\n", f"; ACC=m5425; TL={limit}; NODE_H={hours}\n"),
               ("NEED_KIB=2097152; NEED_INODES=250                  # 2 GiB, 250 files and folders: the clone with the repository's history (0.8 GB), small products, logs",
                f"NEED_KIB={kib}; NEED_INODES={files}                  # the clone with the repository's history (0.8 GB), the archives and the logs"),
               ("MCFS=/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226   # the map of the missed events\n", ""), ('met_ ibu2d_"', 'met_ ll5d139 ibu2d_ ibu5d_ cover139_"'),
               (re.search(r'\nINPUTS="[^"]*"\n', t)[0], f"\nREADS={E}{NAME}/reads.txt                     # every file that the job opens, with its sum\n"),
               (re.search(r"\nfor f in \$INPUTS; do .*\n", t)[0],
                '\nn=0; while read -r _ f; do [ -f "$f" ] && [ ! -L "$f" ] || stop "no input $f"; n=$((n + 1)); done < "$W/$READS"\n'
                f'echo "inputs there: $n"; [ "$n" -eq {reads().count(chr(10))} ] || stop "the list of inputs has $n files"\n'),
               (f"ibu_2d/test_ibu2.py:{MK2.N_TESTS} few_vars/test_fv_batch.py:10 one_program/test_paired_replica.py:8", TESTS),
               (f'ibu2d-20261230/sbatch_ibu2d.sh" "$W" "$C" "$OUT" {was[1]} {was[2]} {was[4]} "$MAP" "$MAPSUM")', f'{NAME}/sbatch_cover139.sh" "$W" "$C" "$OUT" {step} "$NODE1")'),
               *((("-C cpu -N 1 ", '-C cpu -N 2 --exclude="$NODE1" '), (r"\ NumNodes=1(-1)?\ ", r"\ NumNodes=2(-2)?\ "), ("is not one held regular CPU node", "is not one held regular job of two CPU nodes"),
                  ("one CPU node, 01:00:00", "two CPU nodes, 02:30:00")) if two_nodes else ()))
    return renamed(t, step)


def fetch(step: str) -> str:
    title, nodes, *_, most, _ = STEPS[step]
    parts = " ".join(f"part-{k}.tar" for k in range(nodes))
    head = f"""#!/bin/bash
# Coverage of binned IBU in five observables, {title}: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. Written by mk_cover139.py from fetch_tail.sh.
# stdout is one tar of the job's archives and nothing else, and only if the job is done; the launcher puts it into the closed folder. stderr is text for the public record: Slurm's record,
# the logs and every file's size. The logs name runs, times and sizes, never a value of a result.
MAX_BYTES={most}
"""
    return head + change((HERE / "fetch_tail.sh").read_text(), ("@STEP@", step), ("@PARTS@", parts))


def connect(step: str, sub: str, fet: str) -> str:
    two = STEPS[step][7]
    t = renamed(MK2.connect(two, MK2.submit(two), MK2.fetch(two)), step)
    for var, body in (("SL_SHA", sub), ("SF_SHA", fet)):
        t = change(t, (re.search(rf"\n{var}=[0-9a-f]{{64}}\n", t)[0], f"\n{var}={sha(body)}\n"))
    # the closed folder, as in REF-G1-139's launcher (../refg1units-20261224)
    return change(t, ("from OmniFold's launcher of the step rest; do not hand-edit. Its gates are unchanged.\n",
                      "from the 2D package's launcher; do not hand-edit. One gate more: the closed folder.\n# A fetch brings the results. So its s.out, a tar, goes only to CLOSEDROOT/fetch-<UTC>/, a closed folder that must be "
                      "there already, ours and\n# with mode 700. unpack_cover139.py unpacks it there. The rest of OUT is committed.\n"),
                  ("ONE CPU array job on m5425; fetch prints its logs. The\n", "ONE CPU array job on m5425; fetch brings its logs and results. The\n"),
                  ("OUTROOT=/Users/josephbailey/ibu-chi-data/ibu2d\n", "OUTROOT=/Users/josephbailey/ibu-chi-data/cover139\nCLOSEDROOT=/home/agent/ibu-chi-data/cover139-closed\n"),
                  ('SCRIPT=$SF; PIN=$SF_SHA; WALL=1200\n', 'SCRIPT=$SF; PIN=$SF_SHA; WALL=2400\n'), ("exec timeout -k 10 900 nice -n 19 bash -s fetch", "exec timeout -k 10 2100 nice -n 19 bash -s fetch"),
                  ('snapcheck "$SCRIPT" "$SNAP" "$PIN" || exit 3\n', """snapcheck "$SCRIPT" "$SNAP" "$PIN" || exit 3
if [ "$MODE" = fetch ]; then
  bad=$(safe_dir "$CLOSEDROOT") || { echo "REFUSED: the closed folder: $bad is not a plain directory of root or ours without group/other write"; exit 3; }
  st=$(pf_stat_mp "$CLOSEDROOT") && [ "$st" = "$ME 700" ] || { echo "REFUSED: the closed folder is owner and mode [$st], not $ME 700"; exit 3; }
fi
"""),
                  ('echo "OUT=$OUT"\n', """echo "OUT=$OUT"
SOUT=$OUT
if [ "$MODE" = fetch ]; then
  SOUT=$CLOSEDROOT/$MODE-$TS
  mkdir -m 0700 "$SOUT" || { echo "REFUSED: could not create $SOUT"; exit 3; }
  echo "s.out goes to $SOUT"
fi
"""), ('< "$script" > "$OUT/$x.out" 2> "$OUT/$x.err"', '< "$script" > "$SOUT/$x.out" 2> "$OUT/$x.err"'))


def files() -> dict:
    if sha(Path(MK2.__file__).read_bytes()) != MK2_SHA:
        raise SystemExit("mk_ibu2d.py isn't the one that this package was made from")
    out = {"reads.txt": reads()}
    for step in STEPS:
        s, f = submit(step), fetch(step)
        out |= {f"{step}/submit_remote.sh": s, f"{step}/fetch_remote.sh": f}
        if C != "0" * 40:
            out[f"{step}/connect_cover139_{step}.sh"] = connect(step, s, f)
    return out


def main(argv: list) -> int:
    if argv not in ([], ["--check"]):
        raise SystemExit("usage: mk_cover139.py [--check]")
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
