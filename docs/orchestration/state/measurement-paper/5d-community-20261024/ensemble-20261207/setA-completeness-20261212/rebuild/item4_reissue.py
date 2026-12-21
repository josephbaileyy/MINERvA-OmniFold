"""Item (4): PREPARE the reissued release covariance_eavailW.npz with C_Z's KI-113-fixed stat block (note-exec,
2026-12-21). PREPARED, NOT PUBLISHED. Reissuing the deposited file is a PUBLISH act for Joseph; the director routes it
through desk once ibu-chi has gated the PR. This driver writes a candidate file and its receipt and nothing else.

C_stat enters C_Z additively (item4_cz.py docstring; z_assembly.py:4), so the release's V_EW = M C_Z M^T becomes
V_EW + dV, where dV = M (C_stat_fixed - C_stat_produced) M^T. dV is recomputed here exactly as item4_cz.py and item4_rule.py
compute it, from the same replicas, the same input and the same projection. This is a third computation, cross-checked
against both:
  X1  every replica's sha256 = item4_cz.json's replica_sha256 (= recv.json, check_items24 R5);
  X2  sqrt(diag(V_EW + dV)) = item4_cz.json sigma_EW_fixed (rtol 1e-12);
  X3  ||dV||_F/||V||_F, min eig and trace of V_EW + dV = item4_rule.json's (rtol 1e-12); PSD by the ruled threshold;
  X4  item4_rule.json's verdict is "material" (DIR-RULING-KI113-ITEM4-RULE-1221: beyond the floor = reissue). Otherwise
      the driver refuses: there is nothing to reissue.
The candidate keeps the shipped file's layout: the same three members, in the same order (C_eavailW, row_index,
cv_marginal), the same dtypes and shapes, deflate-compressed. row_index and cv_marginal are copied unchanged, and only
C_eavailW changes. After writing, the candidate is reloaded and checked member by member (W1-W3). Caveat carried in the
receipt: the floor behind the verdict was measured at seed 1 only (OI-160 REPORT not citable for other seeds).

usage: item4_reissue.py <repo> <boot_dir> <input_npz> <input_sha256> <item4_json> <item4_rule_json> <out_dir>
       writes <out_dir>/covariance_eavailW.npz and <out_dir>/REISSUE.json, and refuses to overwrite either.
"""
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import item4_rule as IR  # noqa: E402
import rebuild_lib as L  # noqa: E402

AXES = IR.AXES
SHIPPED = "docs/analysis-note/release-package-20260922/covariance_eavailW.npz"
SHIPPED_SHA = "94679d6dcdf1ff25af739354a12b69b95f8bf110bda1eb0c60ffffde983009e8"   # release README.md:76
MEMBERS = ("C_eavailW", "row_index", "cv_marginal")
STATUS = ("PREPARED, NOT PUBLISHED: reissuing the deposited covariance_eavailW.npz is a publish act for Joseph, "
          "routed by the director through desk after ibu-chi's gate")


def write_candidate(shipped: Path, Vf: np.ndarray, out: Path) -> dict:
    """Write the shipped file with C_eavailW replaced by Vf, then reload and verify. Returns the W-check record."""
    with zipfile.ZipFile(shipped) as z:
        names = [i.filename for i in z.infolist()]
    if names != [f"{m}.npy" for m in MEMBERS]:
        raise L.Refused(f"shipped members {names} are not {MEMBERS}")
    with np.load(shipped, allow_pickle=False) as z:
        old = {m: z[m] for m in MEMBERS}
    if Vf.shape != old["C_eavailW"].shape or Vf.dtype != old["C_eavailW"].dtype:
        raise L.Refused("candidate C_eavailW shape/dtype differs from the shipped one")
    if not np.array_equal(Vf, Vf.T):
        raise L.Refused("candidate C_eavailW is not exactly symmetric")
    if out.exists():
        raise L.Refused(f"{out} exists: no overwrite")
    np.savez_compressed(out, C_eavailW=Vf, row_index=old["row_index"], cv_marginal=old["cv_marginal"])
    with zipfile.ZipFile(out) as z:
        got_names = [i.filename for i in z.infolist()]
    with np.load(out, allow_pickle=False) as z:
        new = {m: z[m] for m in z.files}
    w = {"W1_members_in_order": got_names == names,
         "W2_unchanged_members_identical": all(np.array_equal(new[m], old[m]) and new[m].dtype == old[m].dtype
                                               for m in ("row_index", "cv_marginal")),
         "W3_C_eavailW_is_the_candidate": bool(np.array_equal(new["C_eavailW"], Vf)
                                              and new["C_eavailW"].dtype == Vf.dtype)}
    if not all(w.values()):
        out.unlink()
        raise L.Refused(f"reloaded candidate failed {[k for k, v in w.items() if not v]}; removed")
    return w


