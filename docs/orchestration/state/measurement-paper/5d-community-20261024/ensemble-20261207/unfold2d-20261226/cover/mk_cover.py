#!/usr/bin/env python3
"""Write the scripts and launchers of the coverage test in pT and p-parallel, or check them.

    python3 -B mk_cover.py --repo <a clone with main> [--check]

Three steps, each in its own folder here with submit_remote.sh, fetch_remote.sh and a launcher: clip (the clipping draws), first (eight runs on one node), main (all 1,206 on ten nodes).
The login scripts are the ones that ../mk_batch.py makes for an array step, with the changes below; the launchers are ../mk_launch.py's."""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import mk_batch as MB  # noqa: E402
import mk_launch as MK  # noqa: E402

PIN = "e1db2dcd34d8d8a1a13daa005ae87ce4657f337f"  # the commit with the programs of these jobs
P = "/pscratch/sd/j/josephrb/"
PK = MB.PK + "cover/"
E5 = "docs/orchestration/state/measurement-paper/5d-community-20261024/"
E, ND = E5 + "ensemble-20261207/", "nd-unfolding/"
MAP = "/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/missmap-20261227T011354Z/miss_map.npz"
REFERENCE = "ll5d139-main-20261226T094923Z/main/task-56/ll5d_g18_toy_all_4821000/ll5d_g18_toy_all_4821000.npz"   # first makes this five-variable product again
STOPPED = "fv2d-coverfirst-20270101T093951Z"   # job 64309774 stopped itself and is repaired (README.md): this one folder doesn't keep first from starting again, and is never fetched as the new run
# step: title, nodes, time limit, last start of a run in s, node-hours at most, the sbatch script and its arguments after <clone> <commit> <run folder>, the programs' tests, files on scratch
STEPS = {"clip": ("the coverage test, the draws for the clipping", 1, "01:00:00", 0, 1, "sbatch_clip.sh", "9000 120", ("test_pseudo_clip.py:9",), 250),
         "first": ("the coverage test, eight runs on one node", 1, "01:00:00", 600, 1, "sbatch_unfold.sh", "first 1 600", ("test_pseudo_2d.py:23", "test_pseudo_batch.py:16"), 250),
         "main": ("the coverage test, all 1,206 unfoldings", 10, "04:45:00", 15300, 47.5, "sbatch_unfold.sh", "main 10 15300", ("test_pseudo_2d.py:23", "test_pseudo_batch.py:16"), 300)}
for _s, (_t, _n, _tl, _last, _h, *_x) in STEPS.items():             # as in mk_batch.STEPS; the step before is written below
    MB.STEPS["cover" + _s] = (_t, "-", _n, _tl, _last, _h, "central", 0)
    MB.ROOM["cover" + _s] = _x[-1]
