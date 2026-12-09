#!/usr/bin/env python3
"""2b admission at 139.57 MeV: S1's products gate (G3) on all 175 universes, the seed-products gate (G5) and the
zero-seed control (C-ZERO-SEED) on U-C's fetched products and U-A's seed-42 references.

U-C (job ``eav139_u1c``, EAVAIL139-BINDING-U1.md section 9) re-ran S1's P1, P2 and seed block at 139.57 in 24
lanes. These gates run LOCALLY on its fetch; no NERSC contact. They are the 2a gates' logic
(``admission-2a/eavail139_2a_gates.py``, imported, not copied) carried to 2b:

* **G3** is ``s1_controls.products`` through ``s1_assemble.check_universe`` and ``gate_finite`` under the 139.57
  pins (A1 and the product's OWN lane's background), with 2a's identity and reference checks, on U-C lanes 0-15's
  168 universes and on U-A's 7 pilot universes (2a's products gate, re-run). Together they must be exactly
  ``s1_assemble.EXPECT``'s 175.
* **G5** is ``s1_controls.seeds`` (S1-DECLARATION.md section 4, G5) under the same pins: the 80 products of seeds
  45/48/51/54 x b 1-20 carry schema ``s5p-numerics/1``, config R, 5 iterations, B0 at the seed, refinement at
  seed + 3, construction ``data``, ``bootstrap_seed`` b, ``jitter_seed`` 100 + b and float64 coords, and are
  finite and >= 0. The 20 seed-42 references (U-A Set A, lane k's ``rep{k}``, b = 5k+1 .. 5k+5, k = 0-3) pass the
  same check at seed 42.
* **C-ZERO-SEED** (EAVAIL139-V1-DECLARATION.md section 4): for every b, each of the four seeds' 16-cell vector
  ``U @ xsec_flat`` equals the seed-42 vector with the same b bit for bit. Stricter than declared, and stated as
  such: the stored fine ``xsec_flat`` arrays must also be float64 (65,856,) with identical bytes, so a pair that is
  equal on the 16 cells but not on the fine grid FAILS (a STOP for the director's ruling).
* **Backgrounds.** Every lane re-dumped B5. U-C's 24 dumps and U-A's lanes 0-4, 6 and 7 (those whose products are
  read here) must have ``bkg_reco``/``bkg_w``/``bkg_nd`` bitwise equal to U-A lane 4's with equal dtypes, metas
  equal apart from ``seconds``, and ``npz_sha256`` A1. This makes the seed-42 references' backgrounds and U-C's
  the same input.

Before any product is opened, the plan must hold: the fetch receipt is committed (tracked and unchanged from HEAD),
its ``rc.txt`` is 0, every U-C lane config is the committed one (sha pins below), each lane's producer step is its
historical task line (``s1/tasks-prod.tsv``, ``s1/tasks-seed.tsv``) with A1 expected, the fetch manifest lists
exactly the products the configs declare (no row missing, extra, duplicated or malformed), each manifest sha is the
one its step recorded in the lane's ``steps.json`` (which lists exactly the config's two rerun steps, in order, each
with exactly its declared outputs), and each weight-file sha in a config is the one the lane measured. A product is
opened only after its sha and byte count match its manifest row. Receipt files are read as the HEAD blob, and only
when the working copy has its exact bytes. Added to G3 and G5 (read r1): ``xsec_flat`` is stored as float64
(65,856,), and a universe's ``flux_universe_file`` is its lane producer's ``--flux-universe-file``.

Output is PASS/FAIL/REFUSED lines, never a cross-section value (the H2 rule); earlier PASS lines may precede a
final STOP. The admission result is the final line and the exit status: 0 only after ``ALL PASS``.
Assumptions: one serial run (``pins()`` is not re-entrant) on read-only local copies that nothing rewrites between
the sha check and the load.

MEASURES: G3, G5 and C-ZERO-SEED on the fetched products. CANNOT AUTHORIZE: the 2b admission (the director
records it), order 4, the printed zero seed term, or any claim.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[6]
_A2 = Path(__file__).resolve().parent.parent / "admission-2a"
if str(_A2) not in sys.path:
    sys.path.insert(0, str(_A2))
import eavail139_2a_gates as g2a  # noqa: E402

sa, sc, Refused, same_bytes, pins = g2a.sa, g2a.sc, g2a.Refused, g2a.same_bytes, g2a.pins

E = g2a.E
BU = f"{E}/binding-u1"
S1T = "docs/orchestration/state/measurement-paper/5d-community-20261024/s1"
DEFINITION = "nd-unfolding/pv-ladder/readouts/h2_definition.json"   # sa.fine_map checks both of its digests
# Each record, with the sha256 it had when this gate was written (shasum -a 256 at origin/main 6ed069ba; the U-C
# configs are unchanged since the U-C connect's merge 5d1499bd).
RECORDS = {
    "tasks-prod": (f"{S1T}/tasks-prod.tsv", "bb32d9180cdf64cef22ffa378591d86af7a65abaab263a3c9ab4840acee75896"),
    "tasks-seed": (f"{S1T}/tasks-seed.tsv", "4425a91e17b5480658691705e4e1a2194c69049fc48868da7ed035d8a09c2a4c"),
    "config0": (f"{BU}/config-uc-lane0.json", "305f18f3cb5f00afdbf84e9190295d40e14899cbba69e0f6bcc02f5f2a4bed1d"),
    "config1": (f"{BU}/config-uc-lane1.json", "5bb7b4c14a7a86df5a65363c0f47f2a9ff53f818f0e54330370ad3b8d3f907f1"),
    "config2": (f"{BU}/config-uc-lane2.json", "d2af43f9c66a9ae057b2108582d975d181bff513139d8fc906c88245d2d2b6cd"),
    "config3": (f"{BU}/config-uc-lane3.json", "b24be6b7e547453704776bf53718437ede60dc1e18d4b9e33dc8aa9c1b7475d7"),
    "config4": (f"{BU}/config-uc-lane4.json", "79fc5190c2889bc2e97592e376d1bbb95164ac692239bf95ee328aa22064815b"),
    "config5": (f"{BU}/config-uc-lane5.json", "c69a0778671e8730544b6e02624045408a7029f33f1b19947f0f943b7d1c596b"),
    "config6": (f"{BU}/config-uc-lane6.json", "5dc1c2d520d96e4adfa583bb2f8090d3e381cd00265afc98444b3c59e84d7701"),
    "config7": (f"{BU}/config-uc-lane7.json", "533edb293589840a4adfe3afb4fcf4ac2721811dddb5a03f5dbc539148a65fbc"),
    "config8": (f"{BU}/config-uc-lane8.json", "2ebadb068146a102f44f0e0e81f2109931c42d016e1d0565bd95160fbdd263a5"),
    "config9": (f"{BU}/config-uc-lane9.json", "da48452e9b04dad32f9de2762eeb1ce5a4ce3a0d6105af4f173d5c3470f3a025"),
    "config10": (f"{BU}/config-uc-lane10.json", "000db06a2e4ac7c3dc48f90bebdc2db358fb8913fae110f363d0e85df055dc90"),
    "config11": (f"{BU}/config-uc-lane11.json", "9ea8b1b0592080516f1e9874caac1ea9ddd0fdf1d5cf5f6cd2f920c2c8fb82c8"),
    "config12": (f"{BU}/config-uc-lane12.json", "28953a1ca319c5e5ba46c04a1351b5054a87e3d03c369c65349272a865d0f9ae"),
    "config13": (f"{BU}/config-uc-lane13.json", "cdcec22a531ccd8cc8a079240ac8d486bac5845bd39827863382ed7d59720552"),
    "config14": (f"{BU}/config-uc-lane14.json", "81534718f699c3a7af0f284a33eaa14d7525ad725eddbd1aa81658d48f98d701"),
    "config15": (f"{BU}/config-uc-lane15.json", "fa4ee74c1a93862568a84396f65756543771b38a70bf5e09e885270f795cd5a9"),
    "config16": (f"{BU}/config-uc-lane16.json", "2bbb8bff3123e2c7c4004029346c5c72e566d22c189eefee76f2defe1e34eaa8"),
    "config17": (f"{BU}/config-uc-lane17.json", "b7f25ac063950d606c6c6a9ca0c6d93f9f4db5bf96cf83b99f00dfddcd4cb431"),
    "config18": (f"{BU}/config-uc-lane18.json", "9077e72dddf7fade7c17a6743ae94e00c1fe9597e8cae6072bca36fecda610d3"),
    "config19": (f"{BU}/config-uc-lane19.json", "41267499adf147b4a6db7d66fe7f4ee122d24b007e33d4a668a4c962b1be1106"),
    "config20": (f"{BU}/config-uc-lane20.json", "268e0a6cb52ac6e27f1501d79b9d5155bb40c9f1427a8cd36c3c3c443e491d51"),
    "config21": (f"{BU}/config-uc-lane21.json", "705a22bbfd85e5dbe1692b78044b68ea080118147a1daecacb1d59b1873ffa44"),
    "config22": (f"{BU}/config-uc-lane22.json", "b4af4d8a3ac233b5fc018d1ec6ffe7fe2ac935f8ca77edcebd9275ca33a4d462"),
    "config23": (f"{BU}/config-uc-lane23.json", "9efb04a868619727b4871fd955bbc31b6d49feaadb6143519a207510268f4ac6"),
}
LANES = tuple(range(24))
PROD_LANES, SEED_LANES = LANES[:16], LANES[16:]
SEEDS = (45, 48, 51, 54)
REPLICAS = tuple(range(1, 21))
UA_BKG_LANES = (0, 1, 2, 3, 4, 6, 7)
UA_BKG_REF = 4
RECEIPT_RE = re.compile(rf"{re.escape(BU)}/receipts/fetch-uc-\d{{8}}")
HEX64 = g2a.HEX64
HEADER = ("the fetched U products (*.npz, not committed; the connect checked each against steps.json): "
          "sha256, bytes, path")   # U-A's npz.manifest.txt line 1; uc_receipt.py writes the same


def ua_ref(b: int) -> tuple[int, str]:
    """U-A Set A's seed-42 row for b (1-20): lane k = (b-1)//5, rep{k}."""
    k = (b - 1) // 5
    return k, f"./out/lane{k}/out/rep{k}/data_b{b}_j{100 + b}.npz"


