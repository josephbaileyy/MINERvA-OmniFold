#!/usr/bin/env python3
"""Fix study step (iv), the T1 cells: the pairing manifest, the member sets and step (iii)'s credit (W-T1e, part 1).

Spec: docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/
STEP4-T1-INTERFACE-SPEC.md (§2, §3, §4, §7 test 3); declaration FIX-STUDY-DECLARATION.md §3.4, §3.5, §4.2. T0's
STEP4-T0-INTERFACE-SPEC.md §9 rulings (Q2, Q3) are reused through fs4_manifest.py, which is imported and not changed.

    fs4t1_manifest.py build --root <T1 root> --products <products.tsv> --members <members.json>
        --t0-manifest <T0's fs4-manifest-full.json> --repo . --out J

ONE ROW PER PRODUCT of the two T1 cells, from the product's own meta, as T0's rows are (fs4_manifest.make_row's
fields): the cell's B factor from ``code_sha256.candidate`` only, the writer schema, the input digests, truth, split,
seeds, settings and the row identity (Q3). Each new product carries the wrapper's block ``meta["fs4"]`` of schema
fs4-t1-product/1, as fs4_t1_entry.py writes it: T0's keys, plus cell ("T1,R" / "T1,B0"), chain (fs4_t1_entry.CHAINS),
task_id, member, edges (the set's directory, absolute; compared with the list's, resolved against the root),
edges_index_sha256 and gates_t1 (read by the readout). Each row also records its
fixed-edge witnesses for the readout's G3(a): ``meta["pilot_fb"]``, ``meta["pfb_s"]`` and the gate sidecar
``<product>.pfb.json`` (read here, never trusted here).

THE LIST is W-T1d's products.tsv, nine columns: T0's seven (cell, family, name, role, task_id, relpath, reuses) and
member (the 64-hex member digest) and edges (the member's edges directory: relative to the root for a rebuilt set,
absolute for step (iii)'s reused set). Agreed with the tier3-design lane on 2026-12-10.

THE MEMBERS (spec §2) are members.json (schema fs4-t1-members/1): per digest, its edges directory, the INDEX.json
sha256, ``reused_from`` and the five component digests ``sim`` (one per role) and ``obs``. The digest is recomputed
here from those five: sha256 of the canonical JSON {"sim": ..., "obs": ...}. Each set's INDEX.json is read at its
sha256, is PILOT-FB-S's (pfb-edges/1, variant pfb-s-edges/1), holds E1 at max_bin 255 and offset 0.0 with each role
file at its recorded sha256, and each role's ``reference.sha256_float64`` is the member's ``sim`` digest. Spec erratum 1
(E1): the member only E_sig lines use holds the three loop roles (clf1, clf2, reg), exactly, with
``roles_not_fitted == {"ref": ESIG_REF}``; every other member holds all four and no ``roles_not_fitted``. A rebuilt
set's INDEX names its member; a reused set is step (iii)'s, in place, at its committed pin. Every row's inputs
(npz, bkg, pseudo seed) are its member INDEX's.

STEP (iii)'S CREDIT (spec §4; the limitation-resolver's rulings A-C of 2026-12-10). The credited run is the rerun, job
62950872, root pfbs-20261210. Its 21 products (E1 base and jitters 1-20) are (T1,R) S rows only if ALL hold:
- each product's and each sidecar's sha256, of the bytes read here, is its line in the committed run SUMS;
- the S member's set is step (iii)'s set IN PLACE (pfbs-20261210/edges at its pinned INDEX sha256);
- each credited row pairs with its (T1,B0) row (T0's PAIRED_FIELDS, typed);
- the jitter definition is SHOWN equal to FD-STAB's: per credited seed, the step (iii) product and FD-STAB's
  committed control stability product of that seed have equal jitter_seed, jitter_mode, coords and row identity, and
  equal code_sha256 of s5e_trace.py and s5p_numerics.py. The compared fields are written out per seed;
- the one witness (the E1 base, rerun at the bound T1 code) equals step (iii)'s base: arrays in dtype, shape and
  bytes; meta key by key except Q2's closed list, the timing keys of the director's step (iii) ruling
  (``refinement.seconds``, ``pilot_fb.gate_seconds``) and the wrapper's block ``fs4``.
If any fails, the family is not credited: the 21 must be rerun (the 222 line). A list that holds (T1,R) S rows for
the 21 names is that fallback: the credited products are then not read, and the list must not hold the witness.
members.json maps every row of the queue, the 20 fallback rows (jitters 1-20) included, whichever list is read. So the
main list leaves exactly those 20 tasks without a product line (FALLBACK_TASKS, by name), and the fallback list none;
any other unlisted task, or a missing one of the 20, refuses.

PAIRING: rows of the two T1 cells pair by (family, name); each T1 row also pairs with T0's row of the same B factor
(T0's committed full manifest), so that every T-contrast reads paired rows. A pair that differs refuses.

READS: every product, sidecar, INDEX and edges file through fs4_manifest.read_bytes (one O_NOATIME open, no retry).

EXIT: 0 BUILT; 3 INCOMPLETE (a listed product is missing); 4 STOP (a refusal). The manifest is written in every case.
A family that is not credited is data, not a refusal: the readout rules on it.

MEASURES: which products pair, which members' sets hold, and whether step (iii)'s products are credited. CANNOT
AUTHORIZE: any compute, or any reading of a gate (fs4t1_readout.py reads G3 and G4).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fs4_manifest as M  # noqa: E402

SCHEMA = "fs4-t1-manifest/1"
PRODUCT_SCHEMA = "fs4-t1-product/1"
MEMBERS_SCHEMA = "fs4-t1-members/1"
CELLS = {"T1R": ("T1", "R"), "T1B0": ("T1", "B0")}
T0_OF = {"T1R": "T0R", "T1B0": "T0B0"}  # the T0 cell of the same B factor
FAMILIES = M.FAMILIES
ROLES = ("", "E_bkg", "E_sig", "witness")
CHAIN_OF = {"S": "s5p_numerics", "B": "s5p_nullexp", "E": "s5p_nullexp", "C3": "s5n_pseudo"}  # fs4_t1_entry.CHAINS
EDGE_SET = "E1"  # the T1 policy (spec §1): fb_pilot_edges.SETS["E1"]
EDGE_SET_PARAMS = {"max_bin": 255, "offset": 0.0}
INDEX_SCHEMA, INDEX_VARIANT = "pfb-edges/1", "pfb-s-edges/1"
EDGE_ROLES = ("clf1", "reg", "clf2", "ref")
LOOP_ROLES = ("clf1", "clf2", "reg")  # T1 erratum E1: E_sig's set (no reference population for ref)
ESIG_REF = "not fitted: signal-only, n_tmpl 0"  # fs4_t1_members.ESIG_REF
N_ROWS = {"S": 52, "B": 18, "C3": 40, "E": 1}
RC_INCOMPLETE, RC_STOP = M.RC_INCOMPLETE, M.RC_STOP

# Step (iii)'s credited run (LR ruling A, 2026-12-10): the rerun, job 62950872, at its own root.
STEP3_DIR = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/"
             "step3/rerun/receipts/fetch-62950872/root")
STEP3_SUMS = f"{STEP3_DIR}/logs/SHA256SUMS"
STEP3_SUMS_SHA256 = "88e6c2bc98e7680b7aef7c32d7c92ea7337bfaa06c6ff7dec4576f58a2968818"
STEP3_ROOT = "/pscratch/sd/j/josephrb/pfbs-20261210"
STEP3_EDGES = f"{STEP3_ROOT}/edges"
CREDIT_SEEDS = (None,) + tuple(range(1, 21))  # PILOT-FB-S's E1 base and jitters 1-20
FALLBACK_TASKS = tuple(f"fs4_T1R_stability_j{s:02d}" for s in CREDIT_SEEDS[1:])  # fs4_t1_queue.py's 20 fallback rows
WITNESS_NAME = "base"
# Q2's closed list, plus the director's step (iii) timing keys (LR ruling B). fs4 is in Q2's list already.
EXCLUDED = M.EXCLUDED + (("pilot_fb", "gate_seconds"),)
JITTER_FIELDS = ("jitter_seed", "jitter_mode", "coords", "row_identity", "code_sha256.s5e_trace.py",
                 "code_sha256.s5p_numerics.py")
FD_STAB_S = "runs/control/stability"
_HEX = M._HEX


Refusal, Missing = M.Refusal, M.Missing


def s_name(seed) -> str:
    return "base" if seed is None else f"j{seed}"


def step3_rel(seed) -> str:
    return f"runs/{EDGE_SET}/pfb_{EDGE_SET}_b-_j{'-' if seed is None else seed}.npz"


def sidecar_of(path: str) -> str:
    return path[:-4] + ".pfb.json"


def read_json(path) -> tuple:
    """(sha256, object) of a JSON file read through the O_NOATIME open."""
    data = M.read_bytes(path)
    try:
        return M.sha256_bytes(data), json.loads(data)
    except ValueError as exc:
        raise Refusal(f"{M.norm(path)}: not JSON ({exc})") from None


# ------------------------------------------------------------------------------------------------- the list
def read_products(path: Path) -> list:
    """The T1 products.tsv: T0's seven columns, then member and edges."""
    rows, seen_key, seen_rel, seen_task = [], set(), set(), set()
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) != 9:
            raise Refusal(f"{path}:{i}: {len(cols)} columns, not 9")
        cell, family, name, role, task_id, rel, reuses, member, edges = cols
        if cell not in CELLS or family not in FAMILIES or role not in ROLES or not name or not task_id:
            raise Refusal(f"{path}:{i}: not a (cell, family, name, role, task_id) this spec knows")
        if rel.startswith("/") or ".." in rel.split("/") or not rel.endswith(".npz"):
            raise Refusal(f"{path}:{i}: relpath {rel!r} is not a product path under the root")
        if not _HEX.match(member) or not edges or ".." in edges.split("/"):
            raise Refusal(f"{path}:{i}: member {member!r} is not a sha256, or edges {edges!r} is not a directory")
        witness = role == "witness"
        if witness and ((cell, family, name) != ("T1R", "S", WITNESS_NAME) or reuses != f"{STEP3_ROOT}/{step3_rel(None)}"):
            raise Refusal(f"{path}:{i}: the one witness is (T1,R)'s S base, rerunning step (iii)'s E1 base")
        if not witness and reuses:
            raise Refusal(f"{path}:{i}: only the witness names a product it reruns")
        if (role == "E_sig") != (family == "E") or (family == "E" and name != "E_sig"):
            raise Refusal(f"{path}:{i}: family E is the signal-only closure, named E_sig, role E_sig")
        if role == "E_bkg" and (family, name) != ("B", M.DETERMINISM_PAIR[0]):
            raise Refusal(f"{path}:{i}: E_bkg is the cell's B {M.DETERMINISM_PAIR[0]} row")
        key = (cell, family, name, witness)
        if key in seen_key or rel in seen_rel or task_id in seen_task:
            raise Refusal(f"{path}:{i}: {key}, {rel} or task {task_id} is listed twice")
        seen_key.add(key)
        seen_rel.add(rel)
        seen_task.add(task_id)
        rows.append({"cell": cell, "family": family, "name": name, "role": role, "witness": witness,
                     "task_id": task_id, "relpath": rel, "reuses": reuses or None, "member": member, "edges": edges})
    return rows


