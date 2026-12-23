#!/usr/bin/env python3
"""V2-PROJ, the independent check on the real files: my own reader, then the arithmetic of v2_projection_check_run.views.

    python3 v2_projection_check_read.py replay  --files DIR
    python3 v2_projection_check_read.py set     --tsv files.tsv --name SET --root UNPACKED
    python3 v2_projection_check_read.py read    --inputs INPUTS.json --expect-inputs-sha256 SHA
    python3 v2_projection_check_read.py published
    python3 v2_projection_check_read.py compare --check DIR --expect-check-sha256 SHA --theirs DIR --out NEW.json
    python3 v2_projection_check_read.py measure --inputs INPUTS.json --expect-inputs-sha256 SHA --theirs DIR --out NEW_DIR

``replay``: version 1's 205 values and shares, from version 1's files only. ``set`` and ``read`` open version-2 files and print
counts, shapes and digest checks: no value of a member and no projected value. ``measure`` refuses without the director's
committed line "V2-PROJ FIRST NUMBER GO"; it compares every array with the ones in DIR, ens-build's output, at the limits of
independent-check/README.md, and exits 3 if one is over. ``published`` reads MINERvA's result, its low-recoil table, the separate
2D result and the 2D IBU, and prints counts only. ``compare`` takes ``measure``'s output (--check, with the sha256 of its check.json),
computes the comparisons of declaration sections 5, 6 and 6a, and compares them with v2_projection_compare.py's three files.

INPUTS.json is the one that v2_projection.py reads (``v2-projection-inputs/1``). The reading code here follows FORMAT.md, the
declaration and the files themselves; nothing is imported from v2_projection.py or from the version-2 assembler. A missing
class, a wrong number of members or a file that is not at its pin is a STOP.

MEASURES: arithmetic on the declared products. CANNOT AUTHORIZE: a release, coverage, any claim.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parent
sys.path.insert(0, str(ND))
import v2_projection_check as V  # noqa: E402
import v2_projection_check_run as R  # noqa: E402

need, Stop = V.need, V.Stop
REPO = ND.parent
GO_LINE = "V2-PROJ FIRST NUMBER GO"
KEYS = {"schema", "definition", "first_number_go", "replay", "empty", "assembly", "central", "cresp", "run_periods", "truths", "models",
        "model_label", "inflation", "completeness_ruling"}
N_STAT = 2000
NORMALIZATION = 0.014                                                # as version 1: 1.4%, exactly
OTHER_SEEDS, SEED_REPLICAS, STAT_SEED = (45, 48, 51, 54), 20, 42
# the declaration's pin table
CENTRAL_UNION = "72568b595bf1690927a43d725b6acce44bd3456c27e14df75015113bf68fad16"
WEIGHTS = "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5"
TABLE = "a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e"
INPUT_NPZ = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"
V1 = {"weights.npz": "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6",
      "constants.npz": "d2aac0664f8677b29414a0be9cfdf570af54f3df80a851297ccef21ebdf98e01",
      "constants.json": "8f009d828163161418e94997428c80a8c723fa3a015fcb63165861aa3312c3aa"}
RECORD = "docs/orchestration/state/proj5d-published-r2-20261210/"
V1_VALUES = (RECORD + "proj5d-out.json", "e380ea7efe7cc4c66190141a09ffc2dd07fe863da0a161c6b0c09cc1df69c2d1")
V1_SHARES = (RECORD + "sentinel-out.json", "939f5fa564d0220792500e44042f5061fd0c237d4aa57a96ffbed9179bafcc80")
# the 38 bands and their numbers of universes (FORMAT.md section 3)
BANDS = {"Flux": 100, "2p2h": 3, **dict.fromkeys(R.DETECTOR, 2), **dict.fromkeys(
    "AGKYxF1pi AhtBY BhtBY CCQEPauliSupViaKF CV1uBY CV2uBY EtaNCEL FrAbs_N FrAbs_pi FrCEx_N FrCEx_pi FrElas_N FrElas_pi FrInel_N FrPiProd_N "
    "FrPiProd_pi HighQ2 LowQ2 MaCCQE MaNCEL MaRES MFP_N MFP_pi MvRES NormDISCC NormNCRES RDecBR1gamma Rvn1pi Rvn2pi Rvp2pi "
    "Theta_Delta2Npi VecFFCCQEshape".split(), 2)}
# the published files, at the declaration's pins
T1 = "docs/orchestration/state/ibu-chi2-20261123/tier1/"
PUBLISHED = {"minerva": ("docs/orchestration/state/precharge-20261125/inputs/replay/release.root", "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3"),
             "low_recoil": ("3d-unfolding/genie/ascencio_2110.13372_supplemental.txt", "748afa9235f7e06b6415f213109106011ea6afa70ba8738d30e90c78a2fbde5a"),
             "separate_2d": (T1 + "units/e/er.root", "5171c7b8ecacda6090e242349dd622218c1c38885c60ef8b91027033a8c4b780"),
             "ibu_2d": (T1 + "signed/signed_data.npz", "d2b7013ad2c3ca883cf639585ac3661ff52d291db32f770087599b82728a30c1")}
IBU_ITERATIONS = 10
AREA = np.outer(np.diff(V.PUB_PT), np.diff(V.PUB_PZ))
SPLIT = (0.7, 4.5, 0.8, 2.0, 1.8)                                    # the H2 boxes: two bins per axis
MODEL_TSV = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/{}/files.tsv"
FINE_SHAPE = tuple(e.size - 1 for e in V.FINE)


# --------------------------------------------------------------------------------------------------------- the files

def digest(raw) -> str:
    return hashlib.sha256(raw).hexdigest()


class Files:
    """Reads pinned files and remembers each one."""

    def __init__(self):
        self.seen: dict[str, str] = {}

    def raw(self, path, sha: str) -> bytes:
        need(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha) is not None, f"{Path(path).name}: the pin is not a sha256")
        try:
            b = Path(path).read_bytes()
        except OSError as e:
            raise Stop(f"{Path(path).name}: cannot be read ({type(e).__name__})") from None
        need(digest(b) == sha, f"{Path(path).name} is not at its pin {sha[:8]}")
        self.seen[str(Path(path).resolve())] = sha
        return b

    def pin(self, at: Path, p: dict) -> bytes:
        return self.raw(at / p["path"], p["sha256"])

    def doc(self, at: Path, p: dict) -> dict:
        return parse(self.pin(at, p), p["path"])

    def npz(self, path, sha: str) -> dict:
        with np.load(io.BytesIO(self.raw(path, sha)), allow_pickle=False) as z:
            return {k: z[k] for k in z.files}


def parse(raw, what: str) -> dict:
    def once(pairs):
        need(len({k for k, _ in pairs}) == len(pairs), f"{what}: a key is given twice")
        return dict(pairs)

    def no(x):
        raise Stop(f"{what}: {x} is not a number")
    d = json.loads(raw, object_pairs_hook=once, parse_constant=no)
    need(isinstance(d, dict), f"{what} is not an object")
    return d


def table(raw: bytes, first: str, what: str) -> list[dict]:
    """A tab-separated file whose line 1 is ``first`` and line 2 the column names."""
    line = raw.decode().split("\n")
    need(line[0] == first and line[-1] == "" and len(line) > 3, f"{what} is not a {first[2:]} table")
    head = line[1].split("\t")
    rows = [ln.split("\t") for ln in line[2:-1]]
    need(all(len(r) == len(head) and all(r) for r in rows), f"{what} has a malformed row")
    return [dict(zip(head, r)) for r in rows]


def manifest(raw: bytes, root: Path, what: str) -> dict[str, dict]:
    """stem -> {product, side: (path, sha256)}."""
    out = {}
    for r in table(raw, "# ensemble-class-manifest/2", what):
        stem = r["member"].removesuffix(".npz")
        need(r["member"] == stem + ".npz" == Path(r["product"]).name and Path(r["side"]).name == stem + ".union.npz",
             f"{what}: {r['member']}'s files have another member's name")
        need(stem not in out, f"{what}: {stem} is named twice")
        need(not any(Path(r[k]).is_absolute() or ".." in Path(r[k]).parts for k in ("product", "side")), f"{what}: a path leaves the root")
        out[stem] = {k: (root / r[k], r[k + "_sha256"]) for k in ("product", "side")}
    return out


def member(files: Files, m: dict, stem: str, says: dict) -> tuple[np.ndarray, dict, dict]:
    """The union histogram, held to its product by control 1, and the two headers. ``says``: what the product's header must say."""
    p, u = files.npz(*m["product"]), files.npz(*m["side"])
    pm, um = parse(str(p["meta"]), f"{stem}: product"), parse(str(u["meta"]), f"{stem}: union")
    need(um.get("schema") == "ensemble-union/1" and um.get("definition") == "139", f"{stem}: not a union histogram of definition 139")
    x = union_of(u, stem)
    need(p["xsec_flat"].shape == (int(np.prod(FINE_SHAPE)),) and p["shape"].tolist() == list(FINE_SHAPE), f"{stem}: not on the fine grid")
    R.control1(x, p["xsec_flat"])
    wrong = {k: pm.get(k) for k, v in says.items() if k not in pm or pm[k] != v}
    need(not wrong, f"{stem}: its header says {wrong}")
    need(um.get("input_npz_sha256") == pm.get("input_npz_sha256"), f"{stem}: its two files name different inputs")
    return x, pm, um


