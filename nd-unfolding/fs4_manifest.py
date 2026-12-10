#!/usr/bin/env python3
"""Fix study step (iv), the T0 cells: the pairing manifest and the reuse checks (W4).

Spec: docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/
STEP4-T0-INTERFACE-SPEC.md (§3 W4, §4 tests 5-6, §9 P5/Q1/Q2/Q3); declaration FIX-STUDY-DECLARATION.md §4.2.

    fs4_manifest.py build --root <fs4 root> --products <products.tsv> --mode smoke --queue <smoke.tsv> --repo . --out J
    fs4_manifest.py build --root <fs4 root> --products <products.tsv> --mode full --repo . --out J

ONE ROW PER PRODUCT, built from the product's own ``meta``: cell, writer, code sha256, input digests, truth, split
seed, pseudo-seed, jitter seed, and a row-identity digest. The cell's B factor is read ONLY from
``meta["code_sha256"]["candidate"]``. ``meta["config"]`` reads "R" on every product, B0 ones included, because the
bound parsers accept nothing else; it is never read here.

THE NEW PRODUCTS are the lines of W3's ``products.tsv`` (cell, family, name, role, task_id, relpath, reuses). The
smoke takes only the lines whose task_id is in the smoke's queue. Every new product, the (T0,R) witness reruns
included, carries the wrapper's block ``meta["fs4"]`` (schema fs4-t0-product/1). Q1's roles are recorded: E_bkg of
(T0,B0) is its B ``nominal`` row, and E_bkg of (T0,R) is the B witness rerun (role ``witness;E_bkg``).

THE REUSED PRODUCTS are (T0,R)'s S and B families (FD-STAB's 52 + 18 control products) and its C3 family (s5e's 40
R assessment products). Mode ``full`` reads all 110; mode ``smoke`` reads only the ones a witness names.

ROW IDENTITY (Q3): sha256 of the canonical JSON of the experiment info, split key, pseudo-seed, jitter seed, the truth
digests, the two input digests and, for closures, the hypothesis and alternative sha256. No cell-factor field enters
it. Inside a cell the identities are unique, except FD-STAB §3.2's determinism pair (B's ``nominal`` and
``A7_mnvtune`` are one closure), whose identities must be EQUAL.

PAIRING (§4.2): rows are matched across the two cells by (family, name). A pair whose identity, input digests, truth,
seeds, writer schema or settings differ REFUSES. Code digests are recorded on each row and are not compared: they are
how a cell is realized.

REUSE CREDIT (§4.2, P5): a reused family is credited only if (a) every product's sha256, of the bytes read here, equals
its committed pin: FD-STAB's full/SHA256SUMS for S and B; for C3 BOTH stage0/INVENTORY.sha256 and the HPSS manifest
SHA256SUMS.f0b; (b) every row pairs with the new cell's row; (c) every witness rerun of the family equals its reused
product (Q2). A family that fails needs the fallback rows.

WITNESS EQUALITY (Q2): every array other than ``meta`` equal in dtype, shape and bytes; and every ``meta`` field
equal, except a closed list: ``slurm_job``, ``slurm_step``, the timings (``seconds_load``, ``seconds_unfold``,
``refinement.seconds``), output paths and host names (the three writers record none), the code digests
(``code_sha256`` and ``stability_probe.code_sha256``, recorded side by side), and the wrapper's own block ``fs4``.
The two cell factors stored inside ``code_sha256`` (``candidate``, ``candidate_refine_override``) ARE compared.

READS: every product is opened once, O_RDONLY | O_NOFOLLOW | O_NOATIME, and its sha256, arrays and meta all come from
those bytes. On a platform without O_NOATIME nothing under /pscratch or /global is opened. numpy and the standard
library only.

EXIT: 0 the manifest is built with no refusal; 3 INCOMPLETE (a listed product is missing); 4 STOP (a refusal). The
manifest is written in every case. A family that is not credited is data, not a refusal: the readout rules on it.

MEASURES: which products pair and which reused products are credited. CANNOT AUTHORIZE: any compute, or any reading
of a gate (fs4_readout.py reads G3(b); the compute-director rules on every STOP).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

SCHEMA = "fs4-t0-manifest/1"
PRODUCT_SCHEMA = "fs4-t0-product/1"
CELLS = {"T0R": ("T0", "R"), "T0B0": ("T0", "B0")}
FAMILIES = ("S", "B", "C3", "E")
REUSED_FAMILIES = ("S", "B", "C3")
ROLES = ("", "E_bkg", "E_sig")  # a line's role column may add "witness", joined by ";"
ENTRY_OF = {"S": "probe-stability", "B": "probe-closure", "E": "probe-closure", "C3": "s5e-candidate"}  # W1's entry
WRITER = {"S": "s5p-numerics/1", "B": "s5p-null-experiment/1", "C3": "s5n-unfold/1", "E": "s5p-null-experiment/1"}
DETERMINISM_PAIR = ("nominal", "A7_mnvtune")  # FD-STAB §3.2: one closure under two names
RC_INCOMPLETE, RC_STOP = 3, 4

STATE = "docs/orchestration/state/measurement-paper"
FD_SUMS = f"{STATE}/5d-community-20261024/fd/receipts-stab-a1r/full/SHA256SUMS"
FD_ROOT = "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104"
FD_PREFIX = {"S": "runs/control/stability/", "B": "runs/control/closure/"}
C3_INVENTORY = f"{STATE}/5d-design-20261023/stage0/INVENTORY.sha256"
C3_F0B = f"{STATE}/5d-community-20261024/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.f0b"
C3_DIR = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal"
C3_RECORD_DIR = C3_DIR  # the two committed records spell each product by this path
C3_SEEDS = tuple(range(800000, 800040))
N_REUSED = {"S": 52, "B": 18, "C3": 40}
JITTERS = tuple(range(1, 52))
NOATIME_ONLY = ("/pscratch/", "/global/")

# Q2's closed list, as paths into meta. A path here, and everything below it, is not compared.
EXCLUDED = (("slurm_job",), ("slurm_step",), ("seconds_load",), ("seconds_unfold",), ("refinement", "seconds"),
            ("code_sha256",), ("stability_probe", "code_sha256"), ("fs4",))
# ... except these two, which are cell factors stored inside code_sha256, not digests.
FACTORS_IN_DIGESTS = (("code_sha256", "candidate"), ("code_sha256", "candidate_refine_override"))
NAMED_BUT_ABSENT = ("output paths", "host names")  # on Q2's list; no writer records such a field at this code

SETTINGS = {
    "s5p-numerics/1": ("iters", "estimator_seed", "bootstrap_seed", "construction", "capacity", "jitter_mode", "coords"),
    "s5p-null-experiment/1": ("iters", "estimator_seed", "capacity", "development", "nuisance_draw", "detector_bands",
                              "model_bands"),
    "s5n-unfold/1": ("iters", "estimator_seed", "bootstrap_seed", "bkg_mode", "no_background", "prior_matches_truth",
                     "permute_seed", "data"),
}
PAIRED_FIELDS = ("row_identity", "inputs", "truth", "split", "pseudo_seed", "jitter_seed", "writer_schema", "settings")
_SUM_LINE = re.compile(r"^([0-9a-f]{64})  (\S.*)$")
_HEX = re.compile(r"^[0-9a-f]{64}$")


class Refusal(Exception):
    """A product, list or record that cannot enter the manifest."""


class Missing(Exception):
    """A listed product that is not there: the run is incomplete."""


# ------------------------------------------------------------------------------------------------------ reading
def norm(path) -> str:
    return os.path.abspath(str(path))


def read_bytes(path) -> bytes:
    """The file's bytes through one O_NOATIME open. No retry without the flag."""
    p = norm(path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    noatime = getattr(os, "O_NOATIME", None)
    if noatime is None:
        if p.startswith(NOATIME_ONLY):
            raise Refusal(f"this platform has no O_NOATIME: {p} is not opened")
    else:
        flags |= noatime
    try:
        fd = os.open(p, flags)
    except FileNotFoundError:
        raise Missing(p) from None
    except OSError as exc:
        raise Refusal(f"{p}: cannot be opened O_NOATIME ({exc.strerror}); there is no plain retry") from None
    try:
        chunks = []
        while True:
            c = os.read(fd, 1 << 22)
            if not c:
                break
            chunks.append(c)
    finally:
        os.close(fd)
    return b"".join(chunks)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def array_digest(a: np.ndarray) -> dict:
    a = np.asarray(a)
    return {"dtype": str(a.dtype), "shape": [int(n) for n in a.shape],
            "sha256": sha256_bytes(np.ascontiguousarray(a).tobytes())}


def read_product(path) -> dict:
    """sha256, the arrays' digests, finiteness and meta of one product, all from one read."""
    data = read_bytes(path)
    try:
        z = np.load(io.BytesIO(data), allow_pickle=False)
        names = sorted(z.files)
        if "meta" not in names or "xsec_flat" not in names:
            raise ValueError(f"arrays {names}: no meta or no xsec_flat")
        meta = json.loads(str(z["meta"]))
        arrays = {n: z[n] for n in names if n != "meta"}
    except Exception as exc:  # a truncated or foreign file
        raise Refusal(f"{norm(path)}: not a product ({type(exc).__name__}: {exc})") from None
    if not isinstance(meta, dict):
        raise Refusal(f"{norm(path)}: meta is not an object")
    finite = all(bool(np.all(np.isfinite(a))) for a in arrays.values() if np.issubdtype(a.dtype, np.number))
    return {"path": norm(path), "sha256": sha256_bytes(data), "arrays": {n: array_digest(a) for n, a in arrays.items()},
            "finite": finite, "meta": meta}


# ----------------------------------------------------------------------------------------------------- the pins
def read_sums(path: Path) -> dict:
    """{path: sha256} of a committed sha256sum file. A malformed line or a path listed twice refuses."""
    out = {}
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        m = _SUM_LINE.match(line)
        if not m:
            raise Refusal(f"{path}:{i}: not a sha256sum line")
        if m.group(2) in out:
            raise Refusal(f"{path}:{i}: {m.group(2)} is listed twice")
        out[m.group(2)] = m.group(1)
    return out


def reused_pins(repo: Path, fd_root=None, c3_dir=None) -> dict:
    """family -> {absolute path: {"sha256": pin, "records": [...], "pins": [...]}}; the committed sets, complete.

    S and B: FD-STAB's full/SHA256SUMS, the lines under runs/control/. C3: the 40 seeds, each in BOTH records (P5); a
    product missing from either, or with two different pins, has no pin and cannot be credited."""
    repo, fd_root, c3_dir = Path(repo), fd_root or FD_ROOT, c3_dir or C3_DIR
    fd = read_sums(repo / FD_SUMS)
    out = {}
    for fam in ("S", "B"):
        out[fam] = {norm(Path(fd_root) / rel): {"sha256": sha, "records": [FD_SUMS], "pins": [sha]}
                    for rel, sha in fd.items() if rel.startswith(FD_PREFIX[fam])}
    inv, f0b = read_sums(repo / C3_INVENTORY), read_sums(repo / C3_F0B)
    out["C3"] = {}
    for seed in C3_SEEDS:
        key = f"{C3_RECORD_DIR}/nominal_a0_s{seed}.npz"
        pins = [inv.get(key), f0b.get(key)]
        both = pins[0] is not None and pins[0] == pins[1]
        out["C3"][norm(Path(c3_dir) / f"nominal_a0_s{seed}.npz")] = {
            "sha256": pins[0] if both else None, "records": [C3_INVENTORY, C3_F0B], "pins": pins}
    for fam, n in N_REUSED.items():
        if len(out[fam]) != n:
            raise Refusal(f"the committed records name {len(out[fam])} reused {fam} products, not {n}")
    return out


# ------------------------------------------------------------------------------------------------- the new list
def read_products(path: Path) -> list:
    """W3's products.tsv: cell, family, name, role, task_id, relpath, reuses; one line per new product."""
    rows, seen_key, seen_rel, seen_task = [], set(), set(), set()
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) != 7:
            raise Refusal(f"{path}:{i}: {len(cols)} columns, not 7")
        cell, family, name, role, task_id, rel, reuses = cols
        parts = [x for x in role.split(";") if x]
        witness = "witness" in parts
        rest = [x for x in parts if x != "witness"]
        if cell not in CELLS or family not in FAMILIES or len(rest) > 1 or (rest and rest[0] not in ROLES) \
                or parts.count("witness") > 1 or not name or not task_id:
            raise Refusal(f"{path}:{i}: not a (cell, family, name, role, task_id) this spec knows")
        role = rest[0] if rest else ""
        if rel.startswith("/") or ".." in rel.split("/") or not rel.endswith(".npz"):
            raise Refusal(f"{path}:{i}: relpath {rel!r} is not a product path under the root")
        if witness != bool(reuses) or (witness and (cell, family in REUSED_FAMILIES) != ("T0R", True)):
            raise Refusal(f"{path}:{i}: a witness, and only a witness, names the (T0,R) product it reruns")
        if (role == "E_sig") != (family == "E") or (family == "E" and (name != "E_sig" or witness)):
            raise Refusal(f"{path}:{i}: family E is the signal-only closure, named E_sig, role E_sig")
        if role == "E_bkg" and (cell, family, name, witness) not in (("T0B0", "B", DETERMINISM_PAIR[0], False),
                                                                     ("T0R", "B", DETERMINISM_PAIR[0], True)):
            raise Refusal(f"{path}:{i}: E_bkg is (T0,B0)'s B {DETERMINISM_PAIR[0]} row, or its (T0,R) witness rerun (Q1)")
        key = (cell, family, name, witness)
        if key in seen_key or rel in seen_rel or task_id in seen_task:
            raise Refusal(f"{path}:{i}: {key}, {rel} or task {task_id} is listed twice")
        seen_key.add(key)
        seen_rel.add(rel)
        seen_task.add(task_id)
        rows.append({"cell": cell, "family": family, "name": name, "role": role, "witness": witness, "task_id": task_id,
                     "relpath": rel, "reuses": norm(reuses) if reuses else None})
    return rows