# ----------------------------------------------------------------------------------------------- the members
def member_digest(sim: dict, obs: str) -> str:
    """tier3-design's rule (C1): sha256 of the canonical JSON of the five component digests."""
    return M.sha256_bytes(json.dumps({"sim": sim, "obs": obs}, sort_keys=True, separators=(",", ":")).encode())


def edges_dir(root, edges: str) -> str:
    return M.norm(edges if edges.startswith("/") else Path(root) / edges)


def index_problems(index: dict, digest: str, entry: dict, reused: bool, edir: str, esig: bool = False) -> list:
    """One member's INDEX.json against the member record: the T1 policy's set, its files, its references. ``esig``:
    the member only E_sig lines use (T1 erratum E1): its set holds the three loop roles, exactly, and records ref as
    not fitted; every other member holds all four roles and records nothing as not fitted."""
    out = []
    if index.get("schema") != INDEX_SCHEMA or index.get("variant") != INDEX_VARIANT:
        out.append(f"INDEX schema/variant {index.get('schema')!r}/{index.get('variant')!r}, not {INDEX_SCHEMA}/{INDEX_VARIANT}")
    if not reused and index.get("member") != digest:
        out.append(f"a rebuilt set's INDEX names member {index.get('member')!r}")
    s = (index.get("sets") or {}).get(EDGE_SET)
    if not isinstance(s, dict):
        return out + [f"INDEX has no set {EDGE_SET}"]
    for k, want in EDGE_SET_PARAMS.items():
        if not M.same(s.get(k), want):
            out.append(f"{EDGE_SET}'s {k} is {s.get(k)!r}, not {want!r}")
    roles, want_roles = s.get("roles") or {}, LOOP_ROLES if esig else EDGE_ROLES
    not_fitted = index.get("roles_not_fitted")
    if esig and not_fitted != {"ref": ESIG_REF}:
        out.append(f"E_sig's set records roles_not_fitted {not_fitted!r}, not {{'ref': {ESIG_REF!r}}} (erratum E1)")
    if not esig and not_fitted is not None:
        out.append(f"roles_not_fitted {not_fitted!r} on a member that is not E_sig's alone (erratum E1)")
    if sorted(roles) != sorted(want_roles):
        return out + [f"{EDGE_SET} lists roles {sorted(roles)}, not {sorted(want_roles)}"
                      + (" (erratum E1: E_sig's three loop roles)" if esig else "")]
    for r in want_roles:
        v = roles[r]
        if v.get("file") != f"{EDGE_SET}_{r}.json":
            out.append(f"{EDGE_SET}/{r} names the file {v.get('file')!r}")
            continue
        try:
            got = M.sha256_bytes(M.read_bytes(Path(edir) / v["file"]))
        except Missing:
            out.append(f"{v['file']} is missing")
            continue
        if got != v.get("sha256"):
            out.append(f"{v['file']} is not the file INDEX.json records")
        if (v.get("reference") or {}).get("sha256_float64") != entry["sim"].get(r):
            out.append(f"{EDGE_SET}/{r}'s reference digest is not the member's sim digest")
    return out