def union_of(u: dict, what: str) -> np.ndarray:
    x = u["union_xsec"]
    need(x.dtype == np.float64 and x.shape == V.SHAPE and np.isfinite(x).all() and (x >= 0).all(), f"{what}: not a union histogram")
    need(all(np.array_equal(u[f"union_edges_{i}"], e) for i, e in enumerate(V.UNION)), f"{what}: other bin edges")
    return x


# ----------------------------------------------------------------------------------------------------- the classes

def expected() -> dict[str, dict[str, dict]]:
    """class -> stem -> what the product's header must say."""
    def boot(s, b):
        return {"schema": "s5p-numerics/1", "construction": "data", "estimator_seed": s, "bootstrap_seed": b, "jitter_seed": 100 + b,
                "input_npz_sha256": INPUT_NPZ}
    plain = {"schema": "s5p-numerics/1", "construction": "data", "estimator_seed": STAT_SEED, "bootstrap_seed": None, "jitter_seed": None}
    return {"central": {"data_b-_j-": {**plain, "input_npz_sha256": INPUT_NPZ}},
            "stat": {f"data_b{b}_j{100 + b}": boot(STAT_SEED, b) for b in range(1, N_STAT + 1)},
            "seed": {f"S1seed{s}_b{b}_j{100 + b}": boot(s, b) for s in OTHER_SEEDS for b in range(1, SEED_REPLICAS + 1)},
            "universe": {f"S1_{k}_{i}": {"schema": "s5p-universe/1", "universe": f"{k}:{i}", "estimator_seed": STAT_SEED, "input_npz_sha256": INPUT_NPZ}
                         for k, n in BANDS.items() for i in range(n)},
            "lateral": {f"lat_{k}_{i}_b-_j-": plain for k in R.LATERAL for i in (0, 1)}}


def assembly_classes(files: Files, d: dict, at: Path) -> dict[str, dict]:
    want = expected()
    need(isinstance(d["classes"], dict) and set(d["classes"]) == set(want), f"the assembly's classes are {sorted(d['classes'])}, not {sorted(want)}")
    out = {}
    for name, c in d["classes"].items():
        got: dict[str, dict] = {}
        for m in c["manifests"]:
            need(isinstance(m["report"], dict), f"{name}: a manifest without its verifier report")
            r = files.doc(at, m["report"])
            need(r.get("schema") == "ensemble-class-verify/1" and all((r.get(k) or {}).get("pass") is True for k in ("C-COMPLETE", "C-REPEAT"))
                 and (r.get("manifest") or {}).get("sha256") == m["sha256"], f"{name}: the verifier did not pass this manifest")
            part = manifest(files.pin(at, m), at / m["root"], name)
            need(not set(part) & set(got), f"{name}: a member is in two manifests")
            got |= part
        need(set(got) == set(want[name]), f"{name}: {len(got)} members, {len(want[name])} wanted, {len(set(got) ^ set(want[name]))} not in both")
        if name != "central":
            rows = [r for p in c["rosters"] for r in table(files.pin(at, p), "# ensemble-roster/1", f"{name}'s roster")]
            need(len(rows) == len(got) and {r["stem"] for r in rows} == set(got) and {r["definition"] for r in rows} == {"139"},
                 f"{name}: the roster does not name the same {len(got)} members")
        out[name] = got
    return out


def printed_manifest(raw: bytes) -> bytes:
    """The class manifest that a certified record prints, at the digest and size that the record states."""
    hit = re.findall(rb"^== FILE class-manifest\.tsv sha256=([0-9a-f]{64}) bytes=(\d+)$", raw, re.M)
    need(len(hit) == 1 and raw.count(b"\nCERTIFIED: cresp139, 11 of 11 ") == 1, "C_resp's record does not certify 11 of 11 members on one manifest")
    start = raw.index(b"\n", raw.index(b"== FILE class-manifest.tsv sha256=")) + 1
    body = raw[start:start + int(hit[0][1])]
    need(digest(body) == hit[0][0].decode(), "the record's manifest is not at the digest that it states")
    return body


