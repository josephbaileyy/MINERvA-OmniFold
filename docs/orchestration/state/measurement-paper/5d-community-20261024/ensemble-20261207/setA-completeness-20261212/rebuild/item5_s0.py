"""KI-113 item (5): RPD stage 0's s0/sigma0 (Sec. 3.3, sec3_strategy.tex:114) and five_b_block's replica-noise
expectation Cn, rebuilt with KI-113-fixed period replicas (note-exec, 2026-12-21; DIR-RULING-KI113-ITEM5-1221, spec by
ibu-chi; ibu-chi gates).

Stage 0 (nd-unfolding/fd_rpd.py:501-520): D_P[b] = regions(x_P[b]) / regions(t_P); s0 = step(D_PB[-], D_PA[-]); the
pairs are step(D_PB[BOOT_PB[k]], D_PA[BOOT_PA[k]]) for k = 0..9; sigma0 = sqrt(mean_k (pair_k - s0)^2); the branch is
fd_rpd.stage0_branch. five_b_block (fd_rpd.py:1087-1108) is CALLED, not re-derived: its five_b() is given this
driver's products, so its own reference check (C against the committed C_PL5D_rel, rtol 1e-9) runs unchanged. C uses
centrals only, so the fix cannot move it. Cn, the replica-noise expectation, moves.

Fix: x_fixed = rebuild_lib.fixed_product(replica, Input(lat_<P>, pin)), each period's replicas on ITS OWN lat_<P>.
Centrals (b = -) have no bootstrap and are read unfixed (s1_assemble.xs); they are never passed to the fix.

Controls before any fixed number (on failure: Refused, nothing written):
  C-INPUT  every file at its pin.
           - Unfolds and truths: 5B's preserve/INVENTORY.sha256, the single pin source (spec addendum); stage0.json's 25
             staged digests equal it (a test asserts this).
           - lat_<P> and lat_<P>_bkg: 5B's check receipt, files.lat_npz and files.lat_bkg.
           - Every unfold's meta is s5p-numerics/1, construction data, at its own bootstrap_seed, with input_npz_sha256
             and bkg_dump_sha256 equal to its period's pins (fd_ct_periods.py:161-162). fixed_product does not read bkg.
  C-REPRO  UNFIXED: s0, sigma0, branch and all 10 replica_pair_steps equal stage0.json (rtol 1e-12); C equals the
           committed C_PL5D_rel (five_b_block's own check); fd_rpd.json's readout stage0 equals stage0.json.
Printed check: make_values_fived16.py:627 prints f"{100*s0:.2f}", f"{100*sigma0:.2f}", f"{s0/sigma0:.1f}" from
fd_rpd.json's stage0 and asserts SEES (:622). Here the "printed" strings are those formats applied to the unfixed
stage 0, whose identity with fd_rpd.json's stage0 is checked above. The values*.tex files are not read (note-exec read
ban). The fixed strings are reported, with whether each changed and whether the branch is still SEES.

PARTIAL: PA and PB are required, and any missing PA/PB file is refused. If any PC file is missing, the stage 0 result
(PA/PB only) is still written, five_b is marked NOT SIZED, and the missing files are named.

usage: item5_s0.py <repo> <e_dir> <out_json>   (<e_dir> holds unf/<P>/5b_<P>_b<b>_j-.npz, truth/truth_<P>.npz,
       dumps/lat_<P>.npz and dumps/lat_<P>_bkg.npz, located by name)
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild_lib as L  # noqa: E402

MP = "docs/orchestration/state/measurement-paper/5d-community-20261024"
STAGE0 = f"{MP}/fd/receipts-rpd/run/stage0.json"
RPD_READOUT = f"{MP}/fd/receipts-rpd/run/readout/fd_rpd.json"
INVENTORY = f"{MP}/fd/receipts-ct/5b/run/preserve/INVENTORY.sha256"
PERS = ("PA", "PB", "PC")
RTOL = 1e-12


def load_fd(repo: Path):
    sys.path.insert(0, str(repo / "nd-unfolding"))
    import fd_rpd  # noqa: E402
    return fd_rpd


# ---------------------------------------------------------------------------------------------- arithmetic


def stage0(R, D: dict) -> dict:
    """D[P][b] = (L, H) double ratios. fd_rpd.py:506-510, with fd_rpd's own step and stage0_branch."""
    s0 = R.step(D["PB"][None], D["PA"][None])
    pairs = [R.step(D["PB"][bb], D["PA"][ba]) for ba, bb in zip(R.cp.BOOT["PA"], R.cp.BOOT["PB"])]
    sig0 = float(np.sqrt(np.mean(np.square(np.array(pairs) - s0))))
    return {"s0": s0, "sigma0": sig0, "z": s0 / sig0 if sig0 > 0 else None, "branch": R.stage0_branch(s0, sig0),
            "replica_pair_steps": pairs}