def main(argv: list[str]) -> int:
    repo, bdir, inp_path, inp_sha = Path(argv[0]), Path(argv[1]), argv[2], argv[3]
    j4, jr, odir = Path(argv[4]), Path(argv[5]), Path(argv[6])
    sys.path.insert(0, str(repo / "nd-unfolding"))
    import project_cov_nd as P  # noqa: E402
    o4, orule = json.loads(j4.read_text()), json.loads(jr.read_text())
    if orule.get("verdict") != "material":
        raise L.Refused(f"X4: item4_rule verdict is {orule.get('verdict')!r}, not 'material': nothing to reissue")
    shipped = repo / SHIPPED
    if L.sha256(shipped) != SHIPPED_SHA:
        raise L.Refused(f"{SHIPPED} is not at the released sha256")
    out_npz, out_json = odir / "covariance_eavailW.npz", odir / "REISSUE.json"
    if out_npz.exists() or out_json.exists():
        raise L.Refused(f"{odir} already holds a candidate: no overwrite")
    found = L.index_unique(bdir, "res_boot_*.npz")   # a duplicate basename is refused
    want = [f"res_boot_{k}.npz" for k in range(1, 101)]
    if [n for n in want if n not in found]:
        raise L.Refused("X1: replicas missing")
    for n in want:
        if L.sha256(found[n]) != o4["replica_sha256"][n]:
            raise L.Refused(f"X1: {n} is not the file item4_cz.py read")
    inp = L.Input(inp_path, inp_sha)
    X0, X1 = [], []
    for n in want:
        with np.load(found[n], allow_pickle=True) as z:
            y, b = np.asarray(z["xsec_flat"], float), int(z["seed"])
        X0.append(y)
        X1.append(y * inp.ratio(b))
    X0, X1 = np.array(X0), np.array(X1)
    with np.load(shipped, allow_pickle=False) as rel:
        V = np.asarray(rel["C_eavailW"], float)
        row_index = np.asarray(rel["row_index"], np.int64)
    dst_shape = (len(P.AXIS_EDGES["eavail"]) - 1, len(P.AXIS_EDGES["W"]) - 1)
    dst_index_of = -np.ones(int(np.prod(dst_shape)), np.int64)
    dst_index_of[row_index] = np.arange(row_index.size)
    M, dropped = P.build_projection(list(AXES), ["eavail", "W"], np.arange(inp.ncell), inp.shape, dst_shape,
                                    dst_index_of)
    if dropped:
        raise L.Refused(f"projection dropped {dropped} source cells")
    M = np.asarray(M.todense() if hasattr(M, "todense") else M, float)
    dV = np.cov(X1 @ M.T, rowvar=False, ddof=1) - np.cov(X0 @ M.T, rowvar=False, ddof=1)
    m = IR.metrics(V, dV)
    if not np.allclose(m["sigma_fixed"], np.asarray(o4["readings"]["sigma_EW_fixed"], float), rtol=1e-12, atol=0):
        raise L.Refused("X2: sigma_EW_fixed differs from item4_cz.py's")
    for k in ("frobenius_ratio", "min_eig", "trace"):
        if not np.isclose(m[k], orule[k], rtol=1e-12, atol=0):
            raise L.Refused(f"X3: {k} {m[k]!r} differs from item4_rule.py's {orule[k]!r}")
    if not m["psd"]:
        raise L.Refused("X3: V_EW + dV fails the ruled PSD threshold")
    Vf = V + dV
    odir.mkdir(parents=True, exist_ok=True)
    w = write_candidate(shipped, Vf, out_npz)
    rec = {
        "status": STATUS,
        "rulings": ["DIR-RULING-KI113-ITEM4-RULE-1221", "DIR-RULING-KI113-ITEM4-FLOOR-1221", "DIR-RULING-KI113-24-KEEP-1220"],
        "shipped": {"path": SHIPPED, "sha256": SHIPPED_SHA},
        "candidate": {"file": out_npz.name, "sha256": L.sha256(out_npz), "bytes": out_npz.stat().st_size,
                      "changed_member": "C_eavailW", "unchanged_members": ["row_index", "cv_marginal"]},
        "checks": {"X1_replicas_as_item4_cz": True, "X2_sigma_EW_fixed_rtol_1e-12": True,
                   "X3_metrics_as_item4_rule_rtol_1e-12": True, "X3_psd": m["psd"], "X4_verdict": orule["verdict"], **w},
        "readings": {"max_rel_dsigma": float(m["rd"].max()), "frobenius_ratio": m["frobenius_ratio"],
                     "min_eig": m["min_eig"], "psd_threshold": m["psd_threshold"],
                     "sigma_EW_shipped": m["sigma"].tolist(), "sigma_EW_candidate": m["sigma_fixed"].tolist()},
        "caveat": IR.CAVEAT,
        "inputs": {"item4_json_sha256": L.sha256(j4), "item4_rule_json_sha256": L.sha256(jr), "input_npz_sha256": inp_sha},
        "code_sha256": {n: L.sha256(HERE / n) for n in ("item4_reissue.py", "item4_rule.py", "rebuild_lib.py")},
        "argv": ["item4_reissue.py", *argv],
    }
    json.dump(rec, open(out_json, "w"), indent=1)
    print(json.dumps({"status": STATUS, "candidate": rec["candidate"], "checks": rec["checks"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