def read_members(path, root, step3_pin: str, esig_members: frozenset = frozenset()) -> tuple:
    """(members, row map, refusals, index inputs per digest). ``esig_members``: the digests only E_sig lines use."""
    _, doc = read_json(path)
    if not isinstance(doc, dict) or doc.get("schema") != MEMBERS_SCHEMA:
        raise Refusal(f"{path}: not a {MEMBERS_SCHEMA} document")
    members, rows = doc.get("members"), doc.get("rows")
    if not isinstance(members, dict) or not isinstance(rows, dict):
        raise Refusal(f"{path}: members and rows must be objects")
    refusals, inputs, seen_dirs = [], {}, {}
    for digest, e in sorted(members.items()):
        tag = f"member {digest[:12]}"
        if not _HEX.match(digest) or not isinstance(e, dict):
            refusals.append(f"{tag}: not a sha256 key with an object")
            continue
        sim, obs = e.get("sim"), e.get("obs")
        if not isinstance(sim, dict) or sorted(sim) != sorted(EDGE_ROLES) or not all(_HEX.match(str(v)) for v in sim.values()) \
                or not _HEX.match(str(obs)):
            refusals.append(f"{tag}: sim must hold the four roles' sha256 and obs a sha256")
            continue
        if member_digest(sim, obs) != digest:
            refusals.append(f"{tag}: the digest is not sha256 of its sim and obs digests")
        reused = e.get("reused_from") is not None
        edges = str(e.get("edges"))
        if reused and (e.get("reused_from") != STEP3_EDGES or edges != STEP3_EDGES or e.get("index_sha256") != step3_pin):
            refusals.append(f"{tag}: a reused set is step (iii)'s, in place: {STEP3_EDGES} at its pinned INDEX sha256")
            continue
        if not reused and edges.startswith("/"):
            refusals.append(f"{tag}: a rebuilt set lies under the root (a relative edges directory)")
            continue
        edir = edges_dir(root, edges)
        if edir in seen_dirs:
            refusals.append(f"{tag}: edges directory {edges} is also member {seen_dirs[edir][:12]}'s")
        seen_dirs[edir] = digest
        try:
            sha, index = read_json(Path(edir) / "INDEX.json")
        except Missing:
            refusals.append(f"{tag}: {edir}/INDEX.json is missing")
            continue
        except Refusal as exc:
            refusals.append(f"{tag}: {exc}")
            continue
        if sha != e.get("index_sha256"):
            refusals.append(f"{tag}: INDEX.json is not at the sha256 members.json records")
        refusals += [f"{tag}: {p}" for p in index_problems(index, digest, e, reused, edir, digest in esig_members)]
        inputs[digest] = index.get("inputs") or {}
    return members, rows, refusals, inputs