def record(name: str) -> Path:
    rel, want = RECORDS[name]
    p = REPO / rel
    got = g2a.sha256(p)
    if got != want:
        raise Refused(f"record {rel}: sha256 {got} != {want}")
    return p


def committed(rel: str) -> str:
    """The text of a receipt file as committed at HEAD: the fetch receipt is committed before it is read. The
    working copy must be a regular file with the HEAD blob's exact bytes (so an index flag such as assume-unchanged
    cannot hide an edit), and the HEAD blob is what is parsed (read r1 MAJOR 3)."""
    p = REPO / rel
    if subprocess.run(["git", "-C", str(REPO), "ls-files", "--error-unmatch", "--", rel],
                      capture_output=True).returncode:
        raise Refused(f"{rel} is not tracked")
    blob = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"HEAD:{rel}"], capture_output=True)
    if blob.returncode:
        raise Refused(f"{rel} is not in HEAD")
    if p.is_symlink() or not p.is_file():
        raise Refused(f"{rel}: missing or not a regular file")
    if p.read_bytes() != blob.stdout:
        raise Refused(f"{rel} differs from HEAD")
    return blob.stdout.decode()


def strict_manifest(text: str) -> tuple[dict[str, str], dict[str, int]]:
    """npz.manifest.txt: U-A's header line, then ``sha256  bytes  ./path`` rows; any other row REFUSES.
    Returns ({./path: sha256}, {./path: bytes})."""
    lines = text.splitlines()
    if not lines or lines[0] != HEADER:
        raise Refused(f"fetch manifest header is {lines[:1]!r}, not U-A's")
    out, size = {}, {}
    for n, line in enumerate(lines[1:], 2):
        t = line.split()
        if len(t) != 3 or not HEX64.fullmatch(t[0]) or not t[1].isdigit() or not t[2].startswith("./out/lane"):
            raise Refused(f"fetch manifest line {n} is malformed: {line[:120]!r}")
        if t[2] in out:
            raise Refused(f"fetch manifest lists {t[2]} twice")
        out[t[2]] = t[0]
        size[t[2]] = int(t[1])
    return out, size


