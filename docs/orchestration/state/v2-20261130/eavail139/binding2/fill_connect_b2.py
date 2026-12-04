#!/usr/bin/env python3
"""EAVAIL139 binding 2: fill the connect template for one phase, line-anchored, every sha by command.

Usage: fill_connect_b2.py fill  {pilot|prod} BINDING_DIR [--pilot-out DIR]   writes BINDING_DIR/eavail139_b2_connect_<phase>.sh
       fill_connect_b2.py check {pilot|prod} BINDING_DIR [--pilot-out DIR]   refills in memory and compares byte for byte

Only these template lines are filled, each matched EXACTLY (a missing or duplicated anchor refuses):
  line 2's "(__PHASE__:" comment, PHASE=, ROOT=, NAME=, LIMIT=, LIMIT_S=, PAR=, STAGE_BYTES=, KEEP_BYTES=, CONFIGS=, FILES_SHA=.
Every other line must be byte-identical between the template and the result (the positive diff); the template's own
sed expressions for the job script (which name __NAME__, __LIMIT__, ...) are therefore never touched.

FILES_SHA lists, repo-relative, the driver, the C-EXACT tool, the sbatch template, protected-list.txt and every
config of the phase, each with its sha256 taken here.

prod (reads b2-r1, B4 and M17) needs --pilot-out DIR: the pilot connect's committed fetch directory, inside the binding
directory. The fill refuses unless it shows: an empty STOP-LINES.txt; one COMPLETED 0:0 eav139_b2pil sacct row on
m3246 with QOS regular or regular_1; exactly one "RESULT ok" line for the pilot config; and a clean cnull step in the
pilot's steps.json whose sha equals the pilot config's expect_sha256. It then computes the memory PAR itself,
PAR = min(9, floor(0.80 * MEM_node / RSS_pilot)) (MEM_node: AllocTRES mem=; RSS_pilot: the largest MaxRSS of
sacct-steps.txt), refuses PAR < 1, and adds those pilot files to FILES_SHA, so the connect re-checks them at M.
"""
import hashlib
import json
import math
import os
import re
import sys

B = "docs/orchestration/state/v2-20261130/eavail139/binding2"
PHASES = {
    "pilot": {"NAME": "eav139_b2pil", "LIMIT": "02:00:00", "LIMIT_S": "7200"},
    "prod": {"NAME": "eav139_b2prd", "LIMIT": "06:00:00", "LIMIT_S": "21600"},
}
# G2 (read b2-r1) and the director's 2026-12-04 rule that both be MEASURED sizes with their source lines:
# STAGE_BYTES, per RUNNING endpoint: the largest of the ten omnifiles, 53,845,919,075 B (EAVAIL139 inventory
#   run-20261201/inventory.jsonl, the active_universe_5d_standard_merged entry's stat sizes); deleted after its C-EXACT.
# KEEP_BYTES, per endpoint for the whole job = 4,674,175,571 B, the sum of:
#   the CV copy 1,548,438,020 B (inventory.jsonl, of_inputs_5d.npz stat size);
#   the MC copy 5,143 B (inventory.jsonl, baseline_flux/runEventLoopMC_MEFHC.root stat size);
#   one lateral() npz+bkg pair 1,576,830,768 B (the largest of MP-1's 11 pairs, written by the same lateral() code;
#     inventory.jsonl, measurement-paper/phase1/mp1/s1/lateral stat sizes);
#   the v2 copy <= 1,548,357,412 B (the largest MP-1 lateral npz, 1,548,336,702 B, times binding 1's measured
#     patched/original ratio 1,548,458,731 / 1,548,438,020; fetch-run2-20261203/manifest.txt:3 and inventory.jsonl);
#   receipts and logs 544,228 B (binding 1 run2's out.tar 1,565,020,160 B minus its two payloads, manifest.txt:1-3).
STAGE_BYTES = "53845919075"
KEEP_BYTES = str(1548438020 + 5143 + 1576830768 + 1548357412 + (1565020160 - 1548458731 - 16017201))
FIXED = ["eavail139_b2_job.py", "eavail139_cexact.py", "eavail139_b2.sbatch.template", "protected-list.txt"]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