def queue_ids(path: Path) -> list:
    return [line.split("\t")[0] for line in Path(path).read_text().splitlines() if line and not line.startswith("#")]


# -------------------------------------------------------------------------------------------------- one row
def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def same(a, b) -> bool:
    """Equal in value AND in type: 1, 1.0 and True are three values (Q2: every field equal)."""
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def truth_fields(meta: dict) -> dict:
    if meta.get("schema") == "s5p-null-experiment/1":
        alt = meta.get("alternative")
        return {"hypothesis_sha256": (meta.get("hypothesis") or {}).get("sha256"),
                "alternative": None if alt is None else {k: alt.get(k) for k in ("sha256", "truth", "amplitude")}}
    return {"truth": meta.get("truth"), "amplitude": meta.get("amplitude"),
            "eavail_ratio_sha256": meta.get("eavail_ratio_sha256")}


def row_identity(meta: dict) -> str:
    """Q3. Content only: no candidate, no install, no code digest."""
    ident = {"experiment": meta.get("experiment"), "split_key": meta.get("split_key"),
             "pseudo_seed": meta.get("pseudo_seed"), "jitter_seed": meta.get("jitter_seed"), "truth": truth_fields(meta),
             "input_npz_sha256": meta.get("input_npz_sha256"), "bkg_dump_sha256": meta.get("bkg_dump_sha256")}
    try:
        return sha256_bytes(canonical(ident).encode())
    except ValueError as exc:
        raise Refusal(f"a non-finite number in the row-identity fields ({exc})") from None