def opened(fetch: Path, rel: str, man: tuple[dict[str, str], dict[str, int]]) -> Path:
    """g2a.product (sha match, regular file), and the byte count its manifest row records."""
    p = g2a.product(fetch, rel, man[0])
    if p.stat().st_size != man[1][rel]:
        raise Refused(f"{rel}: {p.stat().st_size} bytes, not the manifest's {man[1][rel]}")
    return p


def stored(p: Path) -> str:
    """'' when xsec_flat is stored as float64 (65,856,); else the reason (read r1 MAJOR 1: a complex or 2-D array
    passes gate_finite after its conversion)."""
    raw = np.load(p, allow_pickle=False)["xsec_flat"]
    n = int(np.prod(sa.s1.fine_shape()))
    return "" if raw.dtype == np.float64 and raw.shape == (n,) else f"xsec_flat stored as {raw.dtype} {raw.shape}"


def flux_file(p: Path, band: str, want: str | None) -> str:
    """'' when the universe names its lane's staged flux file (or none, outside Flux); check_universe only asks a
    Flux universe for a truthy path (read r1 MAJOR 1)."""
    got = g2a.meta_of(p).get("flux_universe_file")
    if got == want or (got is None and band != sa.FLUX):
        return ""
    return f"flux_universe_file {got!r} is not the lane's {want!r}"


