#!/usr/bin/env python3
"""The version-2 pin table for make_values_fived16.py: which of its READOUTS the v2 build replaces, who supplies each
replacement, and whether it is bound yet.

usage: v2_pins_fived16.py [--status | --self-test]      (run from anywhere inside the repository)

Source of the grouping: hub/v2-ledger-20261222/STEPS67.md section 1 (groups A, B, C), with the director's rulings of
2026-12-22 (group D carried as dated v1 records; Table IV = GENIE, GENIE + MEC, NuWro, GiBUU and Tune v1, of which only
Tune v1 comes from order 3 and the other four are rebuilt at 139 by LR, so no row here points at order 3's products).

Nothing here is read by make_values_fived16.py yet. When every row is BOUND, make_values_fived16.py takes the table
through one reviewed change (its own sha to the director first). Until then --status lists what is missing and exits
1, so a v2 values build cannot start on a half-swapped table.

Each row: key -> (group, status, v2 path or "", sha256 prefix or "", owner, waits on).
  status BOUND    the v2 readout is committed and pinned here;
         PENDING  a v2 readout is needed and not yet committed;
         RULING   whether the v1 pin carries over is not yet ruled (the row says who rules).
A row may become CARRY only by a recorded ruling: it then keeps make_values_fived16.py's v1 pin.
"""
import subprocess
import sys
from pathlib import Path

GROUPS = {"A": "assembly inputs", "B": "matrix-only recomputations (fd_vf_p2.py)",
          "C": "the chain (fd_vf_addition.py)"}
STATUSES = ("BOUND", "PENDING", "RULING", "CARRY")

LR_PRED = "LR's 139 rebuild of GENIE, GENIE + MEC, NuWro and GiBUU in the analysis definitions (TABLE4-139.md)"
CH = "; uses the CH NuWro/GiBUU versions, which need hydrogen files LR is checking (may not make v2)"

V2_PINS = {
    # group A: ASSEMBLY.md steps 1-5
    "h2":       ("A", "RULING", "", "", "tier3", "regions unchanged by default (director 12-22); tier3 confirms by 05:00Z"),
    "stage1":   ("A", "RULING", "", "", "tier3", "as h2"),
    "cmodel":   ("A", "PENDING", "", "", "LR", "build_cmodel5d.py on MS139's products (model-spread-139-20261218/README.md:64)"),
    "s1":       ("A", "PENDING", "", "", "ens-build", "the v2 s1_assemble on the admitted classes (ASSEMBLY.md section 2)"),
    "s1code":   ("A", "PENDING", "", "", "ens-build", "the v2 s1_assemble.py itself (read as text for the paper's source list)"),
    "cresp":    ("A", "PENDING", "", "", "ibu-chi / LR", "cresp139 CERTIFIED, then build_cresp"),
    "dpcpl":    ("A", "PENDING", "", "", "ens-build", "fd_cpl_addition on periods139 after the KI-113 rerun"),
    "b5d":      ("A", "RULING", "", "", "tier3", "V_F at 135 or 139 (tier3, by 05:00Z)"),
    "vfblock":  ("A", "RULING", "", "", "tier3", "as b5d"),
    "dp":       ("A", "PENDING", "", "", "ens-build", "fd_vf_addition's product on the v2 matrix"),
    # group B: recomputed from the reported matrix
    "eav":      ("B", "PENDING", "", "", "infra-247", "the re-pointed fd_vf_p2.py on the v2 matrix"),
    "gdefs":    ("B", "PENDING", "", "", "infra-247", "the v2 matrix + " + LR_PRED),
    "gch":      ("B", "PENDING", "", "", "infra-247", "the v2 matrix + " + LR_PRED + CH),
    "gnat":     ("B", "PENDING", "", "", "infra-247", "the v2 matrix + " + LR_PRED + CH),
    "gover":    ("B", "PENDING", "", "", "infra-247", "the v2 matrix + " + LR_PRED),
    "e2":       ("B", "PENDING", "", "", "infra-247", "the v2 matrix + " + LR_PRED + CH),
    "e2sens":   ("B", "PENDING", "", "", "infra-247", "the v2 matrix + " + LR_PRED + CH),
    "cr":       ("B", "PENDING", "", "", "infra-247", "the v2 matrix"),
    "xk":       ("B", "PENDING", "", "", "infra-247", "the v2 matrix"),
    "prr":      ("B", "RULING", "", "", "tier3", "a fake-data readout: rerun on the v2 matrix, or carry as a dated v1 record (group D rule)"),
    "rsn":      ("B", "PENDING", "", "", "infra-247", "the v2 matrix"),
    # group C: the chain
    "g":        ("C", "PENDING", "", "", "infra-247", "the re-pointed chain + " + LR_PRED),
    "diag":     ("C", "PENDING", "", "", "infra-247", "as g"),
    "fup":      ("C", "PENDING", "", "", "infra-247", "as g"),
    "sens2":    ("C", "PENDING", "", "", "infra-247", "as g"),
    "g0":       ("C", "PENDING", "", "", "infra-247", "as g, in the generators' own definitions" + CH),
    "fboot":    ("C", "PENDING", "", "", "infra-247", "the re-pointed chain on the v2 matrix"),
    "f0":       ("C", "RULING", "", "", "tier3", "a fake-data readout: rerun on the v2 matrix, or carry (group D rule)"),
    "f0b":      ("C", "RULING", "", "", "tier3", "as f0; make_values_fived16.py's listed-truth check reads it"),
    "f1":       ("C", "RULING", "", "", "tier3", "as f0"),
}