def cells16(raw: bytes, map_sha: str) -> np.ndarray:
    """Each union cell's reporting cell or -1: a fine cell takes the H2 box that holds its centre."""
    to = np.asarray(parse(raw, "the H2 definition")["h2_to_reporting_cell"], int)
    need(to.shape == (32,) and set(to) == set(range(-1, 16)), "the H2 definition does not map 32 boxes onto 16 cells")
    high = [((e[:-1] + e[1:]) / 2 > s).astype(int) for e, s in zip(V.FINE, SPLIT)]
    box = np.zeros(FINE_SHAPE, int)
    for k, h in enumerate(high):
        box = 2 * box + h.reshape([-1 if i == k else 1 for i in range(5)])
    fine = to[box]
    need(digest(fine.astype("<i4").tobytes()) == map_sha, "the fine map is not at its digest")
    return fine[V.PARENT_PT].ravel()


def record(files: Files, which) -> list[dict]:
    return parse(files.raw(REPO / which[0], which[1]), which[0])["bins"]


def first_reported(bins: list[dict]) -> np.ndarray:
    """The first reported p-parallel bin of each published pT row, from version 1's record of the 205 bins."""
    m = np.zeros(V.MUON, bool)
    for b in bins:
        m[b["ip"] - 1, b["iz"] - 1] = True
    V.check_mask(m)
    first = m.argmax(1)
    need(np.array_equal(m, np.arange(V.MUON[1]) >= first[:, None]), "the reported bins of a pT row are not the last ones")
    return first


def model_pins(files: Files) -> dict[str, dict]:
    """The four data-prior unfolds' digests, from the two committed lists that the declaration names."""
    out: dict[str, dict] = {}
    for kind, folder, mark, ending in (("product", "cmodel139-20261222", "139", ".npz"), ("side", "copyhome-20261222", "ms139", ".union.npz")):
        rows = [ln.split("\t") for ln in (REPO / MODEL_TSV.format(folder)).read_text().splitlines()]
        for v in ("tune_v1", *V.VERTICES):
            hit = {r[1] for r in rows if r[0] == mark and r[-1].endswith(f"/main/ms139_{v}/" + ("ensemble-union/" if kind == "side" else "") + f"L-5D-PV_e_{v}{ending}")}
            need(len(hit) == 1, f"{v}: {len(hit)} pins for its {kind}")
            out.setdefault(v, {})[kind] = hit.pop()
    return out


def events(files: Files, c: dict, at: Path, identity: str) -> dict:
    t, w = files.npz(at / c["table"], TABLE), files.npz(at / c["weights"], WEIGHTS)
    tm, wm = parse(str(t["meta"]), "the table"), parse(str(w["meta"]), "the weights")
    n = t["entry"].size
    need(tm.get("definition") == wm.get("definition") == "139" and tm.get("input_npz_sha256") == wm.get("input_npz_sha256") == INPUT_NPZ,
         "the table or the weights are of another definition or input")
    need(wm.get("table_sha256") == TABLE and tm.get("entry_sha256") == wm.get("entry_sha256") == digest(t["entry"].tobytes())
         and tm.get("n_rows") == wm.get("n_rows") == wm.get("n_rows_present") == n, "the weights are not in the table's rows")
    need(wm.get("product_identity_sha256") == identity, "the weights are not the central member's")
    x = np.column_stack([t[k] for k in ("truth_pt", "truth_pz", "truth_eavail", "truth_q3", "truth_W")])
    out = {"event_xyz": x, "event_w": np.asarray(w["w"], float), "event_prior": np.asarray(t["w_prior"], float), "event_fine_index": t["fine_index"]}
    need(all(len(v) == n for v in out.values()) and all(np.isfinite(out[k]).all() and (out[k] >= 0).all() for k in ("event_w", "event_prior")),
         "the events have another length, or a weight that is negative or not finite")
    return out


# ------------------------------------------------------------------------------------------------ one inputs file