def double_ratios(grid, prod: dict) -> dict:
    T = {P: grid.regions(prod[P]["t"]) for P in ("PA", "PB")}
    return {P: {b: grid.regions(x) / T[P] for b, x in prod[P]["x"].items()} for P in ("PA", "PB")}


def five_b_block(R, grid, prod: dict, repo: Path) -> tuple[np.ndarray, np.ndarray]:
    """fd_rpd.five_b_block itself, with its five_b() returning these products (and its reference check intact)."""
    saved = R.five_b
    R.five_b = lambda a, g, control, pers=PERS: {P: {"x": prod[P]["x"], "t": prod[P]["t"]} for P in pers}
    try:
        return R.five_b_block(types.SimpleNamespace(deploy=repo), grid)
    except R.f0.Stop as e:
        raise L.Refused(f"C-REPRO: five_b_block refused: {e}") from None
    finally:
        R.five_b = saved


def repro_stage0(u: dict, s0rec: dict) -> None:
    """C-REPRO: the unfixed stage 0 equals stage0.json (s0, sigma0, the 10 pairs at rtol 1e-12; the branch exactly)."""
    want = [s0rec["s0"], s0rec["sigma0"], *s0rec["replica_pair_steps"]]
    got = [u["s0"], u["sigma0"], *u["replica_pair_steps"]]
    if len(got) != len(want) or not np.allclose(got, want, rtol=RTOL, atol=0) or u["branch"] != s0rec["branch"]:
        raise L.Refused(f"C-REPRO: unfixed stage 0 {got[:2]} {u['branch']} vs stage0.json {want[:2]} {s0rec['branch']}")


def printed(s: dict) -> dict:
    """make_values_fived16.py:627's formats."""
    return {"rpd-s0": f"{100 * s['s0']:.2f}", "rpd-s0-sigma": f"{100 * s['sigma0']:.2f}",
            "rpd-s0-z": f"{s['s0'] / s['sigma0']:.1f}"}


def cn_summary(cn0: np.ndarray, cn1: np.ndarray, c: np.ndarray) -> dict:
    r = np.diag(cn1) / np.diag(cn0)
    return {"diag_ratio": {"min": float(r.min()), "median": float(np.median(r)), "max": float(r.max())},
            "trace_ratio": float(np.trace(cn1) / np.trace(cn0)),
            "trCn_over_trC": {"unfixed": float(np.trace(cn0) / np.trace(c)), "fixed": float(np.trace(cn1) / np.trace(c))}}


# ---------------------------------------------------------------------------------------------- inputs


def check_pin(path: Path, pin: str, what: str) -> str:
    got = L.sha256(path)
    if got != pin:
        raise L.Refused(f"C-INPUT: {what} {path.name} sha256 {got} is not its pin {pin}")
    return got


def inventory(repo: Path) -> dict:
    """5B's INVENTORY.sha256 by basename (unique there)."""
    rows = [l.split() for l in (repo / INVENTORY).read_text().splitlines() if l.strip()]
    pins = {Path(r[1]).name: r[0] for r in rows}
    if len(pins) != len(rows):
        raise L.Refused("INVENTORY.sha256 basenames are not unique")
    return pins