def expected_name(family: str, meta: dict):
    if family == "S":
        return "base" if meta.get("jitter_seed") is None else f"j{meta['jitter_seed']}"
    if family == "C3":
        return f"s{meta.get('pseudo_seed')}"
    return None  # closures: the name is the closure's, and pairing checks its truth digests


def check_fs4(block, B: str, family: str, role: str) -> None:
    """The wrapper's block on a new product, as agreed with W1/W2."""
    if not isinstance(block, dict) or block.get("schema") != PRODUCT_SCHEMA:
        raise Refusal(f"no meta['fs4'] block of schema {PRODUCT_SCHEMA}")
    if block.get("install") != B:
        raise Refusal(f"the wrapper installed {block.get('install')!r}, not this cell's {B}")
    if type(block.get("install_calls")) is not int or block.get("install_calls") != 1:
        raise Refusal(f"s5e_candidate.install ran {block.get('install_calls')!r} times, not once")
    if block.get("entry") != ENTRY_OF[family]:
        raise Refusal(f"entry {block.get('entry')!r} is not family {family}'s {ENTRY_OF[family]!r}")
    if block.get("signal_only") is not (role == "E_sig"):
        raise Refusal(f"signal_only is {block.get('signal_only')!r} on a row of role {role!r}")
    for key, kind in (("refine_fits", list), ("opened", list), ("opened_roots", dict), ("code_sha256", dict)):
        if not isinstance(block.get(key), kind):
            raise Refusal(f"the fs4 block's {key} is not a {kind.__name__}")