def load(inputs: Path, sha: str, files: Files) -> tuple[dict, dict]:
    """The arrays by the names that v2_projection_check_run.views reads, and the counts."""
    at = Path(inputs).resolve().parent
    d = parse(files.raw(inputs, sha), "the inputs file")
    need(set(d) == KEYS and (d["schema"], d["definition"]) == ("v2-projection-inputs/1", "139"), "not a version-2 projection inputs file")
    a_at, a = (at / d["assembly"]["inputs"]["path"]).parent, files.doc(at, d["assembly"]["inputs"])
    need((a["schema"], a["definition"], a["mode"], a["input_npz_sha256"], a["n_stat"]) == ("v2-s1-inputs/1", "139", "assembly", INPUT_NPZ, N_STAT),
         f"the assembly's inputs file is not definition 139's with {N_STAT} replicas")
    need(a["seeds"] == {"stat_seed": STAT_SEED, "others": list(OTHER_SEEDS), "replicas": SEED_REPLICAS}, f"the seeds are {a['seeds']}")
    need(a["normalization_fraction"] == NORMALIZATION, f"the normalization uncertainty is {a['normalization_fraction']}, not {NORMALIZATION}")
    asm = parse(str(files.npz(at / d["assembly"]["npz"]["path"], d["assembly"]["npz"]["sha256"])["meta"]), "the assembly")
    need(asm.get("inputs_file_sha256") == d["assembly"]["inputs"]["sha256"], "the assembly was made from another inputs file")

    z: dict = {f"union_edges_{i}": e for i, e in enumerate(V.UNION)} | {"published_pt": V.PUB_PT}
    z["first_reported_pz"] = first_reported(record(files, V1_VALUES))
    z["cell16_of_union"] = cells16(files.pin(a_at, a["h2_definition"]), a["h2_definition"]["fine_map_sha256"])
    z["normalization"] = a["normalization_fraction"]
    flux = [ln.split() for ln in files.pin(a_at, a["flux_constraint"]).decode().splitlines()]
    flux = sorted((int(t[1]), float(t[2])) for t in flux if len(t) == 3 and t[0] == "Flux" and int(t[1]) < BANDS["Flux"])
    need([i for i, _ in flux] == list(range(BANDS["Flux"])), "the constraint file does not give each Flux universe one weight")
    z["flux_weights"] = np.array([w for _, w in flux])
    x01 = files.npz(a_at / a["x01"]["path"], a["x01"]["sha256"])
    z["flux"], z["minos_scale"] = np.asarray(x01["phi_cv"], float), np.asarray(x01["scale"], float)
    need(z["minos_scale"].shape == (2, 14) and (z["minos_scale"] > 0).all(), "X01's factors are not 2 x 14 positive numbers")

    # the assembly's classes
    classes, says, used, x, heads = assembly_classes(files, a, a_at), expected(), {}, {}, {}
    def read(stem, m, header):
        got, pm, um = member(files, m, stem, header)
        used[stem] = {k: v[1] for k, v in m.items()}
        heads[stem] = pm, um
        return got
    for name, got in classes.items():
        for stem in says[name]:
            x[stem] = read(stem, got[stem], says[name][stem])
    need(used == asm.get("members_sha256"), "the members are not the ones that the assembly read")
    need(used["data_b-_j-"]["side"] == CENTRAL_UNION, "the central's union histogram is not the declared one")
    z["central"] = x["data_b-_j-"]
    z["stat"] = np.array([x.pop(f"data_b{b}_j{100 + b}") for b in range(1, N_STAT + 1)])
    z["seed"] = np.array([z["stat"][:SEED_REPLICAS], *(np.array([x.pop(f"S1seed{s}_b{b}_j{100 + b}") for b in range(1, SEED_REPLICAS + 1)]) for s in OTHER_SEEDS)])
    z |= {f"universe/{k}": np.array([x.pop(f"S1_{k}_{i}") for i in range(n)]) for k, n in BANDS.items()}
    z |= {f"lateral/{k}": np.array([x.pop(f"lat_{k}_{i}_b-_j-") for i in (0, 1)]) for k in R.LATERAL}
    lat = [heads[f"lat_{k}_{i}_b-_j-"][0]["input_npz_sha256"] for k in R.LATERAL for i in (0, 1)]
    need(len({*lat, INPUT_NPZ}) == 11, "two lateral endpoints share an input, or use the central's")
    for s in ("data_b-_j-", "lat_Muon_Energy_MINOS_0_b-_j-", "lat_Muon_Energy_MINOS_1_b-_j-"):
        n = heads[s][1]["normalization"]
        need(n["flux_cv_dtype"] == "<f8" and n["flux_cv_sha256"] == digest(z["flux"].astype("<f8").tobytes()), f"{s}: X01's flux is not its flux")
    n = heads["data_b-_j-"][1]["normalization"]
    z["n_nucleons"], z["data_pot"] = float(n["n_nucleons"]), float(n["data_pot"])

    # C_resp, the run periods and their truths
    c_at, c = (at / d["cresp"]["inputs"]["path"]).parent, files.doc(at, d["cresp"]["inputs"])
    rows = manifest(printed_manifest(files.pin(c_at, c["record"])), c_at / c["root"], "C_resp")
    stems = {f"mp1s1_{s}_b-_j-" for s in ("zero", *(f"{k}_{e}" for k in (*V.SPECIES, "xtalk") for e in ("m1", "p1")))}
    need(set(rows) == stems, f"C_resp has {len(rows)} members, not its 11")
    plain = {"schema": "s5p-numerics/1", "construction": "data", "estimator_seed": STAT_SEED, "bootstrap_seed": None, "jitter_seed": None}
    names = [f"{s}_{e}" for s in V.SPECIES for e in ("m1", "p1")]
    z |= {f"cresp/{k}": read(f"mp1s1_{k}_b-_j-", rows[f"mp1s1_{k}_b-_j-"], plain) for k in names}
    need(len({heads[f"mp1s1_{k}_b-_j-"][0]["input_npz_sha256"] for k in names} | {INPUT_NPZ}) == 9, "two C_resp members share an input, or use the central's")
    p_at, p = (at / d["run_periods"]["inputs"]["path"]).parent, files.doc(at, d["run_periods"]["inputs"])
    part = p["parts"]["centrals"]
    rows = manifest(files.pin(p_at, part["manifest"]), p_at / part["root"], "run periods")
    need(set(rows) == {f"5b_{P}_b-_j-" for P in V.PERIODS}, f"the run periods' manifest has {len(rows)} members, not the 3 centrals")
    ex = parse(files.pin(p_at, p["exposure"]), "the exposure readout")["constants"]["exposure_share"]
    need(set(ex) == set(V.PERIODS), "the exposure shares are not of the three periods")
    seen = set()
    for P in V.PERIODS:
        z[f"period/{P}"] = read(f"5b_{P}_b-_j-", rows[f"5b_{P}_b-_j-"], plain)
        source = heads[f"5b_{P}_b-_j-"][0]["input_npz_sha256"]
        t = files.npz(at / d["truths"][P]["path"], d["truths"][P]["sha256"])
        m = parse(str(t["meta"]), f"{P}'s truth")
        need((m.get("schema"), m.get("definition"), m.get("period"), m.get("input_npz_sha256")) == ("ensemble-union/1", "139", P, source),
             f"{P}'s truth is not made from {P}'s input")
        fine = files.npz(p_at / p["truths"][P]["path"], p["truths"][P]["sha256"])["xsec_flat"]
        need(m.get("product_sha256") == p["truths"][P]["sha256"], f"{P}'s union truth was split from another fine truth")
        z[f"period_truth/{P}"], z[f"exposure_share/{P}"] = union_of(t, f"{P}'s truth"), float(ex[P])
        R.control1(z[f"period_truth/{P}"], fine)
        seen.add(source)
    need(len(seen | {INPUT_NPZ}) == 4 and abs(sum(ex.values()) - 1) < 1e-12, "two periods share an input, or the shares do not sum to 1")

    # the models: Tune v1 is the central on the fine grid (CMODEL-REF-1222)
    pins = model_pins(files)
    need(set(d["models"]) == set(pins), f"the models are {sorted(d['models'])}")
    for v, s in pins.items():
        z[f"model/{v}"] = read(f"L-5D-PV_e_{v}", {k: (at / d["models"][v][k], s[k]) for k in s}, {})
    ref = V.model_reference(files.npz(at / d["models"]["tune_v1"]["product"], pins["tune_v1"]["product"])["xsec_flat"],
                            files.npz(*classes["central"]["data_b-_j-"]["product"])["xsec_flat"], z["model/tune_v1"], z["central"])
    infl = files.npz(at / d["inflation"]["path"], d["inflation"]["sha256"])
    z["C_e"], z["C_e_infl"] = infl["C_e"], infl["C_e_infl"]
    need(z["C_e"].shape == z["C_e_infl"].shape == (16, 16), "the inflation file's matrices are not 16 x 16")
    shas = [v for m in used.values() for v in m.values()]
    need(len(set(shas)) == len(shas), "two members share a file")
    z |= events(files, d["central"], at, heads["data_b-_j-"][1]["product_identity_sha256"])
    counts = {**{k: len(v) for k, v in classes.items()}, "C_resp, certified": 11, "C_resp, read": 8, "run periods": 3, "period truths": 3, "models": 4,
              "events": len(z["event_w"]), "files at their pins": len(files.seen), "Tune v1 and the central, union grid, largest relative difference": ref}
    return z, counts