def root() -> Path:
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         cwd=Path(__file__).resolve().parent)
    return Path(top.stdout.strip()) if top.returncode == 0 else Path(__file__).resolve().parents[2]


def v1_readouts() -> dict:
    """make_values_fived16.py's READOUTS, read as a module attribute (importing it runs nothing: main is guarded)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import make_values_fived16 as mvf
    return mvf.READOUTS


def problems(pins: dict, readouts: dict) -> list[str]:
    """Structural faults: a key make_values_fived16.py does not pin, a bad group or status, a BOUND row without its
    path and sha, an unbound row that names one, a CARRY row (needs a recorded ruling, so none is allowed yet)."""
    out = []
    for k, (grp, st, path, sha, owner, waits) in pins.items():
        if k not in readouts:
            out.append(f"{k}: not a make_values_fived16.py READOUTS key")
        if grp not in GROUPS:
            out.append(f"{k}: group {grp!r}")
        if st not in STATUSES:
            out.append(f"{k}: status {st!r}")
        if st == "BOUND" and not (path and len(sha) >= 8):
            out.append(f"{k}: BOUND without a path and an 8+ character sha256 prefix")
        if st != "BOUND" and (path or sha):
            out.append(f"{k}: {st} but names a path or sha")
        if st == "CARRY":
            out.append(f"{k}: CARRY needs a recorded ruling; none is recorded yet")
        if not owner or not waits:
            out.append(f"{k}: no owner or no waits-on")
        if "order3" in path or "order 3" in path:
            out.append(f"{k}: points at order 3's products (director 12-22: only Tune v1 comes from order 3)")
    return out


def status(pins: dict) -> int:
    counts = {s: 0 for s in STATUSES}
    for k, (grp, st, path, sha, owner, waits) in pins.items():
        counts[st] += 1
        if st != "BOUND":
            print(f"  {st:<7} {grp} {k:<8} {owner}: {waits}")
    summary = ", ".join(f"{s} {n}" for s, n in counts.items())
    unbound = len(pins) - counts["BOUND"]
    print(f"V2-PINS-FIVED16 :: {'NOT READY' if unbound else 'READY'} ({len(pins)} rows: {summary})")
    return 1 if unbound else 0


def self_test() -> int:
    readouts = v1_readouts()
    ok = True

    def expect(name, cond):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'ok  ' if cond else 'FAIL'} {name}")

    expect("the real table has no structural fault", not problems(V2_PINS, readouts))
    expect("groups A, B, C hold 10, 11 and 9 rows (STEPS67.md section 1)",
           [sum(1 for v in V2_PINS.values() if v[0] == g) for g in "ABC"] == [10, 11, 9])
    planted = {
        "a key the values script does not pin": {"nosuch": ("A", "PENDING", "", "", "x", "y")},
        "a BOUND row without a sha": {"g": ("C", "BOUND", "p.json", "", "x", "y")},
        "a PENDING row that names a path": {"g": ("C", "PENDING", "p.json", "", "x", "y")},
        "a CARRY row": {"h2": ("A", "CARRY", "", "", "x", "y")},
        "a row pointing at order 3": {"g": ("C", "BOUND", "eavail139/binding-order3/out/g.json", "abcdef12", "x", "y")},
        "a row with no owner": {"g": ("C", "PENDING", "", "", "", "y")},
    }
    for name, rows in planted.items():
        expect(f"refuses {name}", problems(rows, readouts))
    bound = {k: (v[0], "BOUND", f"v2/{k}.json", "12345678", v[4], v[5]) for k, v in V2_PINS.items()}
    expect("a fully bound table has no structural fault", not problems(bound, readouts))
    expect("a fully bound table is READY (status exits 0)", status(bound) == 0)
    expect("the real table is NOT READY (status exits 1)", status(V2_PINS) == 1)
    one_left = dict(bound, g=V2_PINS["g"])
    expect("one unbound row keeps the table NOT READY", status(one_left) == 1)
    print(f"V2-PINS-FIVED16 SELF-TEST :: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv) -> int:
    if argv[:1] == ["--self-test"]:
        return self_test()
    bad = problems(V2_PINS, v1_readouts())
    if bad:
        print("V2-PINS-FIVED16 :: FAIL (structural)\n  " + "\n  ".join(bad))
        return 2
    return status(V2_PINS)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