SHARED = """setup_salloc_env.sh
2d-unfolding/unfold_2d_omnifold_unbinned.py 2d-unfolding/cov2d/cov2d.py 2d-unfolding/cov2d/cov2d_receipt.py 2d-unfolding/uq/coverage_fixed_truth/score_coverage.py
{5}fd/receipts-cov2d/clip/clip_probe.py {5}fd/receipts-cov2d/clip/clip_probe2.py
{E}ll5d139-own-20261227/own139.json {E}inputs2d-20261226/products.tsv {E}ll5d139-launch-20261223/inputs/weights139.json {E}ll5d139-launch-20261223/inputs/manifest139.txt {E}ll5d139-launch-20261223/inputs/inputs139.json
{n}ensemble/ens_capture.py {n}ensemble/ens_ll5d_b.py {n}ensemble/ensemble_common.py {n}ensemble/ensemble_data.py
{n}ensemble/fixval/ens_identity.py {n}ensemble/fixval/ens_ll5d_cbind.py {n}ensemble/fixval/ens_ll5d_fix.py {n}ensemble/fixval/fixval_core.py
{n}ensemble/ll5d139/bind139.py {n}ensemble/ll5d139/ens_ll5d_139.py {n}ensemble/ll5d139/own139.py {n}ensemble/ll5d139/table139.py {n}ensemble/ll5d139/pins139.json {n}ensemble/ll5d139/world139.json
{n}ess_e/ess_capture.py {n}evw5d/evw5d.py {n}fd_1b_c2.py {n}fd_1b_diag.py {n}fd_1b_inv.py {n}fd_1b_mc.py {n}fd_1b_null.py {n}fd_1b_score.py {n}fd_1b_tasks.py {n}fd_1b_toys.py {n}fd_f1_tasks.py
{n}flux_universe.py {n}ll5d.py {n}ll5d_b.py {n}ll5d_ctl.py {n}omnifold_nn_core.py {n}s1_assemble.py {n}s5c_pseudo.py {n}s5c_unfold.py {n}s5e_candidate.py {n}s5e_deform.py {n}s5e_trace.py {n}s5n_pseudo.py
{n}s5p_nullexp.py {n}s5p_numerics.py {n}s5p_stage1_inspect.py {n}s5p_truths.py {n}s5p_universe.py {n}writer_temp.py {n}xsec_nd.py
{n}pv-ladder/pvl_lib.py {n}pv-ladder/pvl_unfold.py {n}pv-ladder/readouts/h2_definition.json
{n}one_program/chosen_variables.py {n}one_program/generator_ratio.py {n}one_program/paired_replica.py {n}one_program/part_replica.py
{n}few_vars/fv_member.py {n}few_vars/pseudo_2d.py {n}few_vars/pseudo_batch.py"""
UNFOLD = "{n}few_vars/test_pseudo_2d.py {n}few_vars/test_pseudo_batch.py"
CLIP = """{n}few_vars/pseudo_clip.py {n}few_vars/pseudo_read.py {n}few_vars/pseudo_readout.py {n}few_vars/test_pseudo_clip.py
{E}unfold2d-20261226/covariance/cov_2d.py {E}unfold2d-20261226/runs.tsv
{n}build_cresp.py {n}fd_ct_5b_audit.py {n}fd_ct_period_inputs.py {n}fd_ct_periods.py {n}fd_ct_readers.py {n}fd_f0_regrade.py {n}v2_cresp.py {n}v2_own_weights.py {n}v2_run_periods.py {n}v2_s1_assemble.py
{n}v2_union_cells.py"""


def files_of(step):
    text = "\n".join((SHARED, CLIP if step == "clip" else UNFOLD)).replace("{5}", E5).replace("{E}", E).replace("{n}", ND)
    return [*text.split(), PK + STEPS[step][5]]


def inputs_of(step):
    w = [P + x for x in ("eav139-b1-run2/out/of_inputs_5d_v2.npz", "eav139-u1a/lane4/out/bkg/bkg_dump.npz", "ensemble-stage-20261208/inputs/sorted_NuEConstraint_FHC_RHC_IMD.txt",
                         "ensemble-stage-20261208/inputs/flux_universes.npz")]
    clip = [P + f"ll5d139-gate-{t}-20261223T{h}Z/step/gate-{t}/gate-{t}.clipprep.npz" for t, h in (("g18", "160519"), ("ar23", "160809"))]
    return [*w, MAP, *(clip if step != "clip" else []), *([P + REFERENCE] if step == "first" else [])]


def between(text, start, end, new):
    """Replaces what stands between the one ``start`` and the next ``end``."""
    if text.count(start) != 1:
        raise SystemExit(f"{start!r} is there {text.count(start)} times, not once")
    a = text.index(start) + len(start)
    return text[:a] + new + text[text.index(end, a):]