def check_unfold_meta(path: Path, b, lat_pin: str, bkg_pin: str) -> None:
    m = L.product_meta(path)
    if (m.get("schema"), m.get("construction"), m.get("input_npz_sha256"), m.get("bkg_dump_sha256")) != (
            "s5p-numerics/1", "data", lat_pin, bkg_pin):
        raise L.Refused(f"C-INPUT: {path.name} meta is not an s5p-numerics/1 data unfold of lat {lat_pin} / bkg {bkg_pin}")
    mb = m.get("bootstrap_seed")
    if (None if mb in (None, "None") else int(mb)) != b:
        raise L.Refused(f"C-INPUT: {path.name} meta bootstrap_seed {mb!r} is not {b!r}")


def read_truth(path: Path, lat_pin: str) -> np.ndarray:
    with np.load(path, allow_pickle=False) as z:
        m = json.loads(str(z["meta_json"]))
        t = np.asarray(z["xsec_flat"], float)
    if (m.get("schema"), m.get("npz_sha256")) != ("s5p-mc-truth-pred/1", lat_pin):   # as fd_rpd.read_truth:430-431
        raise L.Refused(f"C-INPUT: {path.name} is not the MC truth of lat pin {lat_pin}")
    return t


def index_files(edir: Path) -> dict:
    """Every *.npz under e_dir by basename. A basename seen twice is refused, with its paths named, so the file that
    fed the result is never an unrecorded choice (fs4's cross-check copies; ibu-chi's gate, 2026-12-21)."""
    found: dict = {}
    for q in sorted(edir.rglob("*.npz")):
        if q.name in found:
            raise L.Refused(f"C-INPUT: {q.name} occurs twice: {found[q.name]} and {q}")
        found[q.name] = q
    return found


def period_files(R, P) -> list[str]:
    return ([f"lat_{P}.npz", f"lat_{P}_bkg.npz", f"truth_{P}.npz"]
            + [f"5b_{P}_b{'-' if b is None else b}_j-.npz" for b in (None, *R.cp.BOOT[P])])


def load_products(R, repo: Path, edir: Path, fix) -> tuple[dict, dict, dict, list]:
    """prod_unfixed, prod_fixed, input record, missing PC files. `fix(path, P)` returns a replica's fixed xsec_flat;
    centrals never reach it. A missing PA/PB file is refused; if a PC file is missing, PC is left out and named."""
    inv = inventory(repo)
    found = index_files(edir)
    missing_pc = [n for n in period_files(R, "PC") if n not in found]
    p0, p1, rec = {}, {}, {}
    for P in PERS:
        miss = [n for n in period_files(R, P) if n not in found]
        if miss and P != "PC":
            raise L.Refused(f"C-INPUT: {P} files not fetched: {miss[:4]}")
        if miss:
            continue
        files = R.check_5b(repo, P)["files"]
        lat_pin, bkg_pin = files["lat_npz"][1], files["lat_bkg"][1]
        rec[f"lat_{P}.npz"] = check_pin(found[f"lat_{P}.npz"], lat_pin, "5B lat_npz")
        rec[f"lat_{P}_bkg.npz"] = check_pin(found[f"lat_{P}_bkg.npz"], bkg_pin, "5B lat_bkg")
        tn = f"truth_{P}.npz"
        if tn not in inv:
            raise L.Refused(f"C-INPUT: INVENTORY has no pin for {tn}")
        rec[tn] = check_pin(found[tn], inv[tn], "INVENTORY")
        t = read_truth(found[tn], lat_pin)
        x0, x1 = {}, {}
        for b in (None, *R.cp.BOOT[P]):
            n = f"5b_{P}_b{'-' if b is None else b}_j-.npz"
            if n not in inv:
                raise L.Refused(f"C-INPUT: INVENTORY has no pin for {n}")
            rec[n] = check_pin(found[n], inv[n], "INVENTORY")
            check_unfold_meta(found[n], b, lat_pin, bkg_pin)
            x0[b] = R.sa.xs(found[n])
            x1[b] = x0[b] if b is None else fix(found[n], P)
        p0[P], p1[P] = {"x": x0, "t": t}, {"x": x1, "t": t}
    return p0, p1, rec, missing_pc