def make_row(cell: str, family: str, name: str, role: str, product: dict, origin: str, task_id=None, pin=None) -> dict:
    """One manifest row from one product's meta. Raises Refusal if the product is not this cell's."""
    meta = product["meta"]
    T, B = CELLS[cell]
    digests = meta.get("code_sha256")
    if not isinstance(digests, dict):
        raise Refusal("no code_sha256 in meta")
    candidate = digests.get("candidate")  # the ONLY source of the B factor; meta["config"] is "R" on every product
    if candidate != B:
        raise Refusal(f"code_sha256.candidate is {candidate!r}; the list puts this product in ({T},{B})")
    if meta.get("schema") != WRITER[family]:
        raise Refusal(f"writer schema {meta.get('schema')!r} is not family {family}'s {WRITER[family]}")
    want = expected_name(family, meta)
    if want is not None and want != name:
        raise Refusal(f"named {name!r}, but its seeds say {want!r}")
    if origin == "new":
        check_fs4(meta.get("fs4"), B, family, role)
    elif "fs4" in meta:
        raise Refusal("a reused product carries the step (iv) wrapper's block")
    settings = {k: meta.get(k) for k in SETTINGS[meta["schema"]]}
    return {"key": [cell, family, name], "cell": cell, "T": T, "B": B, "family": family, "name": name, "role": role,
            "origin": origin, "task_id": task_id, "path": product["path"], "sha256": product["sha256"], "pin": pin,
            "sha256_is_pinned": None if pin is None else bool(pin["sha256"] is not None and pin["sha256"] == product["sha256"]),
            "writer_schema": meta["schema"], "writer": sorted(k for k in digests if k.endswith(".py")),
            "entry": (meta.get("fs4") or {}).get("entry"), "code_sha256": digests,
            "probe_code_sha256": (meta.get("stability_probe") or {}).get("code_sha256"),
            "inputs": {"input_npz_sha256": meta.get("input_npz_sha256"), "bkg_dump_sha256": meta.get("bkg_dump_sha256")},
            "truth": truth_fields(meta), "split": {"split_key": meta.get("split_key"),
                                                   "fixed_split_seed": meta.get("fixed_split_seed")},
            "pseudo_seed": meta.get("pseudo_seed"), "jitter_seed": meta.get("jitter_seed"), "settings": settings,
            "row_identity": row_identity(meta), "arrays": product["arrays"], "finite": product["finite"],
            "experiment": meta.get("experiment"), "refinement": meta.get("refinement"), "fs4": meta.get("fs4")}


