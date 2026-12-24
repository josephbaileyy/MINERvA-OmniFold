#!/usr/bin/env python3
"""U-B fetch verdict from the committed per-lane steps.json (job 63090886, fetch commit 2cccc522).

A lane PASSes only if:
- steps.json has at least one verify step and at least one rerun step, and no step of any other kind;
- every verify step has a non-empty sha256 equal to its expect;
- every rerun step has rc == 0;
- every rerun output is accounted for: an .npz output's digest appears in npz.manifest.txt; any other output is
  committed here at out/lane<L>/out/<path below the lane's out/>, and its sha256 equals the recorded digest.
The run PASSes only if all 8 lanes (0-7) are present and PASS, and STOP-LINES.txt is empty. The last line is the
verdict. The exit code is 0 for PASS and 1 otherwise.

Run: python3 -I -B check_steps.py [<fetch receipts dir>]   (default: the parent of this file's directory)
"""
import hashlib
import json
import re
import sys
from pathlib import Path

LANES = range(8)


def accounted(path, digest, lane_dir, manifest_shas):
    if path.endswith(".npz"):
        return digest in manifest_shas
    marker = "/" + lane_dir.parent.name + "/out/"
    if marker not in path:
        return False
    rel = path.split(marker, 1)[1]
    if ".." in Path(rel).parts:
        return False
    f = lane_dir / rel
    return f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest() == digest


def lane_verdict(steps, manifest_shas, lane_dir):
    verify = [s for s in steps if s.get("kind") == "verify"]
    rerun = [s for s in steps if s.get("kind") == "rerun"]
    other = [s.get("step") for s in steps if s.get("kind") not in ("verify", "rerun")]
    bad = [s.get("step") for s in verify if not (s.get("sha256") and s.get("sha256") == s.get("expect"))]
    bad += [s.get("step") for s in rerun if s.get("rc") != 0]
    unlisted = [p for s in rerun for p, h in s.get("outputs", {}).items()
                if not accounted(p, h, lane_dir, manifest_shas)]
    mp1 = sorted(Path(p).parent.name for s in rerun for p in s.get("outputs", {}) if "/mp1s1_" in p)
    ok = bool(verify) and bool(rerun) and not other and not bad and not unlisted
    return ok, len(verify), len(rerun), other, bad, unlisted, mp1


def main(argv):
    d = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    manifest_shas = set(re.findall(r"\b[0-9a-f]{64}\b", (d / "npz.manifest.txt").read_text()))
    stop = (d / "STOP-LINES.txt").read_bytes()
    all_ok = not stop
    print("STOP-LINES.txt bytes: %d" % len(stop))
    for i in LANES:
        f = d / "out" / ("lane%d" % i) / "out" / "steps.json"
        if not f.is_file():
            print("lane%d: FAIL (no steps.json)" % i)
            all_ok = False
            continue
        ok, nv, nr, other, bad, unlisted, mp1 = lane_verdict(json.loads(f.read_text()), manifest_shas, f.parent)
        all_ok &= ok
        print("lane%d: %s verify %d rerun %d other %s bad %s unlisted-outputs %d mp1s1 %s"
              % (i, "PASS" if ok else "FAIL", nv, nr, other, bad, len(unlisted), mp1))
    print("VERDICT U-B fetch: %s" % ("PASS" if all_ok else "FAIL"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