UNIT = {"K": 2**10, "M": 2**20, "G": 2**30, "T": 2**40}


def mem_bytes(text):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([KMGT])", text.strip())
    if not m:
        sys.exit(f"REFUSED: cannot read the memory figure {text!r}")
    return float(m.group(1)) * UNIT[m.group(2)]


def pilot_par(bdir, pilot_out):
    """B4 + M17: the pilot's committed evidence, then PAR from its measured memory. Returns (par, evidence files)."""
    d = os.path.join(bdir, pilot_out)
    if os.path.isabs(pilot_out) or ".." in pilot_out.split("/") or not os.path.isdir(d):
        sys.exit(f"REFUSED: --pilot-out {pilot_out!r} is not a directory inside the binding directory")
    need = ["STOP-LINES.txt", "sacct-job.txt", "sacct-steps.txt", "job.out", "out/BeamAngleX_1/out/steps.json"]
    for n in need:
        if not os.path.isfile(os.path.join(d, n)):
            sys.exit(f"REFUSED: the pilot fetch lacks {n}")
    if open(os.path.join(d, "STOP-LINES.txt")).read().strip():
        sys.exit("REFUSED: the pilot STOPped (STOP-LINES.txt is not empty)")
    rows = [l.split("|") for l in open(os.path.join(d, "sacct-job.txt")).read().splitlines() if l.strip()]
    if not (len(rows) == 1 and len(rows[0]) == 9 and rows[0][1] == "eav139_b2pil" and rows[0][2] == "COMPLETED"
            and rows[0][3] == "0:0" and rows[0][6] in ("regular", "regular_1") and rows[0][7] == "m3246"):
        sys.exit(f"REFUSED: the pilot's sacct row is not one COMPLETED 0:0 eav139_b2pil m3246 row: {rows[:2]}")
    m = re.search(r"(?:^|,)mem=([\d.]+[KMGT])(?:,|$)", rows[0][5])
    if not m:
        sys.exit(f"REFUSED: no mem= in the pilot's AllocTRES {rows[0][5]!r}")
    mem = mem_bytes(m.group(1))
    rss = [mem_bytes(r.split("|")[1]) for r in open(os.path.join(d, "sacct-steps.txt")).read().splitlines()
           if r.strip() and len(r.split("|")) >= 2 and r.split("|")[1].strip()]
    if not rss:
        sys.exit("REFUSED: no MaxRSS in the pilot's sacct-steps.txt")
    cfg = json.load(open(os.path.join(bdir, "config-pilot-BeamAngleX_1.json")))
    want = [x["expect_sha256"] for x in cfg["steps"] if x["kind"] == "cnull"]
    log = json.load(open(os.path.join(d, "out/BeamAngleX_1/out/steps.json")))
    got = [x for x in log if x.get("kind") == "cnull"]
    if not (len(want) == 1 and len(got) == 1 and got[0].get("sha256") == want[0] == got[0].get("expect")):
        sys.exit("REFUSED: the pilot's steps.json does not show a clean C-NULL at the recorded sha")
    res = [l for l in open(os.path.join(d, "job.out")).read().splitlines()
           if l.startswith("RESULT ok ") and l.endswith("  <config-pilot-BeamAngleX_1>")]
    if len(res) != 1:
        sys.exit("REFUSED: the pilot's job.out has no single RESULT ok line for its config")
    par = min(9, math.floor(0.80 * mem / max(rss)))
    if par < 1:
        sys.exit(f"REFUSED: PAR {par} < 1 (MEM_node {mem:.0f} B, RSS_pilot {max(rss):.0f} B)")
    return par, [f"{pilot_out}/{n}" for n in need]