# ------------------------------------------------------------------------------------------------------ comparison

def over_limit(a: dict, b: dict) -> dict[str, float]:
    """Each array's worst difference over its limit (above 1: over), as in independent-check/compare.py."""
    need(set(a) == set(b), f"not the same arrays: {sorted(set(a) ^ set(b))[:6]}")
    out = {}
    for k in sorted(a):
        x, y, last = np.asarray(a[k]), np.asarray(b[k]), k.split("/")[-1]
        if x.shape != y.shape:
            out[k] = np.inf
        elif x.size == 0 or last in ("cells", "empty", "neighbour_pairs"):
            out[k] = 0.0 if np.array_equal(x, y) else np.inf
        elif not (np.isfinite(x).all() and np.isfinite(y).all()):
            out[k] = np.inf
        else:
            if last in ("V", "V_stat") or k == "C16_total":
                s = np.sqrt(np.diag(a["M205/V"] if last == "V_stat" else x))
                lim = 1e-12 * np.outer(s, s)
            elif "/sigma/" in k:
                lim = 1e-12 * np.sqrt(np.diag(a[k.split("/")[0] + "/V"]))
            elif last in ("neighbour_correlation", "neighbour_median"):
                lim = 1e-12
            else:
                lim = np.maximum(1e-12 * np.maximum(abs(x), abs(y)), 1e-14 * abs(x).max())
            d = np.abs(x.astype(float) - y)
            with np.errstate(divide="ignore", invalid="ignore"):
                out[k] = float(np.max(np.where(d == 0, 0, d / lim)))
    return out


def theirs(folder: Path, inputs_sha: str) -> dict:
    """ens-build's arrays under the names of independent-check: projection.npz, and the lists in projection.json."""
    c = parse((folder / "controls.json").read_bytes(), "controls.json")
    need(c.get("pass") is True and c.get("inputs_file_sha256") == inputs_sha, "their controls did not pass, or are for another inputs file")
    f = Files()
    out = f.npz(folder / "projection.npz", c["outputs_sha256"]["projection.npz"])
    doc = parse(f.raw(folder / "projection.json", c["outputs_sha256"]["projection.json"]), "projection.json")
    for k, v in doc["views"].items():
        out |= {f"{k}/sigma/{b}": np.array(s) for b, s in v["sigma_by_block"].items()}
        out[f"{k}/empty"] = np.array(v["empty_bins"], int)
        if "added_share" in v:
            out[f"{k}/added_share"] = np.array(v["added_share"])
        if "neighbours" in v:
            n = v["neighbours"]
            out |= {f"{k}/neighbour_pairs": np.array(n["pairs"], int).reshape(-1, 2), f"{k}/neighbour_correlation": np.array(n["correlation"]),
                    f"{k}/neighbour_median": np.array(n["median"])}
    out["left_out_share"] = np.array(doc["left_out_share_other_binnings"])
    return out


def ours(z: dict) -> dict:
    out, _, c = R.views(z)
    m = V.union_map("M205", c["reported"])
    take = c["kept"]["M205"][0]
    X = np.array([V.project(m, s)[take] for s in z["stat"]]) * (out["M205/f"] / out["M205/g"])
    return out | {"M205/X_stat": X, "M205/V_stat": np.cov(X, rowvar=False, ddof=1)}


def check_go(files: Files, d: dict, at: Path) -> None:
    path = (at / d["first_number_go"]["path"]).resolve()
    raw = files.raw(path, d["first_number_go"]["sha256"])
    head = subprocess.run(["git", "-C", str(path.parent), "show", f"HEAD:./{path.name}"], capture_output=True)
    need(head.returncode == 0 and head.stdout == raw, "the first-number GO is not committed")
    need(GO_LINE in [ln.strip() for ln in raw.decode().splitlines()], f'no line "{GO_LINE}"')


# ------------------------------------------------------------------------------------- the published files and section 5

def low_recoil(text: str) -> tuple[np.ndarray, np.ndarray]:
    """MINERvA's low-recoil result integrated over the two LR bins, cm^2/nucleon, and its covariance."""
    ii, iii = text.index("Table II:"), text.index("Table III:")
    num = r"([0-9.]+)"
    rows = re.findall(rf"^(\d+)\s+Eavail: \[{num} - {num}\),\s+q3: \[{num} - {num}\),\s+cross section: ([0-9.e+-]+)\s*$", text[ii:iii], re.M)
    need([int(r[0]) for r in rows] == list(range(44)), f"the low-recoil table has {len(rows)} readable rows, not 44")
    cov = [ln.split() for ln in text[iii:].splitlines()[1:] if len(ln.split()) > 1]
    C = np.array(cov, float) if all(len(c) == 44 for c in cov) else np.zeros(0)
    need(C.shape == (44, 44) and np.abs(C - C.T).max() <= 1e-4 * np.abs(C).max() and (np.diag(C) > 0).all(), "the low-recoil covariance is not 44 x 44")
    e0, e1, q0, q1, x = np.array([r[1:] for r in rows], float).T
    A = np.array([np.where((e0 >= V.LR_EAV[0]) & (e1 <= V.LR_EAV[1]) & (q0 >= a) & (q1 <= b), (e1 - e0) * (q1 - q0), 0) for a, b in V.LR_Q3])
    whole = [(b - a) * (V.LR_EAV[1] - V.LR_EAV[0]) for a, b in V.LR_Q3]
    need(np.allclose(A.sum(1), whole, rtol=1e-12), "the low-recoil cells do not fill the two LR bins")
    return A @ x, A @ C @ A.T