# ------------------------------------------------------------------------------------------------- one row
def check_fs4(block, cell: str, B: str, family: str, role: str, line: dict, index_sha: str) -> None:
    """The wrapper's block on a new T1 product (fs4-t1-product/1, agreed with tier3-design)."""
    if not isinstance(block, dict) or block.get("schema") != PRODUCT_SCHEMA:
        raise Refusal(f"no meta['fs4'] block of schema {PRODUCT_SCHEMA}")
    want = {"install": B, "entry": M.ENTRY_OF[family], "cell": f"T1,{B}", "chain": CHAIN_OF[family],
            "task_id": line["task_id"], "member": line["member"], "edges_index_sha256": index_sha}
    bad = sorted(k for k, v in want.items() if not M.same(block.get(k), v))
    if bad:
        raise Refusal(f"the fs4 block's {bad} are not this row's {dict((k, want[k]) for k in bad)}")
    edges = block.get("edges")  # fs4_t1_entry: str() of the set's directory, resolved (absolute)
    if not isinstance(edges, str) or not edges.startswith("/") or \
            os.path.realpath(edges) != os.path.realpath(line["edges_dir"]):
        raise Refusal(f"the fs4 block's edges {edges!r} are not this row's set {line['edges_dir']}")
    if type(block.get("install_calls")) is not int or block.get("install_calls") != 1:
        raise Refusal(f"the bound install ran {block.get('install_calls')!r} times, not once")
    if block.get("signal_only") is not (role == "E_sig"):
        raise Refusal(f"signal_only is {block.get('signal_only')!r} on a row of role {role!r}")
    for key, kind in (("refine_fits", list), ("opened", list), ("opened_roots", dict), ("code_sha256", dict)):
        if not isinstance(block.get(key), kind):
            raise Refusal(f"the fs4 block's {key} is not a {kind.__name__}")


def sidecar_record(path: str):
    """The gate sidecar beside a product, as recorded data; None when there is none (a failed witness, not a missing
    product)."""
    try:
        sha, rec = read_json(sidecar_of(path))
    except Missing:
        return None
    except Refusal as exc:
        return {"unreadable": str(exc)}
    if not isinstance(rec, dict) or not isinstance(rec.get("gates"), dict):
        return {"sha256": sha, "unreadable": "the sidecar or its gates is not a JSON object"}
    gates = {g: (v.get("pass") if isinstance(v, dict) else None) for g, v in rec["gates"].items()}
    return {"sha256": sha, "gates": gates, **{k: rec.get(k) for k in ("product", "product_sha256", "set", "jitter_seed",
                                                                      "edges_index_sha256", "code_sha256")}}


def witness_fields(meta: dict) -> dict:
    pfb = meta.get("pilot_fb") if isinstance(meta.get("pilot_fb"), dict) else None
    pfs = meta.get("pfb_s") if isinstance(meta.get("pfb_s"), dict) else None
    return {"pilot_fb": None if pfb is None else {k: pfb.get(k) for k in ("schema", "set", "jitter_seed",
                                                                          "edges_index_sha256", "code_sha256", "gates_pass")},
            "pfb_s": None if pfs is None else {"schema": pfs.get("schema"), "variant": pfs.get("variant"),
                                               "set": pfs.get("set"), "jitter_seed": pfs.get("jitter_seed"),
                                               "z_pass": (pfs.get("z") or {}).get("pass") if isinstance(pfs.get("z"), dict) else None,
                                               "d_strad": sorted((pfs.get("d_strad") or {}).keys()) if isinstance(pfs.get("d_strad"), dict) else None,
                                               "o3": pfs.get("o3"), "code_sha256": pfs.get("code_sha256")}}