def scripts(step):
    title, parts, limit, last, hours, job, argv, tests, room = STEPS[step]
    s = MB.scripts("cover" + step)
    t = MB.change(s["submit_remote.sh"],
                  ("Written by mk_batch.py.", "Written by cover/mk_cover.py.", 1),
                  (f"C={MB.PIN} ", f"C={PIN} ", 1),
                  ("; one new folder on scratch\n# and one in the project space, for the weights; one sparse\n", "; one new folder on scratch; one sparse\n", 1),
                  ("; STORE=$CFS/${PW##*/}\n", "\n", 1), (" STORE=$STORE\"", '"', 1),
                  (f'{MB.PK}sbatch_batch.sh" "$W" "$C" "$OUT" "$STORE" - {parts} {last} "$MAP" "$MAPSUM")', f'{PK}{job}" "$W" "$C" "$OUT" {argv})', 1))
    t = between(t, '\nFILES="', '"\n', "\n".join(files_of(step)))
    t = between(t, '\nINPUTS="', '"\n', " ".join(inputs_of(step)))
    t = between(t, "  for t in ", "; do\n    log=", " ".join("few_vars/" + x for x in tests))
    for start, end in (("\nCFS=", "\nMAX_KIB="), ('[ -d "$CFS" ] ||', "export SCRATCH="), ("before=$(compgen", "fenced\nsa=$(sacct")):
        t = between(t, start, end, "").replace(start, "", 1)
    if step == "first":
        t = MB.change(t, ('old=$(compgen -G "$P/fv2d-coverfirst-*/run/log/part-*") && stop "this test\'s job has already started: $old"\n',
                          f'STOPPED=$P/{STOPPED}   # this run stopped itself and was repaired; any other earlier start still stops this step\n'
                          '[ ! -e "$STOPPED/run/log/DONE-0" ] || stop "the stopped run has a DONE-0"\n'
                          'old=$(compgen -G "$P/fv2d-coverfirst-*/run/log/part-*")\n'
                          '[ -z "$old" ] || [ "$old" = "$STOPPED/run/log/part-0" ] || stop "this test\'s job has already started: $old"\n', 1))
    if step == "main":
        done = 'before=$(compgen -G "$P/fv2d-coverfirst-*/run/log/DONE-0" | wc -l)\n[ "$before" -eq 1 ] || stop "the first step has $before parts done, not 1"\n'
        t = MB.change(t, ("\nfenced\nsa=$(sacct", f"\n{done}fenced\nsa=$(sacct", 1))
    for w in ("$STORE", "$CFS", "$MAP", "MCFS"):
        if w in t:
            raise SystemExit(f"{w} is still in the login script")
    f = s["fetch_remote.sh"]
    if step == "first":
        f = MB.change(f, ("\nPW=$P/$2; RC=0\n", f'\n[ "$2" != {STOPPED} ] || {{ echo "STOP $2 is the run that stopped itself; it has been fetched"; exit 2; }}\nPW=$P/$2; RC=0\n', 1))
    return {"submit_remote.sh": t, "fetch_remote.sh": f}


def files(repo):
    out = {}
    for step in STEPS:
        s = {k: v.encode() for k, v in scripts(step).items()}
        if PIN != "0" * 40:
            con = MK.launcher("cover" + step, MK.small139(repo, PIN), s["submit_remote.sh"], s["fetch_remote.sh"])
            s[f"connect_fv2d_cover{step}.sh"] = MK.once(con, b"\nREPOROOT=$HERE/", b"\nREPOROOT=$HERE/../")
        out |= {f"{step}/{k}": v for k, v in s.items()}
    return out


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_cover.py --repo <clone> [--check]")
    bad = 0
    for name, body in files(argv[1]).items():
        p = HERE / name
        if argv[2:]:
            same = p.is_file() and p.read_bytes() == body
            bad += not same
        else:
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(body)
            p.chmod(0o755)
        print("wrote" if not argv[2:] else "OK" if same else "DIFFERS", name, hashlib.sha256(body).hexdigest())
    if PIN == "0" * 40:
        print("no launcher: the commit with the programs isn't pinned yet")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