def argv_of(av: list[str], flag: str) -> str:
    for i, a in enumerate(av):
        if a == flag and i + 1 < len(av):
            return av[i + 1]
        if a.startswith(flag + "="):
            return a[len(flag) + 1:]
    raise Refused(f"argv has no {flag}")


def task_lines(name: str, prefix: str) -> list[list[str]]:
    return [r.split("\t") for r in record(name).read_text().splitlines() if r.startswith(prefix)]


def lane_plan(k: int, a1: str, prod: list[list[str]], seed: list[list[str]]) -> dict:
    """Lane k's config, checked against its historical task line: its background and products, as fetch paths."""
    c = json.loads(record(f"config{k}").read_text())
    ns = f"/pscratch/sd/j/josephrb/eav139-u1c/lane{k}"
    if (c.get("family"), c.get("ns")) != (f"lane{k}", ns):
        raise Refused(f"config{k}: family/ns {(c.get('family'), c.get('ns'))}")
    rr = [s for s in c["steps"] if s["kind"] == "rerun"]
    if [s["name"] for s in rr][:1] != ["rerun-bkg"] or len(rr) != 2 or rr[0]["outputs"] != [f"{ns}/out/bkg/bkg_dump.npz"]:
        raise Refused(f"config{k}: rerun steps {[s['name'] for s in rr]}")
    st = rr[1]
    if argv_of(st["argv"], "--expect-npz-sha256") != a1:
        raise Refused(f"config{k} {st['name']}: does not expect A1")
    fetch_rel = lambda p: "./out/lane%d/out/%s" % (k, p[len(ns) + 5:]) if p.startswith(ns + "/out/") else None
    if k in PROD_LANES:
        hist = prod[k]
        uni = argv_of(st["argv"], "--universes")
        if st["name"] != f"rerun-{hist[0]}" or uni != argv_of(hist, "--universes"):
            raise Refused(f"config{k} {st['name']}: universes are not tasks-prod.tsv's {hist[0]}")
        items = [tuple(u.split(":")) for u in uni.split(",")]
        want = [f"{ns}/out/{hist[0]}/S1_{b}_{i}.npz" for b, i in items]
    else:
        hist = seed[k - SEED_LANES[0]]
        s, pairs = argv_of(st["argv"], "--estimator-seed"), argv_of(st["argv"], "--pairs")
        if st["name"] != f"rerun-{hist[0]}" or (s, pairs) != (argv_of(hist, "--estimator-seed"), argv_of(hist, "--pairs")):
            raise Refused(f"config{k} {st['name']}: seed/pairs are not tasks-seed.tsv's {hist[0]}")
        items = []
        for pr in pairs.split(","):
            b, j = (int(x) for x in pr.split(":"))
            if j != 100 + b:
                raise Refused(f"config{k}: pair {pr} is not b:100+b")
            items.append((int(s), b))
        want = [f"{ns}/out/{hist[0]}/S1seed{s}_b{b}_j{100 + b}.npz" for s, b in items]
    if st["outputs"] != want:
        raise Refused(f"config{k} {st['name']}: outputs are not its task line's products")
    flux = argv_of(st["argv"], "--flux-universe-file") if k in PROD_LANES else None
    return {"k": k, "config": c, "ns": ns, "step": st["name"], "items": items, "flux": flux,
            "outputs": {"rerun-bkg": rr[0]["outputs"], st["name"]: want},
            "bkg": fetch_rel(rr[0]["outputs"][0]), "products": [fetch_rel(p) for p in want],
            "abs": dict(zip([fetch_rel(p) for p in [rr[0]["outputs"][0], *want]], [rr[0]["outputs"][0], *want]))}