def published(files: Files) -> dict:
    """The published results as bin integrals on the 14 x 16 muon bins, C order over (pT, p-parallel)."""
    import uproot

    def root(k):
        return uproot.open(io.BytesIO(files.raw(REPO / PUBLISHED[k][0], PUBLISHED[k][1])))
    mask = np.arange(V.MUON[1]) >= first_reported(record(files, V1_VALUES))[:, None]
    with root("minerva") as f:                                            # x: p-parallel, y: pT
        h = f["pt_pl_cross_section"]
        need(np.array_equal(h.axis("x").edges(), V.PUB_PZ) and np.array_equal(h.axis("y").edges(), V.PUB_PT), "MINERvA's result is on other edges")
        m = h.values().T * AREA
        C, stat = (np.reshape(f[k].member("fElements"), (224, 224)) * np.outer(AREA, AREA) for k in ("TotalCovariance", "StatOnlyCovariance"))
    need(np.array_equal(np.diag(stat) > 0, mask.ravel()) and np.array_equal(m > 0, mask) and np.allclose(C, C.T, rtol=1e-9), "MINERvA's reported bins are not the 205")
    with root("separate_2d") as f:                                        # x: pT, y: p-parallel
        h = f["hXSec2D"]
        need(np.array_equal(h.axis("x").edges(), V.PUB_PT) and np.array_equal(h.axis("y").edges(), V.PUB_PZ), "the separate 2D result is on other edges")
        er = h.values()
    z = files.npz(REPO / PUBLISHED["ibu_2d"][0], PUBLISHED["ibu_2d"][1])
    need(np.array_equal(z["cells"], np.flatnonzero(mask)) and np.array_equal(z["er"], er.ravel()) and z["ks"].tolist().count(IBU_ITERATIONS) == 1,
         "the 2D IBU is not on the separate 2D result's bins")
    lr, Vlr = low_recoil(files.raw(REPO / PUBLISHED["low_recoil"][0], PUBLISHED["low_recoil"][1]).decode())
    return {"m": m.ravel(), "V": C, "er": (er * AREA).ravel(), "ibu": z["refined_xsec"][z["ks"].tolist().index(IBU_ITERATIONS)] * AREA.ravel(),
            "lr": lr, "lr_V": Vlr}


def comparisons(a: dict, p: dict, cell16: np.ndarray, draws: int = V.DRAWS) -> dict:
    """Sections 5, 6 and 6a from the projection's arrays ``a`` and the published ones."""
    cells, f, C = a["M205/cells"], a["M205/f"], a["M205/V"]
    s, m, Vm = np.sqrt(np.diag(C)), p["m"][cells], p["V"][np.ix_(cells, cells)]
    sm = np.sqrt(np.diag(Vm))
    pull, d = (f - m) / sm, f - p["er"][cells]
    g = V.agreement(f, p["er"][cells], C)
    out = {"agreement/integral": g["integral"], "agreement/over_1": np.flatnonzero(np.abs(d) > s), "agreement/over_2": np.flatnonzero(np.abs(d) > 2 * s),
           "agreement/agree": int(g["agree"]), "agreement/difference_over_sigma": d / s, "M205/integral_ratio": f.sum() / m.sum(), "M205/ratio": f / m,
           "M205/within_10_percent": np.mean(np.abs(f / m - 1) <= 0.1), "M205/pull": pull, "M205/pull_mean": pull.mean(), "M205/pull_spread": pull.std(ddof=1),
           "solve/distance_per_bin": V.distance(f, m, Vm)}
    q = V.primary_chi2(f, m, Vm)
    out |= {"shape/dropped_bin": q["dropped_bin"], "shape/ndf": q["ndf"], "solve/primary_chi2": q["chi2"], "eigen/primary": q["eigenvalue_ratio"]}
    q = V.secondary_chi2(f, m, C - a["M205/V_stat"], a["M205/X_stat"], draws)
    out |= {"eigen/secondary": q["eigenvalue_ratio"], "shape/secondary_printed": int(q["verdict"] == "evaluated")}
    if "half_changes" in q:
        out["drawn/half_changes"] = np.array(q["half_changes"])
    if q["verdict"] == "evaluated":
        out |= {"drawn/chi2_calibrated": q["chi2_calibrated"], "solve/secondary_chi2": q["chi2_plain"]}
    grid, near = p["m"].reshape(V.MUON), 0
    for k, axis in (("P-pT", 1), ("P-pz", 0)):
        ref = grid.sum(axis)[a[f"{k}/cells"]]
        n = V.closer_than_prior(a[f"{k}/f"], ref, a[f"{k}/prior"])
        near += n
        out |= {f"{k}/ratio": a[f"{k}/f"] / ref, f"{k}/sigma": np.sqrt(np.diag(a[f"{k}/V"])) / ref, f"{k}/closer": n}
    c = a["LR/cells"]
    out |= {"closer_of_30": near, "LR/ratio": a["LR/f"] / p["lr"][c], "LR/sigma_ours": np.sqrt(np.diag(a["LR/V"])) / p["lr"][c],
            "LR/sigma_minerva": np.sqrt(np.diag(p["lr_V"]))[c] / p["lr"][c]}
    out["E_avail_below_0.8"] = np.array(V.low_eavail_share(a["P-Eav/f"], a["P-Eav/V"]))
    # the muon quadrants: a union cell lies in one, and each reporting cell in one
    pt, pz = np.unravel_index(np.arange(V.N_UNION), V.SHAPE)[:2]
    where = 2 * (V.UNION[0][:-1][pt] >= 0.7) + (V.UNION[1][:-1][pz] >= 4.5)
    pub_at = 2 * np.repeat(V.PUB_PT[:-1] >= 0.7, V.MUON[1]) + np.tile(V.PUB_PZ[:-1] >= 4.5, V.MUON[0])
    rows = []
    for k in range(4):
        mine = np.unique(cell16[(where == k) & (cell16 >= 0)])
        need(not np.isin(mine, cell16[where != k]).any(), "a reporting cell lies in two quadrants")
        u, w = np.isin(np.arange(16), mine).astype(float), (pub_at == k).astype(float)
        rows.append(np.array([u @ a["f16"], np.sqrt(u @ a["C16_total"] @ u), np.sqrt(w @ p["V"] @ w)]) / (w @ p["m"]) - [1, 0, 0])
    out["quadrants"] = np.array(rows)
    return out | {"four/minerva_sigma": sm / m, "four/projection_sigma": s / m, "four/separate_2d": p["er"][cells] / m, "four/ibu_2d": p["ibu"][cells] / m}


def full_ratio(a: dict, p: dict) -> float:
    """The eigenvalue ratio of MINERvA's whole matrix in the 205 bins, which distance_per_bin solves."""
    return V.eig_ratio(p["V"][np.ix_(a["M205/cells"], a["M205/cells"])])


