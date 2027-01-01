#!/usr/bin/env python3
"""Write this package's files, or check them: variations.tsv, the job, the unpacking and, for each step, submit_remote.sh, fetch_remote.sh and the launcher. They are the scripts of the 2D
package (../ibu2d-20261230) with the changes below, so every check of the login step and of the job stays.

    python3 -B mk_ibu5d.py [--check]

C is the commit with the programs; ibu5_data.py names the chosen grid. As long as it is zero, no launcher is written."""
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
sys.path.insert(0, str(HERE.parent / "ibu2d-20261230"))
import mk_ibu2d as MK2  # noqa: E402

E, NAME = MK2.E, "ibu5d-20261231"
C = "95c815569f56951b1566c5e114efccb2841a0881"
MK2_SHA = "0dbb608bb081ec74803d40558b1ac09b7b27d25ddee84233bc85fa512cff6644"                                                  # mk_ibu2d.py: its scripts are the ones that review has read
SCRIPTS = {"sbatch_ibu2d.sh": "f5908ac1c5c811bb423c7c025cba3fba20ca74f0e6b00a3ee64e93fb8ea64e5b", "unpack_ibu2d.py": "db09cb3ed092d23f318b4311a39ea64c0f8a23c8e23a21e6566eed8ee96e9124"}
INPUTS_SHA = "fe74fbef50709294e13d15e37100f720c305536b4048f6e7a792e350fe2c27e1"                                             # one_program/inputs.json: version 2's files in five observables
RECORD_SHA = "160cc3085f050974530bf6b32ab948b8b90acebaac646dc2be30a66156e8942a"                                             # the job that made the files in two observables: it counted the events of both
FIVE = "pt,pz,eavail,q3,W"
RESPONSE = ("em", "meson", "other", "proton")                       # version 2's four sources of the energy response (build_cresp.PRIMARY)
# step: title, selection, replicas, time limit, last start of a variation in s, node-hours at most, the 2D step whose scripts it takes, the step before it
STEPS = {"trial": ("the trial: one variation of each kind, the central value and three replicas", "first", "1-3", "00:30:00", 900, 0.5, "trial", None),
         "main": ("all other variations and replicas", "rest", "4-2000", "02:30:00", 6000, 2.5, "part1", "trial")}
LANES, WORKERS, N_TESTS = 16, 48, 13
PROGRAMS = """docs/orchestration/state/next-preparation-20261009/d-id/did.py
docs/orchestration/state/s5c/contract.json
docs/orchestration/state/v2-20261130/eavail139/binding-f0-ratios/ratio_guard139.py
docs/orchestration/state/v2-20261130/eavail139/binding-order3/receipts/fetch-r11-20261217T182447Z/out/order3-receipt.json.txt
docs/orchestration/state/v2-20261130/joint139-20261223/inputs/ratios/F-gibuu_cv-139.json
docs/orchestration/state/v2-20261130/joint139-20261223/inputs/ratios/rho-F-gibuu_cv-139.npz
docs/orchestration/state/v2-5d-own-weights-20261227/without-scaling/projection/projection/projection.json
nd-unfolding/closure139/read_grades.py
nd-unfolding/closure139/read_nominal.py
nd-unfolding/ibu1/config.json
nd-unfolding/ibu1/ibu1.py
nd-unfolding/ibu1/ibu1_read.py
nd-unfolding/ibu1/test_ibu1.py
nd-unfolding/ibu_2d/ibu2.py
nd-unfolding/ibu_5d/ibu5_data.py
nd-unfolding/ibu_5d/ibu5_grid.py
nd-unfolding/ibu_5d/test_ibu5_data.py
nd-unfolding/ibu_5d/test_ibu5_grid.py
nd-unfolding/ibu_truths139/ibu_truths139.py
nd-unfolding/ibu_truths139/test_ibu_truths139.py
nd-unfolding/joint139/noatime139.py
nd-unfolding/joint139/ratios139.py
nd-unfolding/prior_retention/prr_probe.py
nd-unfolding/prior_retention/prr_read.py
nd-unfolding/project_cov_nd.py
nd-unfolding/pv-ladder/bin_migration_139.py
nd-unfolding/pv-ladder/h2_counts_139.py
nd-unfolding/pv-ladder/h2_definition.py
nd-unfolding/ref_g1_139/config.json
nd-unfolding/ref_g1_139/ref_g1_139.py
nd-unfolding/s5c_coverage.py
nd-unfolding/s5c_samplesize.py
nd-unfolding/s5p_alt_ratios.py
nd-unfolding/s5p_nullexp.py
nd-unfolding/uq_math.py""".split()                                  # what test_ibu5_data.py opened, beyond the files that the 2D package lists

