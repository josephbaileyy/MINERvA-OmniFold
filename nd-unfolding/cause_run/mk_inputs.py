#!/usr/bin/env python3
"""Writes inputs.json, the files CAUSE-RUN may open, from the committed records only.

    mk_inputs.py           writes inputs.json beside this file
    mk_inputs.py --check   0 if inputs.json is what the records give, 1 if not

Every path and sha256 is copied from a record; none is typed here. The recoil pair has a second place, the preserved
copy, and is optional: if neither place holds the recorded bytes, the recoil cases are left out and the rest runs.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
STATE = REPO / "docs/orchestration/state"
FIVE = STATE / "measurement-paper/5d-community-20261024"
SUMS = STATE / "v2-20261130/eavail139/binding3/receipts/fetch-20261212-p3/out/mp1/out/SHA256SUMS"
ARGV = FIVE / "ensemble-20261207/arrays-a-20261210/tables/attempts-cresp139"
WEIGHTS = FIVE / "ensemble-20261207/arrays-a-run-20261211/fetch-20261222T065228Z/s.out.txt"
KEPT = FIVE / "fd/receipts-ct/preserve/INVENTORY.sha256"
COPY = FIVE / "fd/receipts-ct/preserve/ret7.out"
VARIANTS = ("zero", *(f"{s}_{d}" for s in ("proton", "meson", "em", "other", "xtalk") for d in ("m1", "p1")))
RECOIL = {"recoil_m4": "lat_w2b_rr0.npz", "recoil_p4": "lat_w2b_rr1.npz"}


def one(pattern: str, path: Path) -> re.Match:
    """The only match in the record; the same line twice counts once."""
    hits = {m.group(0): m for m in re.finditer(pattern, path.read_text(), re.M)}
    if len(hits) != 1:
        raise SystemExit(f"{path.name}: {len(hits)} matches for {pattern}")
    return next(iter(hits.values()))


def table() -> dict:
    files = []
    for v in VARIANTS:
        argv = json.loads((ARGV / f"mp1s1_{v}_b-_j-" / "argv.json").read_text())
        get = lambda k: argv[argv.index(k) + 1]  # noqa: E731
        npz, sha = get("--npz"), get("--expect-npz-sha256")
        if one(rf"^([0-9a-f]{{64}})  mp1_{v}_v2\.npz$", SUMS).group(1) != sha or not npz.endswith(f"/mp1_{v}_v2.npz"):
            raise SystemExit(f"{v}: the two records name different event files")
        files.append(dict(role=f"npz_{v}", places=[npz], sha256=sha, definition="139.57"))
        files.append(dict(role=f"bkg_{v}", places=[get("--bkg")], sha256=get("--expect-bkg-sha256"), definition="139.57"))
        m = one(rf"^([0-9a-f]{{64}})  (/pscratch/\S+/main/task-\d/mp1s1_{v}_b-_j-/product/ensemble-columns/\S+\.w\.npz)$", WEIGHTS)
        files.append(dict(role=f"weights_{v}", places=[m.group(2)], sha256=m.group(1), definition="139.57"))
    for v, name in RECOIL.items():
        m = one(rf"^([0-9a-f]{{64}})  (/pscratch/\S+/lateral/{re.escape(name)})$", KEPT)
        c = one(rf"^\s*(\d+) (/global/cfs/\S+{re.escape(m.group(2))})$", COPY)
        files.append(dict(role=f"npz_{v}", places=[m.group(2), c.group(2)], sha256=m.group(1), definition="135",
                          optional=True))
    for f in files:
        f["name"] = f"{f['role']}.npz"
    return {"schema": "cause-run-inputs/1", "records": [str(p.relative_to(REPO)) for p in (SUMS, ARGV, WEIGHTS, KEPT, COPY)],
            "files": files}


def main(argv) -> int:
    text, path = json.dumps(table(), indent=1) + "\n", HERE / "inputs.json"
    if argv == ["--check"]:
        return 0 if path.exists() and path.read_text() == text else 1
    if argv:
        raise SystemExit("usage: mk_inputs.py [--check]")
    path.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
