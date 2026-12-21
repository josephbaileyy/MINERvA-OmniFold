"""KI-113 sizing items (2) and (4): value <-> receipt <-> text consistency checks (note-exec, 2026-12-21).

Runs AFTER item2_rpd.py and item4_cz.py, on the same inputs. It computes no physics number of its own and decides no
verdict; it checks that
  R  every input the drivers read is a file fs4's recv.json received, at the recorded sha256 and size, and at its pin
     where the run-2 stage table (tables/stage2.json) has one;
  V  each driver's out JSON passes its own controls, records the same input identities, and its UNFIXED readings equal
     the records the note prints from (fd_rpd.json R1 -> fig5_values.json -> Fig. 3; covariance_eavailW.npz);
  C  each printed claim that depends on a moved quantity is re-evaluated with the FIXED readings: HOLDS or FLIPS.
Record pins (fd_rpd.json, fig5_values.json) are read from check_sec4_receipts.py's own constants, never typed here.
Stdlib only, so it also runs where numpy is absent.

usage:
  check_items24.py records <repo>
      repo-side links only, no fetched data: fd_rpd R1 <-> fig5_values (the Fig. 3(b) bars), the stage-2 table <->
      fetch-group-c-rpd.tsv <-> SHA256SUMS.rpd_dumps pins, and KNOWN_ISSUES 113's printed C_stat sqrt-trace.
  check_items24.py full <repo> <recv_json> <data_root> <item2_json> <item4_json> <input_npz> <input_sha256>
      everything above plus R (re-hashes every received rpd/ and rb/ file under <data_root>), V and C.
  check_items24.py --self-test
exit: 0 every check passes (a claim may still FLIP: read the C lines), 1 a check failed, 2 usage or a missing file.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import re
import struct
import sys
import zipfile
from pathlib import Path

REBUILD = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
           "setA-completeness-20261212/rebuild")
STAGE2 = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
          "stage0fetch-20261212/tables/stage2.json")
SUMS = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/"
        "manifests/SHA256SUMS.rpd_dumps")
RECEIPTS = "docs/analysis-note/check_sec4_receipts.py"
STATE = "docs/orchestration/state"
RELEASE = "docs/analysis-note/release-package-20260922/covariance_eavailW.npz"
PL = ["1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P"]
EARLY = PL[:6]
N_RPD, N_RB = 396, 100


class Fail(Exception):
    pass


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def const(src: str, name: str) -> str:
    """A string constant NAME = "..." of check_sec4_receipts.py, read from its source."""
    m = re.search(rf'^{name} = "([^"]+)"$', src, re.M)
    if not m:
        raise Fail(f"{RECEIPTS} has no constant {name}")
    return m.group(1)


def npz_f8(path: Path, name: str) -> tuple[tuple[int, ...], list[float]]:
    with zipfile.ZipFile(path) as zf:
        raw = zf.read(f"{name}.npy")
    if raw[:6] != b"\x93NUMPY":
        raise Fail(f"{name}.npy is not an .npy array")
    hl, start = (struct.unpack("<H", raw[8:10])[0], 10) if raw[6] == 1 else (struct.unpack("<I", raw[8:12])[0], 12)
    h = ast.literal_eval(raw[start:start + hl].decode("latin1"))
    if h["descr"] not in ("<f8", "<i8") or h["fortran_order"]:
        raise Fail(f"{name}.npy is not a C-order <f8/<i8 array: {h}")
    n = math.prod(h["shape"])
    fmt = "<%d%s" % (n, "d" if h["descr"] == "<f8" else "q")
    return tuple(h["shape"]), list(struct.unpack(fmt, raw[start + hl:start + hl + 8 * n]))


# item2's C-REPRO bound and V2.2's: 1e-12 was set in advance and stopped run 1 (1C t -1.381e-12); relaxed afterwards
# to 1e-9 by director ruling KI113-ITEM2-REPRO-TOL-1221 amendments 1 and 2 (post hoc, disclosed in the PR).
REPRO_RTOL = 1e-9


def close(a: float, b: float, rtol: float) -> bool:
    return abs(a - b) <= rtol * abs(b)


# ------------------------------------------------------------------------------------------------ pure checks


def check_fig3_record(r1: dict, fig: dict) -> None:
    """Fig. 3(b)'s after-unfolding points and bars are 100 x RPD R1's t_X and sigma_X, so item (2) sizes exactly them."""
    for X in PL:
        if abs(fig["unfolded_t_pct"][X] - 100 * r1["t"][X]) > 1e-9:
            raise Fail(f"V2.3: fig5_values unfolded_t_pct[{X}] is not 100 x fd_rpd R1 t")
        if abs(fig["unfolded_sigma_pct"][X] - 100 * r1["sigma"][X]) > 1e-9:
            raise Fail(f"V2.3: fig5_values unfolded_sigma_pct[{X}] is not 100 x fd_rpd R1 sigma (bars are not R1's)")


def check_stage_table(stage: dict, tsv_rows: list[tuple[str, str, str]], sums: dict[str, str]) -> None:
    """The run-2 table's rpd group is fetch-group-c-rpd.tsv row for row, its 12 lat pins are SHA256SUMS.rpd_dumps', and
    its rb group is res_boot_1..100 with only res_boot_1 pinned."""
    rpd, rb = stage["groups"]["rpd"]["members"], stage["groups"]["rb"]["members"]
    if len(rpd) != N_RPD or len(tsv_rows) != N_RPD:
        raise Fail(f"R2: rpd group has {len(rpd)} members, the tsv {len(tsv_rows)}; want {N_RPD}")
    by_member = {m["member"]: m for m in rpd}
    for kind, pin, path in tsv_rows:
        m = by_member.get(path)
        if m is None:
            raise Fail(f"R2: tsv row {path} is not in the stage table")
        want = pin if kind == "input" else None
        if m["sha256"] != want:
            raise Fail(f"R4: stage table pin for {path} is {m['sha256']}, the tsv's {want}")
        if kind == "input" and sums.get(Path(path).name) != pin:
            raise Fail(f"R4: {Path(path).name}'s tsv pin differs from SHA256SUMS.rpd_dumps")
    if sorted(m["dest"] for m in rb) != sorted(f"rb/res_boot_{k}.npz" for k in range(1, N_RB + 1)):
        raise Fail("R2: rb group is not res_boot_1..100")
    pinned = [m["dest"] for m in rb if m["sha256"] is not None]
    if pinned != ["rb/res_boot_1.npz"]:
        raise Fail(f"R4: rb pins are {pinned}, want res_boot_1 only")


def check_ki113_sqrt_trace(ki: str) -> str:
    """KNOWN_ISSUES 113 prints C_stat's sqrt-trace; item4_cz.py's C-REPRO must reproduce that printed string."""
    rows = [l for l in ki.splitlines() if l.startswith("| 113 |")]
    if len(rows) != 1:
        raise Fail(f"KNOWN_ISSUES.md has {len(rows)} rows 113")
    m = re.search(r"its sqrt-trace (\d\.\d{4}e-\d+) is", rows[0])
    if not m:
        raise Fail("KNOWN_ISSUES 113 no longer prints C_stat's sqrt-trace in the form item4_cz.py checks")
    return m.group(1)


def check_recv(recv: dict, stage: dict, local_sha, local_size) -> dict[str, str]:
    """fs4's recv.json: a PASS (rpd/rb are loose groups; PARTIAL means unstaged files, and both drivers refuse on any
    missing one), every rpd/rb dest of the table received, each at its recorded sha256 and size here, and at its pin."""
    if recv.get("schema") != "stage0fetch-recv/1" or recv.get("verdict") != "PASS":
        raise Fail(f"R1: recv.json schema {recv.get('schema')!r} verdict {recv.get('verdict')!r}, want a PASS")
    for k in ("bad", "held_unpublished", "incomplete"):
        if recv.get(k):
            raise Fail(f"R1: recv.json carries {k}")
    got = {x["dest"]: x for x in recv["received"] if x["dest"].split("/")[0] in ("rpd", "rb")}
    table = {m["dest"]: m for g in ("rpd", "rb") for m in stage["groups"][g]["members"]}
    if set(got) != set(table):
        raise Fail(f"R2: received rpd/rb dests differ from the table: {sorted(set(table) ^ set(got))[:4]}")
    out = {}
    for d, x in sorted(got.items()):
        if table[d]["sha256"] is not None and x["sha256"] != table[d]["sha256"]:
            raise Fail(f"R4: {d} received at {x['sha256']}, pinned {table[d]['sha256']}")
        if local_size(d) != x["bytes"] or local_sha(d) != x["sha256"]:
            raise Fail(f"R3: {d} here differs from recv.json's sha256/bytes")
        out[d] = x["sha256"]
    return out


def check_item2(o: dict, r1: dict) -> list[str]:
    c = o["controls"]
    if c.get("C-INPUT", {}).get("playlists") != len(PL) or "C-REPRO" not in c:
        raise Fail("V2.1: item2 out JSON lacks C-INPUT for 12 playlists or C-REPRO")
    if c["C-REPRO"].get("rtol") != REPRO_RTOL:
        raise Fail(f"V2.1: item2 C-REPRO ran at rtol {c['C-REPRO'].get('rtol')}, not the ruled {REPRO_RTOL:g}")
    g = o["readings"]
    if g["playlists"] != PL:
        raise Fail("V2.1: item2 playlists are not 1A..1P in run order")
    for X in PL:
        if not (close(g["t"][X], r1["t"][X], REPRO_RTOL) and close(g["sigma_produced"][X], r1["sigma"][X], REPRO_RTOL)):
            raise Fail(f"V2.2: item2 unfixed t/sigma for {X} differ from fd_rpd.json R1")
    lines = ["C2a Fig. 3 caption ('persists at similar magnitude', 'largest in the middle run periods') and the 1L/1M "
             "ranking use t_X only, which the fix leaves unchanged (V2.2): HOLDS by construction"]
    flips = [X for X in EARLY if not abs(g["t"][X]) < 2 * g["sigma_fixed"][X]]
    lines.append("C2b records 'consistent with zero in the early playlists' (|t_X| < 2 sigma_X, check_sec4_receipts "
                 f"_rpd_playlists) with sigma_fixed: {'FLIPS for ' + ','.join(flips) if flips else 'HOLDS'}")
    lines.append("GAP2 Sec. 3.3's printed (rpd-s0 +- rpd-s0-sigma) is RPD stage 0 (sigma0 from the PA/PB period "
                 "replica pairs, fd_rpd.run_stage0), not an item2_rpd.py output: NOT SIZED here")
    return lines


def check_item4(o: dict, recv_sha: dict[str, str], ki_sqrt: str, rel_sigma: list[float], rel_rows: list[int]) -> list[str]:
    c = o["controls"]
    if c.get("C-PIN", {}).get("replicas") != N_RB or c.get("C-GRID") != "pass":
        raise Fail("V4.1: item4 C-PIN/C-GRID missing")
    if f"{c['C-REPRO']['sqrt_trace_unfixed']:.4e}" != ki_sqrt:
        raise Fail("V4.1: item4 unfixed sqrt-trace does not print as KNOWN_ISSUES 113's")
    if not c.get("C-UNITS", {}).get("max_rel_dev_of_replica_mean", 1.0) < 0.10:
        raise Fail("V4.1: item4 C-UNITS missing or not < 0.10")
    for k in range(1, N_RB + 1):
        if o["replica_sha256"][f"res_boot_{k}.npz"] != recv_sha.get(f"rb/res_boot_{k}.npz"):
            raise Fail(f"R5: item4 read res_boot_{k}.npz at a sha256 recv.json did not receive")
    g = o["readings"]
    if g["eavailW_rows_dense_index"] != rel_rows:
        raise Fail("V4.2: item4 row index differs from the release file's")
    if len(g["sigma_EW_released"]) != len(rel_sigma) or not all(
            close(a, b, 1e-12) for a, b in zip(g["sigma_EW_released"], rel_sigma)):
        raise Fail("V4.2: item4 sigma_EW_released differs from sqrt(diag) of the release file")
    return ["C4 no main-note number is computed from V_EW (Fig. 7: 'no reported uncertainty'); the shipped "
            "covariance_eavailW.npz and the records' V_EW identity row move only if the director rules the change "
            "material: verdict rule = the director's (see SKELETON.md)"]


# ------------------------------------------------------------------------------------------------ drivers


def load_records(repo: Path) -> dict:
    src = (repo / RECEIPTS).read_text()
    rec = {}
    for key, rel, pin in (("rpd", "measurement-paper/5d-community-20261024/fd/receipts-rpd/run/readout/fd_rpd.json",
                           "RPD_SHA"), ("fig", None, "FIG5_VALUES_SHA")):
        rel = rel or f"{const(src, 'FIG5_DIR')}/fig5_values.json"
        p = repo / STATE / rel
        if sha256(p) != const(src, pin):
            raise Fail(f"{rel} is not at check_sec4_receipts.py's {pin}")
        rec[key] = json.loads(p.read_text())
    rec["stage"] = json.loads((repo / STAGE2).read_text())
    rows = [l.split("\t") for l in (repo / REBUILD / "fetch-group-c-rpd.tsv").read_text().splitlines()[1:] if l]
    rec["tsv"] = [tuple(r) for r in rows]
    rec["sums"] = {Path(l.split()[1]).name: l.split()[0] for l in (repo / SUMS).read_text().splitlines() if l.strip()}
    rec["ki_sqrt"] = check_ki113_sqrt_trace((repo / "KNOWN_ISSUES.md").read_text())
    return rec


def records(repo: Path) -> dict:
    rec = load_records(repo)
    check_fig3_record(rec["rpd"]["R1"], rec["fig"])
    print("PASS V2.3 Fig. 3(b) after-unfolding points and bars = 100 x fd_rpd.json R1 t_X, sigma_X (12 playlists)")
    check_stage_table(rec["stage"], rec["tsv"], rec["sums"])
    print(f"PASS R2/R4 stage2.json rpd = fetch-group-c-rpd.tsv ({N_RPD} rows, 12 lat pins = SHA256SUMS.rpd_dumps); "
          f"rb = res_boot_1..{N_RB}, res_boot_1 pinned only")
    print("PASS KNOWN_ISSUES 113 prints C_stat's sqrt-trace in the form item4_cz.py's C-REPRO compares")
    return rec


def full(repo: Path, recv_p: Path, root: Path, j2: Path, j4: Path, inp: Path, inp_sha: str) -> None:
    rec = records(repo)
    recv = json.loads(recv_p.read_text())
    recv_sha = check_recv(recv, rec["stage"], lambda d: sha256(root / d), lambda d: (root / d).stat().st_size)
    print(f"PASS R1-R4 recv.json PASS; {len(recv_sha)} rpd/rb files re-hashed here = recorded sha256/bytes, pins hold")
    if sha256(inp) != inp_sha:
        raise Fail(f"R5: {inp.name} is not at the given sha256")
    print(f"PASS R5 item4 input {inp.name} sha256 = the given {inp_sha}")
    for line in check_item2(json.loads(j2.read_text()), rec["rpd"]["R1"]):
        print(line)
    print(f"PASS V2.1/V2.2 item2 controls; unfixed t, sigma = fd_rpd.json R1 (rtol {REPRO_RTOL:g}, ruled post hoc)")
    shp, V = npz_f8(repo / RELEASE, "C_eavailW")
    _, rows = npz_f8(repo / RELEASE, "row_index")
    sig = [math.sqrt(V[i * shp[1] + i]) for i in range(shp[0])]
    for line in check_item4(json.loads(j4.read_text()), recv_sha, rec["ki_sqrt"], sig, [int(r) for r in rows]):
        print(line)
    print("PASS V4.1/V4.2/R5 item4 controls; replica sha256 = recv.json; released sigma_EW and rows = the release file")


# ------------------------------------------------------------------------------------------------ self-test


def self_test() -> int:
    """Plant one defect per check on synthetic records; each must raise Fail, and the clean set must pass."""
    import copy
    r1 = {"t": {X: (0.001 if X in EARLY else 0.05) * (i + 1) for i, X in enumerate(PL)}, "sigma": {X: 0.004 for X in PL}}
    fig = {"unfolded_t_pct": {X: 100 * r1["t"][X] for X in PL}, "unfolded_sigma_pct": {X: 0.4 for X in PL}}
    tsv = [("input", f"{i:064x}", f"/x/dumps/lat_{X}.npz") for i, X in enumerate(PL)]
    tsv += [("truth", "", f"/x/truth/truth_{X}.npz") for X in PL]
    tsv += [("unfold", "", f"/x/unf/{k}.npz") for k in range(N_RPD - 24)]
    rpd = [{"member": p, "dest": "rpd/" + p[3:], "sha256": (pin if kind == "input" else None)} for kind, pin, p in tsv]
    rb = [{"member": f"/b/{k}", "dest": f"rb/res_boot_{k}.npz", "sha256": ("ab" * 32 if k == 1 else None)}
          for k in range(1, N_RB + 1)]
    stage = {"groups": {"rpd": {"members": rpd}, "rb": {"members": rb}}}
    sums = {f"lat_{X}.npz": f"{i:064x}" for i, X in enumerate(PL)}
    files = {m["dest"]: (m["sha256"] or hashlib.sha256(m["dest"].encode()).hexdigest(), 7) for m in rpd + rb}
    recv = {"schema": "stage0fetch-recv/1", "verdict": "PASS",
            "received": [{"dest": d, "sha256": s, "bytes": n} for d, (s, n) in files.items()]}
    lsha, lsize = (lambda d: files[d][0]), (lambda d: files[d][1])
    o2 = {"controls": {"C-INPUT": {"playlists": 12}, "C-REPRO": {"rtol": REPRO_RTOL}},
          "readings": {"playlists": PL, "t": dict(r1["t"]), "sigma_produced": dict(r1["sigma"]),
                       "sigma_fixed": {X: 0.004 for X in PL}}}
    ki = "| 113 | MEDIUM | ... its sqrt-trace 1.2345e-39 is 3.2% of ..."
    o4 = {"controls": {"C-PIN": {"replicas": 100}, "C-GRID": "pass", "C-REPRO": {"sqrt_trace_unfixed": 1.23451e-39},
                       "C-UNITS": {"max_rel_dev_of_replica_mean": 0.01}},
          "replica_sha256": {f"res_boot_{k}.npz": files[f"rb/res_boot_{k}.npz"][0] for k in range(1, N_RB + 1)},
          "readings": {"eavailW_rows_dense_index": [0, 1], "sigma_EW_released": [1.0, 2.0]}}

    def clean():
        check_fig3_record(r1, fig)
        check_stage_table(stage, tsv, sums)
        s = check_ki113_sqrt_trace(ki)
        rs = check_recv(recv, stage, lsha, lsize)
        a = check_item2(o2, r1)
        b = check_item4(o4, rs, s, [1.0, 2.0], [0, 1])
        return a, b

    a, _ = clean()
    if "HOLDS" not in a[1]:
        return print("SELF-TEST FAIL: clean C2b should HOLD") or 1
    plants = {
        "fig sigma": lambda: fig["unfolded_sigma_pct"].__setitem__("1G", 0.41),
        "fig t": lambda: fig["unfolded_t_pct"].__setitem__("1A", 0.0),
        "tsv pin": lambda: sums.__setitem__("lat_1C.npz", "f" * 64),
        "stage pin": lambda: rpd[30].__setitem__("sha256", "e" * 64),
        "rb pin": lambda: rb[5].__setitem__("sha256", "cd" * 32),
        "rb count": lambda: rb.pop(),
        "ki form": lambda: None,
        "recv partial": lambda: recv.__setitem__("verdict", "PARTIAL"),
        "recv bad": lambda: recv.__setitem__("bad", [{"dest": "rb/res_boot_2.npz"}]),
        "recv missing": lambda: recv["received"].pop(),
        "recv pin": lambda: (recv["received"][0].__setitem__("sha256", "9" * 64),   # file and receipt agree, pin does not
                             files.__setitem__(recv["received"][0]["dest"], ("9" * 64, 7))),
        "local sha": lambda: files.__setitem__("rb/res_boot_9.npz", ("1" * 64, 7)),
        "local size": lambda: files.__setitem__("rpd/truth/truth_1A.npz", (files["rpd/truth/truth_1A.npz"][0], 8)),
        "item2 playlists": lambda: o2["controls"]["C-INPUT"].__setitem__("playlists", 11),
        "item2 t": lambda: o2["readings"]["t"].__setitem__("1L", 0.5),
        "item2 sigma": lambda: o2["readings"]["sigma_produced"].__setitem__("1M", 0.0041),
        "item2 t 2e-9": lambda: o2["readings"]["t"].__setitem__("1C", r1["t"]["1C"] * (1 + 2e-9)),
        "item2 rtol": lambda: o2["controls"]["C-REPRO"].__setitem__("rtol", 1e-6),
        "item4 sqrt": lambda: o4["controls"]["C-REPRO"].__setitem__("sqrt_trace_unfixed", 1.2346e-39),
        "item4 units": lambda: o4["controls"]["C-UNITS"].__setitem__("max_rel_dev_of_replica_mean", 0.2),
        "item4 replica": lambda: o4["replica_sha256"].__setitem__("res_boot_50.npz", "2" * 64),
        "item4 rows": lambda: o4["readings"].__setitem__("eavailW_rows_dense_index", [1, 0]),
        "item4 sigma": lambda: o4["readings"]["sigma_EW_released"].__setitem__(1, 2.1),
    }
    base = copy.deepcopy((r1, fig, tsv, rpd, rb, sums, files, recv, o2, o4))
    killed = 0
    global_ki = ki
    for name, plant in plants.items():
        r1_, fig_, tsv_, rpd_, rb_, sums_, files_, recv_, o2_, o4_ = copy.deepcopy(base)
        r1.clear(); r1.update(r1_); fig.clear(); fig.update(fig_); tsv[:] = tsv_; sums.clear(); sums.update(sums_)
        files.clear(); files.update(files_); recv.clear(); recv.update(recv_); o2.clear(); o2.update(o2_)
        o4.clear(); o4.update(o4_); rpd[:] = rpd_; rb[:] = rb_
        stage["groups"]["rpd"]["members"], stage["groups"]["rb"]["members"] = rpd, rb
        ki = global_ki.replace("sqrt-trace 1.2345e-39 is", "sqrt-trace is") if name == "ki form" else global_ki
        plant()
        try:
            clean()
        except (Fail, KeyError):
            killed += 1
        else:
            print(f"SELF-TEST FAIL: planted '{name}' passed")
    ki = global_ki
    o2_flip = copy.deepcopy(base[8])
    o2_flip["readings"]["sigma_fixed"]["1A"] = 0.004
    o2_flip["readings"]["t"]["1A"] = r1["t"]["1A"] = 0.009
    if "FLIPS for 1A" not in check_item2(o2_flip, r1)[1]:
        print("SELF-TEST FAIL: C2b did not report the planted flip")
        return 1
    print(f"SELF-TEST {'PASS' if killed == len(plants) else 'FAIL'}: {killed}/{len(plants)} planted defects caught; "
          "clean set passes; C2b flip reported")
    return 0 if killed == len(plants) else 1


def main(argv: list[str]) -> int:
    try:
        if argv == ["--self-test"]:
            return self_test()
        if len(argv) == 2 and argv[0] == "records":
            records(Path(argv[1]))
            return 0
        if len(argv) == 8 and argv[0] == "full":
            full(*(Path(a) for a in argv[1:7]), argv[7])
            return 0
    except Fail as exc:
        print(f"FAIL {exc}")
        return 1
    except FileNotFoundError as exc:
        print(f"MISSING {exc}")
        return 2
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