# ------------------------------------------------------------------------------------------- pairing and witness
def pair_mismatch(a: dict, b: dict) -> list:
    """The fields in which two rows of one (family, name) differ, other than the cell's factors."""
    return [f for f in PAIRED_FIELDS if not same(a[f], b[f])]


def _flatten(obj, path=()) -> dict:
    if isinstance(obj, dict) and obj:
        out = {}
        for k, v in obj.items():
            out.update(_flatten(v, path + (str(k),)))
        return out
    return {path: obj}


def _excluded(path: tuple) -> bool:
    if any(path[:len(f)] == f for f in FACTORS_IN_DIGESTS):
        return False
    return any(path[:len(e)] == e for e in EXCLUDED)


def compare_witness(new: dict, old: dict) -> dict:
    """Q2: does the rerun at the bound code equal the reused product? ``new`` and ``old`` are read_product results."""
    names = sorted(set(new["arrays"]) | set(old["arrays"]))
    arrays_differ = [n for n in names if new["arrays"].get(n) != old["arrays"].get(n)]
    fn, fo = _flatten(new["meta"]), _flatten(old["meta"])
    meta_differ = sorted(".".join(p) for p in set(fn) | set(fo)
                         if not _excluded(p) and (p not in fn or p not in fo or not same(fn[p], fo[p])))
    code = {"new": new["meta"].get("code_sha256"), "reused": old["meta"].get("code_sha256"),
            "probe_new": (new["meta"].get("stability_probe") or {}).get("code_sha256"),
            "probe_reused": (old["meta"].get("stability_probe") or {}).get("code_sha256")}
    code["equal"] = code["new"] == code["reused"] and code["probe_new"] == code["probe_reused"]
    return {"equal": not arrays_differ and not meta_differ, "arrays_compared": names, "arrays_differ": arrays_differ,
            "meta_differ": meta_differ, "code_sha256": code, "excluded": [".".join(e) for e in EXCLUDED],
            "compared_inside_code_sha256": [".".join(f) for f in FACTORS_IN_DIGESTS],
            "named_but_absent": list(NAMED_BUT_ABSENT)}


