"""Generate the flux addendum's one-row table from the committed stage-5 tape record, by `git show` at a pinned commit.

usage: python3 -I make_flux_table.py --repo <checkout> [--check]

Every value comes from cov2d's stage-5 small tape job OUT (hpss-stdout.txt, committed unread at 8079aee5):
  line 1        the HPSS target (the tar's path on tape);
  line 3        the tar's bytes and sha256 (also its `tar.sha256` section);
  originals.json the member's original path, size and sha256 (the tar was made from staged copies whose names are
                the `staged` field; `tar -tf` was compared with exactly those names before the put);
  pins.sha256   the member's pinned sha256 (equal to originals.json's and to staged.sha256's; all three are checked).
The destination is the new sibling directory $S/inputs-flux/ (not $S/inputs/, whose exact listing the merged
receipt recorded at 09:51:31Z; see the README). Writes tables/flux-table.json (sorted keys, 1-space indent) or,
with --check, refuses unless that file equals what this run computes."""
import argparse, json, os, re, subprocess, sys

COMMIT = "8079aee5dada634439c4c5bfc7b1257029d67924"
REC = "docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/stage5-hpss/hpss-20261207T211916Z/hpss-stdout.txt"
REC_SHA256 = "f1bd531bef9222f03ed1b21e7290069c65b6dae65bf031f1c79b482f434223a2"
MEMBER = "ibucov-f-run2/stage/flux_integral_universes_MEFHC.root"
S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
DEST = S + "/inputs-flux/flux_integral_universes_MEFHC.root"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "tables", "flux-table.json")


def section(lines, name):
    i = lines.index("===== " + name) if ("===== " + name) in lines else \
        [k for k, l in enumerate(lines) if l.endswith("===== " + name)][0]
    out = []
    for l in lines[i + 1:]:
        if "===== " in l:
            head = l.split("===== ")[0]
            if head:
                out.append(head)
            break
        out.append(l)
    return out


def build(repo):
    import hashlib
    raw = subprocess.run(["git", "-C", repo, "show", COMMIT + ":" + REC], capture_output=True, check=True).stdout
    if hashlib.sha256(raw).hexdigest() != REC_SHA256:
        sys.exit("the record at %s is not %s" % (COMMIT, REC_SHA256))
    lines = raw.decode().splitlines()
    m1 = re.fullmatch(r"node \S+ \S+ lane \S+ target (/home/j/josephrb/cov2d-stage5-hpss-20261207/[A-Za-z0-9._-]+\.tar)",
                      lines[0])
    m3 = re.fullmatch(r"staged files: 5; tar bytes: ([0-9]+); tar sha256 ([0-9a-f]{64})", lines[2])
    if not (m1 and m3):
        sys.exit("lines 1 and 3 are not the stage-5 shape")
    tar_sha = section(lines, "tar.sha256")
    if tar_sha != [m3.group(2)]:
        sys.exit("tar.sha256 %r is not line 3's %s" % (tar_sha, m3.group(2)))
    origs = json.loads("\n".join(section(lines, "originals.json")))
    row = [o for o in origs if o["staged"] == MEMBER]
    pins = [l for l in section(lines, "pins.sha256") if l.endswith("  " + MEMBER)]
    staged = [l for l in section(lines, "staged.sha256") if l.endswith("  " + MEMBER)]
    if len(row) != 1 or len(pins) != 1 or len(staged) != 1:
        sys.exit("the member is not exactly once in originals.json, pins.sha256 and staged.sha256")
    o = row[0]
    if not (pins[0][:64] == staged[0][:64] == o["sha256"]) or not re.fullmatch(r"[0-9a-f]{64}", o["sha256"]):
        sys.exit("the member's three digests differ")
    if "hpss rc=0 " not in raw.decode() or "retrieval cmp: identical" not in lines:
        sys.exit("the stage-5 job did not end rc 0 with an identical retrieval")
    return {"member": {"dest": DEST, "member": MEMBER, "orig": o["path"], "sha256": o["sha256"], "size": o["size"],
                       "source": "%s@%s originals.json + pins.sha256 + staged.sha256" % (REC, COMMIT[:8])},
            "tar": {"hpss": m1.group(1), "sha256": m3.group(2), "size": int(m3.group(1)),
                    "source": "%s@%s lines 1, 3 and tar.sha256" % (REC, COMMIT[:8])}}


def text(t):
    return json.dumps(t, sort_keys=True, indent=1) + "\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    t = text(build(a.repo))
    if a.check:
        if not os.path.exists(OUT) or open(OUT).read() != t:
            sys.exit("tables/flux-table.json is not current")
        print("flux-table: current")
        return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "x") as f:
        f.write(t)
    print("wrote", OUT)


main()