def make_row(cell, family, name, role, product, origin, line=None, index_sha=None, task_id=None, pin=None) -> dict:
    """One T1 manifest row. ``origin``: "new" (W-T1d's), "credited" (step (iii)'s) or "witness"."""
    meta = product["meta"]
    T, B = CELLS[cell]
    digests = meta.get("code_sha256")
    if not isinstance(digests, dict):
        raise Refusal("no code_sha256 in meta")
    if digests.get("candidate") != B:
        raise Refusal(f"code_sha256.candidate is {digests.get('candidate')!r}; the list puts this product in ({T},{B})")
    if meta.get("schema") != M.WRITER[family]:
        raise Refusal(f"writer schema {meta.get('schema')!r} is not family {family}'s {M.WRITER[family]}")
    want = M.expected_name(family, meta)
    if want is not None and want != name:
        raise Refusal(f"named {name!r}, but its seeds say {want!r}")
    if origin == "credited":
        if "fs4" in meta:
            raise Refusal("a credited step (iii) product carries the step (iv) wrapper's block")
    else:
        check_fs4(meta.get("fs4"), cell, B, family, role if origin == "new" else "", line, index_sha)
    return {"key": [cell, family, name], "cell": cell, "T": T, "B": B, "family": family, "name": name, "role": role,
            "origin": origin, "task_id": task_id, "path": product["path"], "sha256": product["sha256"], "pin": pin,
            "sha256_is_pinned": None if pin is None else pin == product["sha256"],
            "member": None if line is None else line["member"], "edges": None if line is None else line["edges"],
            "writer_schema": meta["schema"], "code_sha256": digests,
            "inputs": {"input_npz_sha256": meta.get("input_npz_sha256"), "bkg_dump_sha256": meta.get("bkg_dump_sha256")},
            "truth": M.truth_fields(meta), "truth_name": meta.get("truth"),
            "split": {"split_key": meta.get("split_key"), "fixed_split_seed": meta.get("fixed_split_seed")},
            "pseudo_seed": meta.get("pseudo_seed"), "jitter_seed": meta.get("jitter_seed"),
            "jitter_mode": meta.get("jitter_mode"), "coords": meta.get("coords"),
            "settings": {k: meta.get(k) for k in M.SETTINGS[meta["schema"]]}, "row_identity": M.row_identity(meta),
            "arrays": product["arrays"], "finite": product["finite"], "experiment": meta.get("experiment"),
            "refinement": meta.get("refinement"), "fs4": meta.get("fs4"), "sidecar": sidecar_record(product["path"]),
            **witness_fields(meta)}


# -------------------------------------------------------------------------------------- witness and credit
def compare_witness(new: dict, old: dict) -> dict:
    """Q2 with LR ruling B's timing keys: arrays bitwise; meta key by key except EXCLUDED (fs4 included)."""
    names = sorted(set(new["arrays"]) | set(old["arrays"]))
    arrays_differ = [n for n in names if new["arrays"].get(n) != old["arrays"].get(n)]
    fn, fo = M._flatten(new["meta"]), M._flatten(old["meta"])

    def excluded(p):
        if any(p[:len(f)] == f for f in M.FACTORS_IN_DIGESTS):
            return False
        return any(p[:len(e)] == e for e in EXCLUDED)

    meta_differ = sorted(".".join(p) for p in set(fn) | set(fo)
                         if not excluded(p) and (p not in fn or p not in fo or not M.same(fn[p], fo[p])))
    return {"equal": not arrays_differ and not meta_differ, "arrays_compared": names, "arrays_differ": arrays_differ,
            "meta_differ": meta_differ, "excluded": [".".join(e) for e in EXCLUDED],
            "compared_inside_code_sha256": [".".join(f) for f in M.FACTORS_IN_DIGESTS],
            "code_sha256": {"new": new["meta"].get("code_sha256"), "reused": old["meta"].get("code_sha256")}}


def jitter_fields(row: dict) -> dict:
    code = row["code_sha256"]
    return {"jitter_seed": row["jitter_seed"], "jitter_mode": row["jitter_mode"], "coords": row["coords"],
            "row_identity": row["row_identity"], "code_sha256.s5e_trace.py": code.get("s5e_trace.py"),
            "code_sha256.s5p_numerics.py": code.get("s5p_numerics.py")}


def jitter_definition(step3_row: dict, fd_row: dict) -> dict:
    a, b = jitter_fields(step3_row), jitter_fields(fd_row)
    differ = [k for k in JITTER_FIELDS if not M.same(a[k], b[k]) or (k.startswith("code_sha256.") and a[k] is None)]
    return {"step3": a, "fd_stab": b, "fd_stab_path": fd_row["path"], "differ": differ, "equal": not differ}


def step3_pins(repo: Path) -> dict:
    """{relative path: sha256} of the credited run's committed SUMS, held to its own sha256 (LR ruling A)."""
    p = Path(repo) / STEP3_SUMS
    if not p.is_file():
        raise Refusal(f"{STEP3_SUMS} is not in this checkout: step (iii)'s rerun receipts (PR #1970) are not on main")
    if M.sha256_bytes(p.read_bytes()) != STEP3_SUMS_SHA256:
        raise Refusal(f"{STEP3_SUMS} is not the pinned file ({STEP3_SUMS_SHA256[:8]}…)")
    return M.read_sums(p)