def identity_clashes(rows: list) -> list:
    """Inside one cell: identities unique, except the determinism pair, which must be equal."""
    out, by_id = [], {}
    for r in rows:
        by_id.setdefault((r["cell"], r["row_identity"]), []).append(r)
    for (cell, _), group in sorted(by_id.items()):
        keys = sorted((r["family"], r["name"]) for r in group)
        if len(group) > 1 and keys != [("B", n) for n in sorted(DETERMINISM_PAIR)]:
            out.append(f"{cell}: one row identity on {keys}")
    for cell in CELLS:
        pair = [r for r in rows if r["cell"] == cell and r["family"] == "B" and r["name"] in DETERMINISM_PAIR]
        if len(pair) == 2 and pair[0]["row_identity"] != pair[1]["row_identity"]:
            out.append(f"{cell}: the determinism pair {DETERMINISM_PAIR} has two row identities")
    return out


# ---------------------------------------------------------------------------------------------------- the build
def expected_names(pins: dict) -> dict:
    """family -> the names a complete cell holds. B's are the committed FD-STAB closure directories."""
    closures = sorted({Path(p).parent.name for p in pins["B"]})
    return {"S": ["base"] + [f"j{j}" for j in JITTERS], "B": closures, "C3": [f"s{s}" for s in C3_SEEDS], "E": ["E_sig"]}