def lane_receipt(lp: dict, receipt: str, man: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """Lane k's steps.json (committed): each fetched product's manifest sha is the sha the lane recorded for it, and
    each config verify sha is the one the lane measured. Returns (bank_listed, detector_listed)."""
    k = lp["k"]
    log = json.loads(committed(f"{receipt}/out/lane{k}/out/steps.json"))
    reruns = [s for s in log if s.get("kind") == "rerun"]
    if [s.get("step") for s in reruns] != list(lp["outputs"]):
        raise Refused(f"lane {k}: steps.json rerun steps {[s.get('step') for s in reruns]}, not {list(lp['outputs'])}")
    recorded = {}
    for s in reruns:                       # each step, its own outputs exactly (read r1 MAJOR 2)
        if s.get("rc") != 0:
            raise Refused(f"lane {k} {s.get('step')}: steps.json rc {s.get('rc')!r}")
        if sorted(s.get("outputs") or {}) != sorted(lp["outputs"][s["step"]]):
            raise Refused(f"lane {k} {s['step']}: steps.json outputs are not the step's declared outputs")
        recorded.update(s["outputs"])
    for rel, ab in lp["abs"].items():
        if recorded.get(ab) != man[0][rel]:
            raise Refused(f"lane {k} {rel}: manifest sha {man[0][rel]} is not steps.json's {recorded.get(ab)}")
    measured = {s["path"]: (s.get("sha256"), s.get("expect")) for s in log if s.get("kind") == "verify"}
    bank, det = {}, {}
    for s in lp["config"]["steps"]:
        if s["kind"] != "verify":
            continue
        if measured.get(s["path"]) != (s["sha256"], s["sha256"]):
            raise Refused(f"lane {k} {s['name']}: config sha {s['sha256']} is not the measured {measured.get(s['path'])}")
        parent, _, name = s["path"].rpartition("/")
        if parent.endswith("/bank_v2") and name.endswith(".npy"):
            bank[s["path"]] = s["sha256"]
        elif parent.endswith("/bank_detector_v2"):
            det[name] = s["sha256"]
    return bank, det


def plan_lanes(a1: str | None = None) -> list[dict]:
    """The 24 lane plans from the committed configs and task tables (no receipt, no product)."""
    a1 = a1 or g2a.a1_sha()
    prod, seed = task_lines("tasks-prod", "s1_prod_"), task_lines("tasks-seed", "s1_seed")
    if [r[0] for r in prod] != [f"s1_prod_{k}" for k in PROD_LANES] or len(seed) != len(SEED_LANES):
        raise Refused("the historical task tables do not have 16 production and 8 seed lines")
    return [lane_plan(k, a1, prod, seed) for k in LANES]


def plan(receipt: str, a1: str) -> tuple[tuple[dict[str, str], dict[str, int]], list[dict]]:
    """Every check that needs no product: REFUSES on the first failure."""
    if not RECEIPT_RE.fullmatch(receipt):
        raise Refused(f"--receipt {receipt!r} is not {BU}/receipts/fetch-uc-YYYYMMDD")
    if committed(f"{receipt}/rc.txt").strip() != "0":
        raise Refused(f"{receipt}/rc.txt is not 0")
    man = strict_manifest(committed(f"{receipt}/npz.manifest.txt"))
    lanes = plan_lanes(a1)
    want = {r for lp in lanes for r in (lp["bkg"], *lp["products"])}
    if set(man[0]) != want:
        raise Refused(f"fetch manifest rows differ from the configs' products: missing {sorted(want - set(man[0]))[:3]}, "
                      f"extra {sorted(set(man[0]) - want)[:3]}")
    uni = [it for lp in lanes[:16] for it in lp["items"]] + [(b, i) for b, i, _, _ in g2a.PILOT]
    expect = sorted((b, str(i)) for b, n in sa.EXPECT.items() for i in range(n))
    if sorted(uni) != expect:
        raise Refused(f"the universes are not s1_assemble.EXPECT's {len(expect)} (got {len(uni)}, {len(set(uni))} distinct)")
    seeds = sorted(it for lp in lanes[16:] for it in lp["items"])
    if seeds != sorted((s, b) for s in SEEDS for b in REPLICAS):
        raise Refused(f"the seed products are not seeds {SEEDS} x b 1-20 (got {len(seeds)})")
    for lp in lanes:
        lp["bank"], lp["det"] = lane_receipt(lp, receipt, man)
    return man, lanes


def backgrounds(uc_fetch: Path, man, ua_fetch: Path, ua_man, a1: str, lanes: list[dict]) -> bool:
    """Every background read here: made from A1, and bitwise U-A lane 4's apart from the meta's seconds."""
    paths = {("ua", k): opened(ua_fetch, f"./out/lane{k}/out/bkg/bkg_dump.npz", ua_man) for k in UA_BKG_LANES}
    paths.update({("uc", lp["k"]): opened(uc_fetch, lp["bkg"], man) for lp in lanes})
    ref = ("ua", UA_BKG_REF)
    z = {key: np.load(p, allow_pickle=False) for key, p in paths.items()}
    metas = {key: json.loads(str(z[key]["meta"])) for key in z}
    strip = {key: {k: v for k, v in m.items() if k != "seconds"} for key, m in metas.items()}
    ok = True
    for key in paths:
        name = f"bkg_{key[0]}_lane{key[1]}"
        ok &= sc.report(f"{name}_made_from_A1", metas[key].get("npz_sha256") == a1, f"npz_sha256 {metas[key].get('npz_sha256')}")
        if key == ref:
            continue
        same = all(same_bytes(z[key][a], z[ref][a]) for a in g2a.BKG_ARRAYS)
        ok &= sc.report(f"{name}_arrays_equal_ua_lane{UA_BKG_REF}", same, "background arrays differ")
        ok &= sc.report(f"{name}_meta_equal_ua_lane{UA_BKG_REF}_but_seconds", strip[key] == strip[ref], "meta differs")
    return ok


def pilot_extra(ua_fetch: Path, ua_man) -> bool:
    """For U-A's 7 pilot universes (G3 by g2a.products_gate), the two checks this gate adds: the stored array, and
    the flux file the lane config passed."""
    ok = True
    for band, idx, lane, step in g2a.PILOT:
        p = opened(ua_fetch, f"./out/lane{lane}/out/s1_pilot_{step}/S1_{band}_{idx}.npz", ua_man)
        st = [s for s in json.loads(g2a.record(f"config{lane}").read_text())["steps"]
              if s["name"] == f"rerun-s1_pilot_{step}"]
        if len(st) != 1:
            raise Refused(f"U-A config{lane} has no single rerun-s1_pilot_{step}")
        why = stored(p) or flux_file(p, band, argv_of(st[0]["argv"], "--flux-universe-file"))
        ok &= sc.report(f"{p.name}_stored_and_flux_file", not why, why)
    return ok


def universes(uc_fetch: Path, man, a1: str, lanes: list[dict]) -> bool:
    """G3 on U-C lanes 0-15's 168 universes (U-A's 7 run through g2a.products_gate and pilot_extra)."""
    ok = True
    for lp in lanes[:16]:
        for (band, idx), rel in zip(lp["items"], lp["products"]):
            p = opened(uc_fetch, rel, man)
            why = (g2a.identity_and_references(p, band, idx, lp["bank"], lp["det"]) or stored(p)
                   or flux_file(p, band, lp["flux"]))
            if why:
                ok &= sc.report(p.name, False, why)
                continue
            try:
                with pins(a1, man[0][lp["bkg"]]):
                    sa.check_universe(p, band, lp["bank"], lp["det"])
            except SystemExit as e:
                ok &= sc.report(p.name, False, str(e))
                continue
            good, why = sc.gate_finite(p)
            ok &= sc.report(p.name, good, why)
    return ok


def seed_meta(p: Path, s: int, b: int, a1: str, bkg: str, label: str) -> bool:
    try:
        with pins(a1, bkg):
            sa.check_meta(p, "s5p-numerics/1", seed=s, expect={"construction": "data", "bootstrap_seed": b,
                                                                "jitter_seed": 100 + b, "coords": "float64"})
    except SystemExit as e:
        return sc.report(label, False, str(e))
    why = stored(p)
    if why:
        return sc.report(label, False, why)
    good, why = sc.gate_finite(p)
    return sc.report(label, good, why)


def seeds_and_zero(uc_fetch: Path, man, ua_fetch: Path, ua_man, a1: str, lanes: list[dict]) -> bool:
    """G5 on the 20 seed-42 references and the 80 seed products, then C-ZERO-SEED pair by pair."""
    ok = True
    refs, got = {}, {}
    for b in REPLICAS:
        k, rel = ua_ref(b)
        refs[b] = opened(ua_fetch, rel, ua_man)
        ok &= seed_meta(refs[b], 42, b, a1, ua_man[0][f"./out/lane{k}/out/bkg/bkg_dump.npz"], f"seed42_ref_{refs[b].name}")
    for lp in lanes[16:]:
        for (s, b), rel in zip(lp["items"], lp["products"]):
            got[s, b] = opened(uc_fetch, rel, man)
            ok &= seed_meta(got[s, b], s, b, a1, man[0][lp["bkg"]], got[s, b].name)
    U = sa.functional_matrix(sa.fine_map(REPO / DEFINITION))
    n = int(np.prod(sa.s1.fine_shape()))
    for b in REPLICAS:
        raw_ref = np.load(refs[b], allow_pickle=False)["xsec_flat"]
        for s in SEEDS:
            label = f"zero_seed_s{s}_b{b}"
            raw = np.load(got[s, b], allow_pickle=False)["xsec_flat"]
            if any(r.dtype != np.float64 or r.shape != (n,) for r in (raw, raw_ref)):
                ok &= sc.report(label, False, f"xsec_flat stored as {[(str(r.dtype), r.shape) for r in (raw, raw_ref)]}, "
                                              f"not float64 ({n},)")
                continue
            cells = same_bytes(U @ sa.xs(got[s, b]), U @ sa.xs(refs[b]))
            fine = same_bytes(raw, raw_ref)
            ok &= sc.report(label, cells and fine, "16-cell vector differs from seed 42's" if not cells else
                            "16-cell vector equal, the fine xsec_flat differs (stricter than declared)")
    return ok


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--receipt", required=True, help=f"the committed U-C fetch receipt, {BU}/receipts/fetch-uc-YYYYMMDD")
    ap.add_argument("--fetch", type=Path, required=True, help="the directory holding the U-C fetch's ./out tree")
    ap.add_argument("--ua-fetch", type=Path, required=True, help="the directory holding the U-A fetch's ./out tree")
    a = ap.parse_args(argv)
    try:
        ua_man, a1 = strict_manifest(g2a.record("manifest").read_text()), g2a.a1_sha()
        if ua_man[0] != g2a.fetch_manifest():
            raise Refused("U-A's manifest parses differently under the strict reader")
        man, lanes = plan(a.receipt, a1)
        ok = backgrounds(a.fetch, man, a.ua_fetch, ua_man, a1, lanes)
        ok &= g2a.products_gate(a.ua_fetch, ua_man[0], a1)
        ok &= pilot_extra(a.ua_fetch, ua_man)
        ok &= universes(a.fetch, man, a1, lanes)
        ok &= seeds_and_zero(a.fetch, man, a.ua_fetch, ua_man, a1, lanes)
    except Refused as e:
        print(f"REFUSED {e}", flush=True)
        ok = False
    except (Exception, SystemExit) as e:   # a malformed record or product, or s1_assemble's SystemExit (the H2
        print(f"REFUSED {type(e).__name__}: {e}", flush=True)   # definition): the reason, never a traceback-only exit
        ok = False
    print(f"{'ALL PASS' if ok else 'STOP'} 2b-admission (G3 175 universes, G5 100 seed products, C-ZERO-SEED 80 pairs)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