# ---------------------------------------------------------------------------------------------- driver


def main(argv: list[str]) -> int:
    repo, edir, out = Path(argv[0]), Path(argv[1]), argv[2]
    R = load_fd(repo)
    s0rec = json.loads((repo / STAGE0).read_text())
    ro = json.loads((repo / RPD_READOUT).read_text())["stage0"]
    if (ro["branch"], ro["s0"], ro["sigma0"]) != (s0rec["branch"], s0rec["s0"], s0rec["sigma0"]):
        raise L.Refused("C-REPRO: fd_rpd.json's stage0 is not stage0.json's")
    grid = R.Grid(repo / "nd-unfolding/pv-ladder/readouts/h2_definition.json")
    inputs: dict = {}
    found = index_files(edir)                    # the same unique index load_products builds

    def fix(path, P):
        if P not in inputs:
            inputs[P] = L.Input(found[f"lat_{P}.npz"], R.check_5b(repo, P)["files"]["lat_npz"][1])
        return L.fixed_product(path, inputs[P])[0]

    p0, p1, rec, missing_pc = load_products(R, repo, edir, fix)
    u = stage0(R, double_ratios(grid, p0))
    repro_stage0(u, s0rec)
    f = stage0(R, double_ratios(grid, p1))
    if missing_pc:
        fb = {"NOT SIZED": "PC files missing", "missing": missing_pc}
        c_ctl = "not run: PC missing (five_b NOT SIZED)"
    else:
        c0, cn0 = five_b_block(R, grid, p0, repo)
        c1, cn1 = five_b_block(R, grid, p1, repo)
        if not np.array_equal(c0, c1):
            raise L.Refused("C uses centrals only, yet it moved: a central reached the fix")
        fb, c_ctl = cn_summary(cn0, cn1, c0), "five_b_block reference check (rtol 1e-9) passed"
    pu, pf = printed(u), printed(f)
    res = {
        "schema": "ki113-item5-s0/1", "ruling": "DIR-RULING-KI113-ITEM5-1221",
        "inputs_sha256": rec,
        "controls": {"C-INPUT": "pass", "C-REPRO": {"stage0": f"s0, sigma0, branch, 10 pairs = stage0.json rtol {RTOL}",
                                                  "C": c_ctl,
                                                  "fd_rpd_readout_stage0": "= stage0.json"}},
        "stage0": {"s0": u["s0"], "sigma0_unfixed": u["sigma0"], "sigma0_fixed": f["sigma0"],
                   "z_unfixed": u["z"], "z_fixed": f["z"], "branch_unfixed": u["branch"], "branch_fixed": f["branch"],
                   "pairs_unfixed": u["replica_pair_steps"], "pairs_fixed": f["replica_pair_steps"],
                   "s0_fixed_equals_unfixed": f["s0"] == u["s0"]},
        "five_b": fb,
        "printed": {"unfixed": pu, "fixed": pf, "changed": {k: pu[k] != pf[k] for k in pu},
                    "fixed_branch_SEES": f["branch"] == "SEES"},
        "fix": {P: {"lat_sha256": inputs[P].sha} for P in inputs},
        "code_sha256": {n: L.sha256(p) for n, p in (("item5_s0.py", Path(__file__)), ("rebuild_lib.py", HERE / "rebuild_lib.py"),
                                                    ("fd_rpd.py", repo / "nd-unfolding/fd_rpd.py"),
                                                    ("fd_ct_periods.py", repo / "nd-unfolding/fd_ct_periods.py"),
                                                    ("s1_assemble.py", repo / "nd-unfolding/s1_assemble.py"),
                                                    ("h2_definition.json",
                                                     repo / "nd-unfolding/pv-ladder/readouts/h2_definition.json"))},
        "argv": ["item5_s0.py", *argv],
    }
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({"stage0": {k: res["stage0"][k] for k in ("sigma0_unfixed", "sigma0_fixed", "branch_fixed")},
                      "printed": res["printed"], "five_b": res["five_b"]}, indent=1))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1:]))