# ----------------------------------------------------------------------------------------------------- build
def build(root, products: list, members_path, t0_manifest: dict, repo, fd_root=None, step3_root=None) -> dict:
    fd_root, step3_root = fd_root or M.FD_ROOT, step3_root or STEP3_ROOT
    repo = Path(repo)
    pins3 = step3_pins(repo)
    index_pin = pins3.get("edges/INDEX.json")
    if index_pin is None:
        raise Refusal(f"{STEP3_SUMS} has no edges/INDEX.json line")
    if t0_manifest.get("schema") != M.SCHEMA or t0_manifest.get("mode") != "full" or t0_manifest.get("verdict") != "BUILT":
        raise Refusal("the T0 manifest is not a BUILT full fs4-t0-manifest/1")
    by_member = {}
    for p in products:
        by_member.setdefault(p["member"], set()).add(p["role"])
    esig_members = frozenset(m for m, roles in by_member.items() if roles == {"E_sig"})
    members, member_rows, refusals, inputs = read_members(members_path, root, index_pin, esig_members)
    missing, rows, loaded = [], [], {}

    def product(path):
        if path not in loaded:
            loaded[path] = M.read_product(path)
        return loaded[path]

    def member_problems(line):
        e = members.get(line["member"])
        if e is None:
            return f"member {line['member'][:12]} is not in members.json"
        if member_rows.get(line["task_id"]) != line["member"]:
            return f"members.json maps task {line['task_id']} to {str(member_rows.get(line['task_id']))[:12]}"
        if e.get("edges") != line["edges"]:
            return f"edges {line['edges']!r} are not member {line['member'][:12]}'s {e.get('edges')!r}"
        return None

    listed = [p for p in products if not p["witness"]]
    wit_lines = [p for p in products if p["witness"]]
    credit_names = [s_name(s) for s in CREDIT_SEEDS]
    fallback = [p for p in listed if (p["cell"], p["family"]) == ("T1R", "S") and p["name"] in credit_names]
    unlisted = set(member_rows) - {p["task_id"] for p in products}
    expected = set() if fallback else set(FALLBACK_TASKS)  # the main list leaves out the 20 fallback rows, and only them
    unknown, lacking = sorted(unlisted - expected), sorted(expected - unlisted)
    if unknown:
        refusals.append(f"members.json maps tasks with no product line: {unknown}")
    if lacking:
        refusals.append(f"the main list must leave out exactly the 20 fallback rows of members.json; not so for: {lacking}")
    for line in products:
        why = member_problems(line)
        tag = f"{line['cell']}/{line['family']}/{line['name']}" + ("(witness)" if line["witness"] else "")
        if why:
            refusals.append(f"{tag}: {why}")
            continue
        path = M.norm(Path(root) / line["relpath"])
        try:
            r = make_row(line["cell"], line["family"], line["name"], line["role"], product(path),
                         "witness" if line["witness"] else "new", {**line, "edges_dir": edges_dir(root, line["edges"])},
                         members[line["member"]]["index_sha256"],
                         line["task_id"])
        except Missing as exc:
            missing.append(str(exc))
            continue
        except Refusal as exc:
            refusals.append(f"{tag}: {exc}")
            continue
        idx = inputs.get(line["member"], {})
        got = {"npz_sha256": r["inputs"]["input_npz_sha256"], "bkg_sha256": r["inputs"]["bkg_dump_sha256"],
               "pseudo_seed": r["pseudo_seed"]}
        if line["family"] == "S":
            got["truth"] = r["truth_name"]
        bad = sorted(k for k, v in got.items() if not M.same(idx.get(k), v))
        if bad:
            refusals.append(f"{tag}: its inputs {bad} are not its member INDEX's")
        rows.append(r)

    # step (iii)'s credit: the 21, unless the list holds them (the fallback)
    s_members = sorted({p["member"] for p in products if p["family"] == "S"})
    if len(s_members) > 1:
        refusals.append(f"the S family is one member (one input); the list gives it {len(s_members)}")
    credit = {"run": "62950872", "root": M.norm(step3_root), "sums": STEP3_SUMS, "sums_sha256": STEP3_SUMS_SHA256,
              "index_pin": index_pin}
    if fallback:
        credit.update(source="rerun", credited=None, why=[], note="the list holds the (T1,R) S rows of the 21: the fallback")
        if wit_lines:
            refusals.append("the witness is listed beside the fallback rows: the 222 line has no witness")
    else:
        why, per_seed = [], {}
        s_member = members.get(s_members[0]) if s_members else None
        in_place = bool(s_member) and s_member.get("reused_from") == STEP3_EDGES and s_member.get("index_sha256") == index_pin
        if not in_place:
            why.append("the S member's set is not step (iii)'s set in place (LR ruling B)")
        fd_pins = M.reused_pins(repo, fd_root)["S"]
        for seed in CREDIT_SEEDS:
            name, rel = s_name(seed), step3_rel(seed)
            path = M.norm(Path(step3_root) / rel)
            rec = per_seed[name] = {"path": path, "pin": pins3.get(rel), "sidecar_pin": pins3.get(sidecar_of(rel))}
            try:
                p = product(path)
                r = make_row("T1R", "S", name, "", p, "credited", None, None, None, {"sha256": rec["pin"]})
                r["sha256_is_pinned"] = rec["pin"] is not None and rec["pin"] == p["sha256"]
                r.update(member=s_members[0] if s_members else None, edges=STEP3_EDGES)
                rows.append(r)
                side = r["sidecar"] or {}
                rec.update(sha256=p["sha256"], pinned=r["sha256_is_pinned"],
                           sidecar_pinned=rec["sidecar_pin"] is not None and side.get("sha256") == rec["sidecar_pin"],
                           edges_index_sha256=(r["pilot_fb"] or {}).get("edges_index_sha256"))
                fd_path = M.norm(Path(fd_root) / FD_STAB_S / f"stab_control_b-_j{'-' if seed is None else seed}.npz")
                if fd_path not in fd_pins:
                    raise Refusal(f"{fd_path} is not a committed FD-STAB control stability product")
                fd_p = product(fd_path)
                if fd_p["sha256"] != fd_pins[fd_path]["sha256"]:
                    raise Refusal(f"{fd_path} is not at its committed pin")
                fd_meta = fd_p["meta"]
                fd_row = {"path": fd_path, "jitter_seed": fd_meta.get("jitter_seed"), "jitter_mode": fd_meta.get("jitter_mode"),
                          "coords": fd_meta.get("coords"), "row_identity": M.row_identity(fd_meta),
                          "code_sha256": fd_meta.get("code_sha256") or {}}
                rec["jitter_definition"] = jitter_definition(r, fd_row)
            except Missing as exc:  # a credited product that is gone is a failed credit (the 21 rerun), not a gap
                why.append(f"{name}: missing ({exc})")
                rec["missing"] = str(exc)
            except Refusal as exc:
                why.append(f"{name}: {exc}")
                rec["refused"] = str(exc)
        unpinned = sorted(n for n, v in per_seed.items() if not v.get("pinned") or not v.get("sidecar_pinned"))
        wrong_set = sorted(n for n, v in per_seed.items() if "sha256" in v and v.get("edges_index_sha256") != index_pin)
        jitter_bad = sorted(n for n, v in per_seed.items() if "sha256" in v and not v.get("jitter_definition", {}).get("equal"))
        why += ([f"product or sidecar sha256 not the committed SUMS line: {unpinned}"] if unpinned else []) \
            + ([f"trained on another set than step (iii)'s pinned INDEX: {wrong_set}"] if wrong_set else []) \
            + ([f"jitter definition not shown equal to FD-STAB's: {jitter_bad}"] if jitter_bad else [])
        witness = None
        if len(wit_lines) != 1:
            why.append(f"{len(wit_lines)} witness reruns of step (iii)'s base, not 1")
        else:
            w = wit_lines[0]
            new_path = M.norm(Path(root) / w["relpath"])
            witness = {"path": new_path, "reuses": w["reuses"], "task_id": w["task_id"], "equal": False}
            try:
                new = product(new_path)
                old = product(M.norm(w["reuses"]))
                witness.update(sha256=new["sha256"], reused_sha256=old["sha256"],
                               reused_is_pinned=old["sha256"] == pins3.get(step3_rel(None)), **compare_witness(new, old))
            except Missing as exc:  # the rerun not yet there is a gap; step (iii)'s base gone is a failed credit
                (missing.append(str(exc)) if M.norm(str(exc)) == new_path else why.append(f"witness: missing ({exc})"))
            except Refusal as exc:
                why.append(f"witness: {exc}")
            if not witness["equal"]:
                why.append(f"the witness is not equal to step (iii)'s base: arrays {witness.get('arrays_differ')}, "
                           f"meta {witness.get('meta_differ')}")
            elif not witness.get("reused_is_pinned"):
                why.append("the witness was compared with a base that is not at its committed pin")
        credit.update(source="step3", seeds=per_seed, witness=witness, in_place=in_place, why=why)

    # pairing: the two T1 cells, then each T1 row with T0's row of the same B
    by_key = {tuple(r["key"]): r for r in rows if r["origin"] != "witness"}
    pairs = []
    for r in rows:
        if r["cell"] != "T1B0":
            continue
        partner = by_key.get(("T1R", r["family"], r["name"]))
        if partner is None:
            if not missing and not (r["family"] == "S" and credit.get("why")):  # a failed credit's gap is the fallback's
                refusals.append(f"T1B0/{r['family']}/{r['name']}: no (T1,R) partner")
            continue
        differ = M.pair_mismatch(r, partner)
        pairs.append({"family": r["family"], "name": r["name"], "match": not differ, "differ": differ,
                      "partner_origin": partner["origin"]})
        if differ and partner["origin"] != "credited":
            refusals.append(f"pair {r['family']}/{r['name']}: the T1 cells' rows differ in {differ}")
    t0_rows = {tuple(r["key"]): r for r in t0_manifest.get("rows", [])}
    t0_pairs = []
    for r in rows:
        if r["origin"] == "witness":
            continue
        partner = t0_rows.get((T0_OF[r["cell"]], r["family"], r["name"]))
        if partner is None:
            refusals.append(f"{r['cell']}/{r['family']}/{r['name']}: no row of {T0_OF[r['cell']]} in the T0 manifest")
            continue
        differ = M.pair_mismatch(r, partner)
        t0_pairs.append({"cell": r["cell"], "family": r["family"], "name": r["name"], "match": not differ, "differ": differ,
                         "origin": r["origin"]})
        if differ and r["origin"] == "credited":
            credit["why"].append(f"{r['name']}: the credited row differs from {T0_OF[r['cell']]}'s in {differ}")
        elif differ:
            refusals.append(f"T-pair {r['cell']}/{r['family']}/{r['name']}: differs from {T0_OF[r['cell']]}'s row in {differ}")
    if credit["source"] == "step3":
        unpaired = sorted(p["name"] for p in pairs if p["family"] == "S" and p["partner_origin"] == "credited" and not p["match"])
        if unpaired:
            credit["why"].append(f"credited rows that do not pair with (T1,B0)'s: {unpaired}")
        credit["credited"] = not credit["why"] and not missing
        credit["fallback_required"] = bool(credit["why"])

    # identity (Q3) inside each cell, the determinism pair, and the cells' row counts
    by_id = {}
    for r in rows:
        if r["origin"] != "witness":
            by_id.setdefault((r["cell"], r["row_identity"]), []).append(r)
    for (cell, _), group in sorted(by_id.items()):
        keys = sorted((r["family"], r["name"]) for r in group)
        if len(group) > 1 and keys != [("B", n) for n in sorted(M.DETERMINISM_PAIR)]:
            refusals.append(f"{cell}: one row identity on {keys}")
    for cell in CELLS:
        pair = [r for r in rows if r["cell"] == cell and r["family"] == "B" and r["name"] in M.DETERMINISM_PAIR]
        if len(pair) == 2 and pair[0]["row_identity"] != pair[1]["row_identity"]:
            refusals.append(f"{cell}: the determinism pair {M.DETERMINISM_PAIR} has two row identities")
        if not missing:
            for fam in FAMILIES:
                if (cell, fam) == ("T1R", "S") and credit.get("why"):
                    continue  # a failed credit leaves the 21 to the fallback rows
                n = sum(1 for r in rows if r["cell"] == cell and r["family"] == fam and r["origin"] != "witness")
                if n != N_ROWS[fam]:
                    refusals.append(f"{cell}/{fam}: {n} rows, not the declared {N_ROWS[fam]}")
        e_bkg = by_key.get((cell, "B", M.DETERMINISM_PAIR[0]))
        if e_bkg is not None and e_bkg["role"] != "E_bkg":
            refusals.append(f"{cell}/B/{M.DETERMINISM_PAIR[0]}: the list does not give it the E_bkg role")
    verdict = "STOP" if refusals else "INCOMPLETE" if missing else "BUILT"
    return {"schema": SCHEMA, "verdict": verdict, "root": M.norm(root), "missing": sorted(set(missing)),
            "refusals": refusals, "credit": credit, "pairs": pairs, "t0_pairs": t0_pairs, "rows": rows,
            "members": {d: {k: e.get(k) for k in ("edges", "index_sha256", "reused_from")} for d, e in members.items()},
            "counts": {c: {f: sum(1 for r in rows if r["cell"] == c and r["family"] == f and r["origin"] != "witness")
                           for f in FAMILIES} for c in CELLS},
            "label": "pairing, member sets and step (iii)'s credit only; no gate is read here"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--root", required=True)
    b.add_argument("--products", required=True, type=Path)
    b.add_argument("--members", required=True, type=Path)
    b.add_argument("--t0-manifest", required=True, type=Path)
    b.add_argument("--repo", default=".")
    b.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"refusing to overwrite {a.out}", file=sys.stderr)
        return RC_STOP
    t0_sha = None
    try:
        raw = a.t0_manifest.read_bytes()
        t0_sha = M.sha256_bytes(raw)
        doc = build(a.root, read_products(a.products), a.members, json.loads(raw), a.repo)
    except (Refusal, OSError, ValueError) as exc:
        doc = {"schema": SCHEMA, "verdict": "STOP", "refusals": [f"{type(exc).__name__}: {exc}"], "missing": [],
               "rows": [], "pairs": [], "t0_pairs": [], "credit": {}, "label": "refused before the rows were built"}
    doc["t0_manifest"] = {"path": M.norm(a.t0_manifest), "sha256": t0_sha}
    doc["products_list_sha256"] = M.sha256_bytes(a.products.read_bytes()) if a.products.is_file() else None
    doc["code_sha256"] = {f.name: M.sha256_bytes(f.read_bytes()) for f in (Path(__file__).resolve(), Path(M.__file__).resolve())}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"verdict": doc["verdict"], "refusals": len(doc["refusals"]), "missing": len(doc["missing"]),
                      "credited": doc.get("credit", {}).get("credited")}))
    return {"BUILT": 0, "INCOMPLETE": RC_INCOMPLETE}.get(doc["verdict"], RC_STOP)


if __name__ == "__main__":
    sys.exit(main())