sha, change, source = MK2.sha, MK2.change, MK2.source


def counts() -> dict:
    """Simulated events in each file in five observables, by the file's sha256. The files in two hold ``on_top`` more: the events without a true q3 or W."""
    lines = source(HERE.parent / "inputs2d-20261226/receipts/fetch-20261227T135552Z/s.out.txt", RECORD_SHA).splitlines()
    made = [json.loads(x) for x in lines if x.startswith('{"schema": "two-variable-inputs/1", "kind": "events"')]
    return {m["old_npz_sha256"]: m["simulated"] - m["on_top"] for m in made}


def variations() -> str:
    """The 2D list without the runs that our result in five observables doesn't have. Event weights and generators use version 2's file anyway; the other runs get their file in five, with its
    own number of events."""
    rows = list(csv.DictReader(io.StringIO(MK2.variations()), delimiter="\t"))
    files = {f["name"]: f for f in json.loads(source(ROOT / "nd-unfolding/one_program/inputs.json", INPUTS_SHA))["files"]}
    events, out, seen = counts(), [], set()
    for r in rows:
        kind, name = r["class"], re.sub(r"_b-_j-$", "", r["run"])
        if kind == "response" and name.split("_")[1] not in RESPONSE:
            continue
        r["variables"] = FIVE
        if kind in ("shifted", "response", "period"):
            f = files[f"{kind}_{re.sub(r'^(lat|mp1s1|5b)_', '', name)}"]
            r["shared"] = json.dumps([["--npz", f["old_npz"]["path"], f["old_npz"]["sha256"]], ["--bkg", f["old_bkg"]["path"], f["old_bkg"]["sha256"]]])
            r["released"] = json.dumps({"rows": events[f["old_npz"]["sha256"]]})
        r["first"] = str(int(kind not in seen))
        seen.add(kind)
        out.append(r)
    return "\t".join(rows[0]) + "\n" + "".join("\t".join(r.values()) + "\n" for r in out)


def renamed(t: str, step: str) -> str:
    """The 2D package's names -> this one's. The programs of ibu_2d keep theirs."""
    two, before = STEPS[step][6:]
    t = t.replace("ibu2d-20261230", NAME).replace("mk_ibu2d.py", "mk_ibu5d.py").replace("ibu2d", "ibu5d").replace("Binned IBU in pT and p-parallel", "Binned IBU in five observables")
    return re.sub(rf"(ibu5d[-_]){two}\b", rf"\g<1>{step}", t)