def anchors(phase, configs, files_sha, par):
    v = dict(PHASES[phase], PAR=str(par))
    return {
        "# EAVAIL139 binding 2: the connects for one phase (__PHASE__: pilot = BeamAngleX_1; prod = the other nine), per":
            f"# EAVAIL139 binding 2: the connects for one phase ({phase}: pilot = BeamAngleX_1; prod = the other nine), per",
        "PHASE=__PHASE__": f"PHASE={phase}",
        "ROOT=/pscratch/sd/j/josephrb/eav139-b2-__PHASE__": f"ROOT=/pscratch/sd/j/josephrb/eav139-b2-{phase}",
        "NAME=__NAME__": f"NAME={v['NAME']}",
        "LIMIT=__LIMIT__": f"LIMIT={v['LIMIT']}",
        "LIMIT_S=__LIMIT_S__": f"LIMIT_S={v['LIMIT_S']}",
        "PAR=__PAR__": f"PAR={v['PAR']}",
        "STAGE_BYTES=__STAGE_BYTES__": f"STAGE_BYTES={STAGE_BYTES}",
        "KEEP_BYTES=__KEEP_BYTES__": f"KEEP_BYTES={KEEP_BYTES}",
        'CONFIGS="__CONFIGS__"': f'CONFIGS="{" ".join(configs)}"',
        'FILES_SHA="__FILES_SHA__"': 'FILES_SHA="' + "\n".join(f"{s} {r}" for r, s in files_sha) + '"',
    }


def build(phase, bdir, pilot_out):
    bdir = os.path.abspath(bdir)
    if not bdir.endswith(B):
        sys.exit(f"REFUSED: {bdir} is not the binding directory {B}")
    configs = sorted(n for n in os.listdir(bdir) if re.fullmatch(rf"config-{phase}-[A-Za-z_]+_[01]\.json", n))
    want = 1 if phase == "pilot" else 9
    if len(configs) != want:
        sys.exit(f"REFUSED: {len(configs)} {phase} configs, not {want}")
    evidence = []
    if phase == "pilot":
        if pilot_out is not None:
            sys.exit("REFUSED: --pilot-out is for prod only")
        par = 1
    else:
        if pilot_out is None:
            sys.exit("REFUSED: prod needs --pilot-out DIR (the committed pilot fetch); PAR is computed from it")
        par, evidence = pilot_par(bdir, pilot_out)
    files = [(f"{B}/{n}", sha256(os.path.join(bdir, n))) for n in FIXED + configs + evidence]
    tmpl = open(os.path.join(bdir, "eavail139_b2_connect.template.sh")).read().split("\n")
    amap = anchors(phase, configs, files, par)
    hits = {a: [i for i, l in enumerate(tmpl) if l == a] for a in amap}
    bad = {a: len(v) for a, v in hits.items() if len(v) != 1}
    if bad:
        sys.exit(f"REFUSED: anchors not found exactly once: {bad}")
    out = list(tmpl)
    for a, (i,) in hits.items():
        out[i] = amap[a]
    # the positive diff: exactly the anchored lines changed, nothing else
    changed = [i for i, (x, y) in enumerate(zip(tmpl, out)) if x != y]
    if sorted(changed) != sorted(i for (i,) in hits.values()) or len(tmpl) != len(out):
        sys.exit("REFUSED: the fill changed lines outside the anchors")
    text = "\n".join(out)
    left = [l for i, l in enumerate(out) if i in changed and re.search(r"__[A-Z_]+__", l)]
    if left:
        sys.exit(f"REFUSED: a filled line still holds a placeholder: {left[0]!r}")
    return text


def main(argv):
    if len(argv) not in (3, 5) or argv[0] not in ("fill", "check") or argv[1] not in PHASES:
        sys.exit(__doc__)
    pilot_out = None
    if len(argv) == 5:
        if argv[3] != "--pilot-out":
            sys.exit(__doc__)
        pilot_out = argv[4]
    text = build(argv[1], argv[2], pilot_out)
    dst = os.path.join(os.path.abspath(argv[2]), f"eavail139_b2_connect_{argv[1]}.sh")
    if argv[0] == "fill":
        fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o755)
        with os.fdopen(fd, "w") as f:
            f.write(text)
        print(f"FILLED {dst} sha256 {sha256(dst)}")
        return 0
    if not os.path.isfile(dst) or open(dst).read() != text:
        print(f"FILL-CHECK FAIL: {dst} is not the template filled from the committed files")
        return 1
    print(f"FILL-CHECK OK: {dst} sha256 {sha256(dst)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