def build(root, products: list, mode: str, repo, fd_root=None, c3_dir=None) -> dict:
    if mode not in ("smoke", "full"):
        raise ValueError(mode)
    fd_root, c3_dir = fd_root or FD_ROOT, c3_dir or C3_DIR
    pins = reused_pins(Path(repo), fd_root, c3_dir)
    pin_of = {p: (fam, pin) for fam in pins for p, pin in pins[fam].items()}
    refusals, missing, rows, witnesses, loaded = [], [], [], [], {}

    def product(path):
        if path not in loaded:
            loaded[path] = read_product(path)
        return loaded[path]

    def add(cell, family, name, role, path, origin, task_id=None, pin=None):
        try:
            rows.append(make_row(cell, family, name, role, product(path), origin, task_id, pin))
        except Missing as exc:
            missing.append(str(exc))
        except Refusal as exc:
            refusals.append(f"{cell}/{family}/{name}: {exc}")

    listed = [p for p in products if not p["witness"]]
    for p in listed:
        add(p["cell"], p["family"], p["name"], p["role"], norm(Path(root) / p["relpath"]), "new", p["task_id"])
    rerun = {fam for fam in REUSED_FAMILIES if any(p["cell"] == "T0R" and p["family"] == fam for p in listed)}
    if mode == "smoke":
        for p in listed:  # a fallback row would exempt its family from the witness (P2): the smoke takes none
            if p["cell"] == "T0R" and p["family"] in REUSED_FAMILIES:
                refusals.append(f"T0R/{p['family']}/{p['name']}: a (T0,R) row of a reused family that is not a witness "
                                "is a fallback row; the smoke takes none")
    wanted = {w["reuses"] for w in products if w["witness"]}
    for fam in REUSED_FAMILIES:
        if fam in rerun:
            continue  # the fallback rows are this family's cell members; the reused ones are not read
        for path, pin in sorted(pins[fam].items()):
            if mode == "smoke" and path not in wanted:
                continue
            try:
                meta = product(path)["meta"]
            except Missing as exc:
                missing.append(str(exc))
                continue
            except Refusal as exc:
                refusals.append(f"T0R/{fam}: {exc}")
                continue
            name = Path(path).parent.name if fam == "B" else expected_name(fam, meta)
            add("T0R", fam, name, "", path, "reused", None, pin)
    for w in (p for p in products if p["witness"]):
        entry = {"family": w["family"], "name": w["name"], "task_id": w["task_id"], "path": norm(Path(root) / w["relpath"]),
                 "reuses": w["reuses"], "equal": False, "e_bkg": w["role"] == "E_bkg"}
        witnesses.append(entry)
        try:
            if w["reuses"] not in pin_of or pin_of[w["reuses"]][0] != w["family"]:
                raise Refusal(f"{w['reuses']} is not a committed reused {w['family']} product")
            new = product(entry["path"])
            row = make_row("T0R", w["family"], w["name"], "witness", new, "new", w["task_id"])
            entry.update(sha256=new["sha256"], row_identity=row["row_identity"], finite=new["finite"], fs4=row["fs4"],
                         refinement=row["refinement"], experiment=row["experiment"], arrays=row["arrays"],
                         code_candidate=row["B"])
            old = product(w["reuses"])
            old_name = Path(w["reuses"]).parent.name if w["family"] == "B" else expected_name(w["family"], old["meta"])
            if old_name != w["name"]:
                raise Refusal(f"named {w['name']!r}, but it reruns the reused product {old_name!r}")
            pin = pin_of[w["reuses"]][1]["sha256"]
            entry.update(reused_sha256=old["sha256"], reused_pin=pin, reused_is_pinned=pin is not None and pin == old["sha256"],
                         **compare_witness(new, old))
        except Missing as exc:
            missing.append(str(exc))
        except Refusal as exc:
            refusals.append(f"witness {w['family']}/{w['name']}: {exc}")

    by_key = {tuple(r["key"]): r for r in rows}
    pairs = []
    for r in rows:
        if r["cell"] != "T0B0":
            continue
        partner = by_key.get(("T0R", r["family"], r["name"]))
        if partner is None:
            if mode == "full" and not missing:  # while a product is missing, its partner is not yet a refusal
                refusals.append(f"T0B0/{r['family']}/{r['name']}: no (T0,R) partner")
            continue
        differ = pair_mismatch(r, partner)
        pairs.append({"family": r["family"], "name": r["name"], "match": not differ, "differ": differ,
                      "partner_origin": partner["origin"], "code_sha256_equal": r["code_sha256"] == partner["code_sha256"]})
        if differ:
            refusals.append(f"pair {r['family']}/{r['name']}: the cells' rows differ in {differ}")
    refusals += identity_clashes(rows)
    if mode == "full":
        want = expected_names(pins)
        for cell in CELLS:
            for fam in FAMILIES:
                got = sorted(r["name"] for r in rows if r["cell"] == cell and r["family"] == fam)
                if got != sorted(want[fam]) and not missing:
                    refusals.append(f"{cell}/{fam}: {len(got)} rows, not the declared {len(want[fam])}")
        e_bkg = by_key.get(("T0B0", "B", DETERMINISM_PAIR[0]))
        if e_bkg is not None and e_bkg["role"] != "E_bkg":
            refusals.append(f"T0B0/B/{DETERMINISM_PAIR[0]}: the list does not give it the E_bkg role (Q1)")

    families = {}
    for fam in REUSED_FAMILIES:
        mine = [r for r in rows if r["cell"] == "T0R" and r["family"] == fam]
        wit = [w for w in witnesses if w["family"] == fam]
        if fam in rerun:
            families[fam] = {"source": "rerun", "credited": None, "rows": len(mine)}
            continue
        unpinned = sorted(r["name"] for r in mine if not r["sha256_is_pinned"])
        unpaired = sorted(p["name"] for p in pairs if p["family"] == fam and not p["match"])
        unequal = sorted(w["name"] for w in wit if not w["equal"])
        complete = mode == "full" and len(mine) == N_REUSED[fam]
        ok = not unpinned and not unpaired and not unequal and bool(wit)
        why = ([f"sha256 not the committed pin: {unpinned}"] if unpinned else []) \
            + ([f"rows that do not match the new cell's: {unpaired}"] if unpaired else []) \
            + ([f"witness unequal: {unequal}"] if unequal else []) + ([] if wit else ["no witness rerun"])
        families[fam] = {"source": "reused", "rows": len(mine), "witnesses": [w["name"] for w in wit],
                         "witness_equal": bool(wit) and not unequal, "credited": bool(ok and complete) if mode == "full" else None,
                         "fallback_required": not ok, "why": why,
                         "scope": "the whole family" if mode == "full" else "the smoke's witnesses only; credit is decided by the full manifest"}
    verdict = "STOP" if refusals else "INCOMPLETE" if missing else "BUILT"  # a refusal never reads as INCOMPLETE
    return {"schema": SCHEMA, "mode": mode, "verdict": verdict, "root": norm(root), "missing": sorted(set(missing)),
            "refusals": refusals, "families": families, "pairs": pairs, "witnesses": witnesses, "rows": rows,
            "counts": {c: {f: sum(1 for r in rows if r["cell"] == c and r["family"] == f) for f in FAMILIES} for c in CELLS},
            "records": {"fd_sums": FD_SUMS, "c3_inventory": C3_INVENTORY, "c3_f0b": C3_F0B,
                        "reused_roots": {"S_B": norm(fd_root), "C3": norm(c3_dir)}},
            "label": "pairing and reuse credit only; no gate is read here"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--root", required=True, help="the step (iv) run root (products.tsv's relpaths are under it)")
    b.add_argument("--products", required=True, type=Path)
    b.add_argument("--mode", required=True, choices=("smoke", "full"))
    b.add_argument("--queue", type=Path, default=None, help="keep only the products whose task_id is in this queue")
    b.add_argument("--repo", default=".")
    b.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"refusing to overwrite {a.out}", file=sys.stderr)
        return RC_STOP
    try:
        if (a.mode == "smoke") != (a.queue is not None):
            raise Refusal("--queue names the smoke's queue: it is required in smoke mode and refused in full mode")
        products = read_products(a.products)
        if a.queue is not None:
            ids = queue_ids(a.queue)
            unknown = sorted(set(ids) - {p["task_id"] for p in products})
            if not ids or unknown:
                raise Refusal(f"{a.queue}: empty, or tasks with no product line: {unknown}")
            products = [p for p in products if p["task_id"] in set(ids)]
        doc = build(a.root, products, a.mode, a.repo)
    except Refusal as exc:
        doc = {"schema": SCHEMA, "mode": a.mode, "verdict": "STOP", "refusals": [str(exc)], "missing": [], "rows": [],
               "witnesses": [], "pairs": [], "families": {}, "label": "refused before any product was read"}
    doc["products_list_sha256"] = sha256_bytes(a.products.read_bytes()) if a.products.is_file() else None
    doc["code_sha256"] = {Path(__file__).name: sha256_bytes(Path(__file__).resolve().read_bytes())}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"verdict": doc["verdict"], "refusals": len(doc["refusals"]), "missing": len(doc["missing"]),
                      "families": {f: v.get("credited") for f, v in doc["families"].items()}}))
    return {"BUILT": 0, "INCOMPLETE": RC_INCOMPLETE}.get(doc["verdict"], RC_STOP)


if __name__ == "__main__":
    sys.exit(main())