def submit(step: str) -> str:
    title, select, numbers, limit, last, hours, two, _ = STEPS[step]
    was = MK2.STEPS[two]
    t = renamed(MK2.submit(two), step)
    t = change(t, (f"\nC={MK2.C} ", f"\nC={C} "), ("\n# from OmniFold's step `rest` (../../unfold2d-20261226). In order", f"\n# from the 2D package's step `{two}`. In order"),
               (f"; ACC=m5425; TL={was[3]}; NODE_H={was[5]}\n", f"; ACC=m5425; TL={limit}; NODE_H={hours}\n"), ('met_ ibu5d_"', 'met_ ll5d139 ibu2d_ cover139_ ibu5d_"'),
               (f'sbatch_ibu5d.sh" "$W" "$C" "$OUT" {was[1]} {was[2]} {was[4]} ', f'sbatch_ibu5d.sh" "$W" "$C" "$OUT" {select} {numbers} {last} '),
               (f"ibu_2d/test_ibu2.py:{MK2.N_TESTS} ", f"ibu_5d/test_ibu5_data.py:{N_TESTS} "))
    t = t.replace(f"{was[0]}: the login step", f"{title}: the login step").replace(f", {was[3]}), read back", f", {limit}), read back")
    files = re.search(r'\nFILES="([^"]*)"\n', t)[1]
    mine = [f for f in files.split("\n") if f not in ("nd-unfolding/ibu_2d/test_ibu2.py", *PROGRAMS)] + PROGRAMS
    return change(t, (files, "\n".join(mine)))


def fetch(step: str) -> str:
    title, _, numbers = STEPS[step][:3]
    two = STEPS[step][6]
    t = renamed(MK2.fetch(two), step).replace(MK2.STEPS[two][0], title)
    return t.replace(f"part-replicas-{MK2.STEPS[two][2]}.", f"part-replicas-{numbers}.")


def connect(step: str, sub: str, fet: str) -> str:
    title, two = STEPS[step][0], STEPS[step][6]
    t = renamed(MK2.connect(two, MK2.submit(two), MK2.fetch(two)), step).replace(MK2.STEPS[two][0], title)
    for var, body in (("SL_SHA", sub), ("SF_SHA", fet)):
        t = change(t, (re.search(rf"\n{var}=[0-9a-f]{{64}}\n", t)[0], f"\n{var}={sha(body)}\n"))
    return t


def job() -> str:
    t = renamed(source(HERE.parent / "ibu2d-20261230/sbatch_ibu2d.sh", SCRIPTS["sbatch_ibu2d.sh"]), "trial")
    return change(t, ("16 side by side, with ibu2.py in the place", f"{LANES} side by side, with ibu5_data.py in the place"), ("; then ibu2.py makes the replicas", "; then ibu5_data.py makes the replicas"),
                  ("fv_batch.py and ibu2.py copy the inputs", "fv_batch.py and ibu5_data.py copy the inputs"), ('met_"  ', 'met_ ll5d139 ibu2d_ cover139_"  '), ("--lanes 16 ", f"--lanes {LANES} "),
                  ('--member "$D/nd-unfolding/ibu_2d/ibu2.py"', '--member "$D/nd-unfolding/ibu_5d/ibu5_data.py"'),
                  ('"$D/nd-unfolding/ibu_2d/ibu2.py" replicas', '"$D/nd-unfolding/ibu_5d/ibu5_data.py" replicas'), ("--workers 48 ", f"--workers {WORKERS} "))


def unpack() -> str:
    t = renamed(source(HERE.parent / "ibu2d-20261230/unpack_ibu2d.py", SCRIPTS["unpack_ibu2d.py"]), "trial")
    return change(t, ("(trial|part1)", "(trial|main)"), ('"part1": "4-2000"', f'"main": "{STEPS["main"][2]}"'))


def files() -> dict:
    if sha(Path(MK2.__file__).read_bytes()) != MK2_SHA:
        raise SystemExit("mk_ibu2d.py isn't the one that this package was made from")
    out = {"variations.tsv": variations(), "sbatch_ibu5d.sh": job(), "unpack_ibu5d.py": unpack()}
    for step in STEPS:
        s, f = submit(step), fetch(step)
        out |= {f"{step}/submit_remote.sh": s, f"{step}/fetch_remote.sh": f}
        if C != "0" * 40:
            out[f"{step}/connect_ibu5d_{step}.sh"] = connect(step, s, f)
    return out


def main(argv: list) -> int:
    if argv not in ([], ["--check"]):
        raise SystemExit("usage: mk_ibu5d.py [--check]")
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
