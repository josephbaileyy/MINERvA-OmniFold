#!/usr/bin/env python3
"""EAVAIL139 binding 2: fill the connect template for one phase, line-anchored, every sha by command.

Usage: fill_connect_b2.py fill  {pilot|prod} BINDING_DIR [--par N]   writes BINDING_DIR/eavail139_b2_connect_<phase>.sh
       fill_connect_b2.py check {pilot|prod} BINDING_DIR [--par N]   refills in memory and compares byte for byte

Only these template lines are filled, each matched EXACTLY (a missing or duplicated anchor refuses):
  line 2's "(__PHASE__:" comment, PHASE=, ROOT=, NAME=, LIMIT=, LIMIT_S=, PAR=, PER_EP_BYTES=, CONFIGS=, FILES_SHA=.
Every other line must be byte-identical between the template and the result (the positive diff); the template's own
sed expressions for the job script (which name __NAME__, __LIMIT__, ...) are therefore never touched.

FILES_SHA lists, repo-relative, the driver, the C-EXACT tool, the sbatch template, protected-list.txt and every
config of the phase, each with its sha256 taken here. prod needs --par (from the pilot's measured MaxRSS).
"""
import hashlib
import os
import re
import sys

B = "docs/orchestration/state/v2-20261130/eavail139/binding2"
PHASES = {
    "pilot": {"NAME": "eav139_b2pil", "LIMIT": "02:00:00", "LIMIT_S": "7200"},
    "prod": {"NAME": "eav139_b2prd", "LIMIT": "06:00:00", "LIMIT_S": "21600"},
}
# per concurrent endpoint at peak: the 53.85 GB staged omnifile + the 1.55 GB CV copy + ~3 GB of outputs, rounded up
PER_EP_BYTES = str(60 * 10**9)
FIXED = ["eavail139_b2_job.py", "eavail139_cexact.py", "eavail139_b2.sbatch.template", "protected-list.txt"]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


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
        "PER_EP_BYTES=__PER_EP_BYTES__": f"PER_EP_BYTES={PER_EP_BYTES}",
        'CONFIGS="__CONFIGS__"': f'CONFIGS="{" ".join(configs)}"',
        'FILES_SHA="__FILES_SHA__"': 'FILES_SHA="' + "\n".join(f"{s} {r}" for r, s in files_sha) + '"',
    }


def build(phase, bdir, par):
    bdir = os.path.abspath(bdir)
    if not bdir.endswith(B):
        sys.exit(f"REFUSED: {bdir} is not the binding directory {B}")
    configs = sorted(n for n in os.listdir(bdir) if re.fullmatch(rf"config-{phase}-[A-Za-z_]+_[01]\.json", n))
    want = 1 if phase == "pilot" else 9
    if len(configs) != want:
        sys.exit(f"REFUSED: {len(configs)} {phase} configs, not {want}")
    if phase == "pilot":
        par = 1
    elif not (isinstance(par, int) and 1 <= par <= 9):
        sys.exit("REFUSED: prod needs --par N (1-9), set from the pilot's measured MaxRSS")
    files = [(f"{B}/{n}", sha256(os.path.join(bdir, n))) for n in FIXED + configs]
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
    par = None
    if len(argv) == 5:
        if argv[3] != "--par" or not argv[4].isdigit():
            sys.exit(__doc__)
        par = int(argv[4])
    text = build(argv[1], argv[2], par)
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