def their_comparisons(folder: Path, controls_sha: str) -> dict:
    """v2_projection_compare.py's three files under the names of ``comparisons``."""
    a, c, four = (parse((folder / f"{k}.json").read_bytes(), k) for k in ("agreement", "comparison", "four-results"))
    need({d.get("controls_sha256") for d in (a, c, four)} == {controls_sha}, "their comparisons are of another projection")
    m, s, lr = c["with_minerva_M205"], c["shape_only"], c["with_low_recoil"]
    p, q, pull = s["primary"], s["secondary"], m["difference_over_minerva_sigma"]
    out = {"agreement/integral": a["integral_difference"], "agreement/over_1": a["bins_over_1_sigma"], "agreement/over_2": a["bins_over_2_sigma"],
           "agreement/agree": int(a["agree"]), "agreement/difference_over_sigma": a["difference_over_sigma"], "M205/integral_ratio": m["integral_ratio"],
           "M205/ratio": m["ratio"], "M205/within_10_percent": m["share_within_10_percent"], "M205/pull": pull["each"], "M205/pull_mean": pull["mean"],
           "M205/pull_spread": pull["spread"], "solve/distance_per_bin": m["distance_per_bin"]["value"], "shape/dropped_bin": s["dropped_bin"], "shape/ndf": s["ndf"],
           "solve/primary_chi2": p["chi2"], "eigen/primary": p["eigenvalue_ratio"], "eigen/secondary": q["eigenvalue_ratio"], "shape/secondary_printed": int(q["printed"]),
           "closer_of_30": c["with_minerva_1D"]["closer_of_30"], "LR/ratio": lr["ratio"], "LR/sigma_ours": lr["sigma_ours"], "LR/sigma_minerva": lr["sigma_minerva"],
           "E_avail_below_0.8": [c["share_of_E_avail_below_0.8"][k] for k in ("share", "sigma")],
           "quadrants": [[c["muon_quadrants"][f"pT{x}0.7, p||{y}4.5"][k] for k in ("difference", "sigma_ours", "sigma_minerva")] for x in "<>" for y in "<>"],
           "four/minerva_sigma": four["minerva_sigma"], "four/projection_sigma": four["projection_sigma"], "four/separate_2d": four["separate_2d"], "four/ibu_2d": four["ibu_2d"]}
    need(four["projection"] == m["ratio"], "their two ratios to MINERvA differ")
    for k in ("P-pT", "P-pz"):
        v = c["with_minerva_1D"][k]
        out |= {f"{k}/ratio": v["ratio"], f"{k}/sigma": v["sigma"], f"{k}/closer": v["closer_to_minerva_than_to_the_prior"]}
    if "change_with_half_the_replicas" in q:
        out["drawn/half_changes"] = q["change_with_half_the_replicas"]
    if q["printed"]:
        out |= {"drawn/chi2_calibrated": q["chi2_calibrated"], "solve/secondary_chi2": q["chi2_plain"]}
    return {k: np.array(v) for k, v in out.items()}


EXACT = ("agreement/over_1", "agreement/over_2", "agreement/agree", "shape/dropped_bin", "shape/ndf", "shape/secondary_printed", "closer_of_30",
         "P-pT/closer", "P-pz/closer")
NEAR = {"eigen/primary": "eigen/primary", "eigen/secondary": "eigen/secondary", "solve/primary_chi2": "eigen/primary", "solve/distance_per_bin": "full",
        "solve/secondary_chi2": "eigen/secondary", "drawn/chi2_calibrated": "eigen/secondary", "drawn/half_changes": "eigen/secondary"}


def over_limit_2(a: dict, b: dict, full: float) -> tuple[dict[str, float], dict[str, dict]]:
    """(each number's worst difference over its limit, the near-singular numbers' ratios, limits and differences).

    Counts and lists are exact, drawn numbers 1e-10, the rest 1e-12; a change is a difference from 1, and so are the quadrants' and the
    agreement's, so their limits are absolute. Rounding in an eigenvalue ratio is absolute, and in a chi2 it grows as 1/ratio. So a ratio gets
    1e-14 absolute, and a number from a matrix solve 1e-14/ratio, where that is more; ``NEAR`` names the matrix, and ``full`` is the ratio of
    MINERvA's whole matrix. A ratio under 1e-10 counts as 1e-10, so no solve gets more than 1e-4. FROZEN by the director on 2026-12-22."""
    need(set(a) == set(b), f"not the same numbers: {sorted(set(a) ^ set(b))[:6]}")
    out, near = {}, {}
    for k in sorted(a):
        x, y = np.asarray(a[k]), np.asarray(b[k])
        if x.shape != y.shape or not (np.isfinite(x).all() and np.isfinite(y).all()):
            out[k] = np.inf
        elif x.size == 0 or k in EXACT:
            out[k] = 0.0 if np.array_equal(x, y) else np.inf
        else:
            size = np.maximum(np.abs(x), np.abs(y))
            if k in ("quadrants", "agreement/integral", "agreement/difference_over_sigma", "M205/pull", "M205/pull_mean", "drawn/half_changes"):
                size = np.maximum(size, 1)
            elif not k.startswith("drawn/"):
                size = np.maximum(size, np.abs(x).max() / 100)
            usual = (1e-10 if k.startswith("drawn/") else 1e-12) * size
            lim, diff = usual, np.abs(x - y)
            if k in NEAR:
                ratio = float(full if NEAR[k] == "full" else a[NEAR[k]])
                lim = np.maximum(usual, 1e-14 if k.startswith("eigen/") else 1e-14 / max(ratio, V.EIG_RATIO) * size)
                w = np.unravel_index(np.argmax(diff / lim), diff.shape)
                near[k] = {"eigenvalue_ratio": ratio, "usual_limit": float(usual[w]), "limit": float(lim[w]), "difference": float(diff[w]),
                           "wider_limit_needed": bool((diff > usual).any())}
            out[k] = float(np.max(diff / lim))
    return out, near


# ------------------------------------------------------------------------------------------------------- the steps

def replay(folder: Path) -> dict:
    """Control 6 by my own arithmetic: version 1's 205 values, and each bin's share of events outside the fine grid."""
    files = Files()
    w, c = (files.npz(folder / k, V1[k]) for k in ("weights.npz", "constants.npz"))
    k = parse(files.raw(folder / "constants.json", V1["constants.json"]), "constants.json")
    values, shares = record(files, V1_VALUES), {b["bin"]: b["dropped_share"] for b in record(files, V1_SHARES)}
    first = first_reported(values)
    reported = np.arange(V.MUON[1]) >= first[:, None]
    fi = w["fine_index"]
    keep = np.zeros(fi.size, bool)
    keep[fi >= 0] = c["good"].ravel()[fi[fi >= 0]]
    comp = np.ones(fi.size)
    comp[keep] = c["completeness"].ravel()[fi[keep]]
    pt, pz, u = w["truth_pt"], w["truth_pz"], w["w_unfolded"]
    fac = V.event_factor(pt, c["flux"], float(k["n_nucleons"]), float(k["data_pot"]), comp)
    got = V.f_events("M205", reported, pt, pz, u, fac, keep=keep) / np.outer(np.diff(V.PUB_PT), np.diff(V.PUB_PZ))[reported]
    one = np.ones(fi.size)
    whole, lost = (V.f_events("M205", reported, pt, pz, u, one, keep=s) for s in (None, fi < 0))
    share = np.divide(lost, whole, out=np.zeros_like(lost), where=whole != 0)
    number = np.cumsum(reported).reshape(V.MUON) - 1
    order = [number[b["ip"] - 1, b["iz"] - 1] for b in values]
    need(sorted(order) == list(range(V.N_REPORTED)) and set(shares) == {b["bin"] for b in values}, "the record is not on the 205 bins")
    rel = float(np.max(np.abs(got[order] / [b["ours"] for b in values] - 1)))
    dev = float(np.max(np.abs(share[order] - [shares[b["bin"]] for b in values])))
    need(rel <= 1e-9 and dev <= 1e-9, f"control 6: {rel:.3e} relative, {dev:.3e} absolute, limits 1e-9")
    return {"bins": len(order), "events": int(fi.size), "values, largest relative difference": rel, "left-out shares, largest difference": dev, "pass": True}


def read_set(tsv: Path, name: str, root: Path) -> dict:
    """Every file of one copied set: its size and digest; each union histogram and product: form, and control 1 on the pair."""
    rows = [ln.split("\t") for ln in Path(tsv).read_text().splitlines()]
    rows = [r for r in rows if r[0] == name]
    need(rows and len({r[3] for r in rows}) == len(rows), f"{name}: no rows, or a file twice")
    files, out = Files(), {"files": 0, "bytes": 0, "products": 0, "union histograms": 0, "pairs that pass control 1": 0}
    path = {r[3]: r for r in rows}
    for _, sha, size, p in rows:
        raw = files.raw(root / p, sha)
        need(len(raw) == int(size), f"{p}: {len(raw)} bytes")
        out["files"] += 1
        out["bytes"] += len(raw)
        if not p.endswith(".union.npz"):
            continue
        out["union histograms"] += 1
        q = str(Path(p).parent.parent / Path(p).name.replace(".union.npz", ".npz"))
        if q in path:
            stem = Path(q).name.removesuffix(".npz")
            pair = {"product": (root / q, path[q][1]), "side": (root / p, sha)}
            member(files, pair, stem, next((c[stem] for c in expected().values() if stem in c), {}))
            out["products"] += 1
            out["pairs that pass control 1"] += 1
    return out


def compare_step(files: Files, a) -> int:
    need(not a.out.exists(), f"{a.out} exists")
    c = parse(files.raw(a.check / "check.json", a.expect_check_sha256), "check.json")
    need(c.get("schema") == "v2-projection-check/1" and c.get("agree") is True, "the projection's arrays were not compared, or did not agree")
    arrays, p = files.npz(a.check / "check.npz", c["check_npz_sha256"]), published(files)
    mine = comparisons(arrays, p, np.array(c["cell16_of_union"]))
    worst, near = over_limit_2(mine, their_comparisons(a.theirs, c["their_controls_sha256"]), full_ratio(arrays, p))
    over = {k: v if np.isfinite(v) else "infinite" for k, v in worst.items() if not v <= 1}
    with open(a.out, "x") as fh:
        json.dump({"schema": "v2-projection-check-comparisons/1", "status": "PRELIMINARY", "check_sha256": a.expect_check_sha256, "numbers": len(worst),
                   "over_a_limit": over, "near_singular": near, "agree": not over, "ours": {k: np.asarray(v).tolist() for k, v in mine.items()}}, fh, indent=1, allow_nan=False)
    print(f"{len(worst)} numbers or lists compared, {len(over)} over a limit; the wider limit was needed for {sum(v['wider_limit_needed'] for v in near.values())}")
    return 3 if over else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    s = {k: sub.add_parser(k, allow_abbrev=False) for k in ("replay", "set", "read", "measure", "published", "compare")}
    s["replay"].add_argument("--files", type=Path, required=True)
    for k, t in (("--tsv", Path), ("--name", str), ("--root", Path)):
        s["set"].add_argument(k, type=t, required=True)
    for k in ("read", "measure"):
        s[k].add_argument("--inputs", type=Path, required=True)
        s[k].add_argument("--expect-inputs-sha256", required=True)
    s["compare"].add_argument("--check", type=Path, required=True)
    s["compare"].add_argument("--expect-check-sha256", required=True)
    for k in ("measure", "compare"):
        s[k].add_argument("--theirs", type=Path, required=True)
        s[k].add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.step == "replay":
            print(json.dumps(replay(a.files), indent=1))
            return 0
        if a.step == "set":
            print(json.dumps({a.name: read_set(a.tsv, a.name, a.root)}, indent=1))
            return 0
        files = Files()
        if a.step == "published":
            p = published(files)
            print(json.dumps({"files at their pins": len(files.seen), "reported bins": int((p["m"] > 0).sum()), "shapes": {k: list(v.shape) for k, v in p.items()}}, indent=1))
            return 0
        if a.step == "compare":
            return compare_step(files, a)
        if a.step == "measure":
            need(not a.out.exists(), f"{a.out} exists")
            check_go(files, parse(files.raw(a.inputs, a.expect_inputs_sha256), "the inputs file"), a.inputs.resolve().parent)
        z, counts = load(a.inputs, a.expect_inputs_sha256, files)
        print(json.dumps(counts, indent=1))
        if a.step == "read":
            return 0
        mine = ours(z)
        worst = over_limit(mine, theirs(a.theirs, a.expect_inputs_sha256))
        over = {k: v if np.isfinite(v) else "infinite" for k, v in worst.items() if not v <= 1}
        a.out.mkdir()
        np.savez_compressed(a.out / "check.npz", **mine)
        (a.out / "check.json").write_text(json.dumps({
            "schema": "v2-projection-check/1", "status": "PRELIMINARY", "inputs_file_sha256": a.expect_inputs_sha256, "counts": counts,
            "arrays": len(worst), "over_a_limit": over, "agree": not over, "their_controls_sha256": digest((a.theirs / "controls.json").read_bytes()),
            "cell16_of_union": z["cell16_of_union"].tolist(), "check_npz_sha256": digest((a.out / "check.npz").read_bytes()),
            "code_sha256": {Path(m).name: digest(Path(m).read_bytes()) for m in (__file__, V.__file__, R.__file__)}}, indent=1, allow_nan=False) + "\n")
        print(f"{len(worst)} arrays compared, {len(over)} over a limit")
        return 3 if over else 0
    except Stop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
