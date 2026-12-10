#!/usr/bin/env python3
"""Fix study step (iv), T1: the member rule (STEP4-T1-INTERFACE-SPEC.md §2, W-T1b; declaration §3.4).

A **member** is a distinct (simulation, observed) pair of a row's BASE construction: unjittered, unresampled, float32,
as prep builds it. Its digest, agreed with the readout lane (fs4-readout) on 2026-12-10, is

    member = sha256(json.dumps({"sim": {role: sim_r}, "obs": obs}, sort_keys=True, separators=(",", ":")))

* ``sim_r``: sha256 of the float64 C-order bytes of the role's reference rows P_r, the rows of its fit matrix that
  ``fb_pilot_s.references`` marks simulation. This is INDEX.json's ``sets.<s>.roles.<r>.reference.sha256_float64``.
* ``obs``: sha256 of the float64 C-order bytes of the observed rows at count > 0: the ref fit's rows that are not
  simulation (``s5n_pseudo.signed_sample`` puts them first).

One set is built per member, once, before any of its fits (``fs4_t1_entry.py prep``). The S member's set may be step
(iii)'s E1 set, reused IN PLACE (never copied or rebuilt; the limitation-resolver's correction of 2026-12-10), if
:func:`reuse_problems` finds nothing. Otherwise it is built under the T1 root. ``members.json`` (schema
``fs4-t1-members/1``) maps every row to its member and every member to its set:

    {"schema", "set", "members": {digest: {"edges", "index_sha256", "reused_from", "sim", "obs", "roles", "keys",
     "role_files"}}, "rows": {task_id: digest}}

A reused member's ``edges`` is the absolute step (iii) directory (its INDEX is unchanged, so it carries no "member").
A built one's is relative to the root, and its INDEX carries "member", "sim" and "obs".

E_sig (T1 erratum E1, the limitation-resolver's ruling (a), accepted by the compute-director on 2026-12-10): the
signal-only closure has no template rows, so its ref role has no reference population. Its set builds the three loop
roles only, and its prep receipt records the ref role as :data:`ESIG_REF`.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

SCHEMA = "fs4-t1-members/1"
PREP_SCHEMA = "fs4-t1-prep/1"
T1_SET = "E1"
ROLES = ("clf1", "reg", "clf2", "ref")  # fb_pilot_edges.ROLES
LOOP_ROLES = ("clf1", "clf2", "reg")
ESIG_REF = "not fitted: signal-only, n_tmpl 0"
S_REUSE_DIR = "/pscratch/sd/j/josephrb/pfbs-20261210/edges"  # the rerun 62950872's set (step3/rerun, #1970)
S_REUSE_INDEX_SHA256 = "8c9e81f5e40be6d3d08e92bd3d222c1d2b07d5957b8ef4b8c52cab68ce659927"
S_REUSE_INPUTS = {"npz_sha256": "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f",
                  "bkg_sha256": "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955",
                  "pseudo_seed": 990000, "truth": "eavail_shape"}
SET_POLICY = {"max_bin": 255, "offset": 0.0}  # fb_pilot_edges.SETS["E1"]


class Refusal(Exception):
    pass


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def rows_sha(x) -> str:
    return sha256_bytes(np.ascontiguousarray(np.asarray(x, np.float64)).tobytes())


def components(mats: dict, sim_fit: dict) -> dict:
    """{"sim": {role: sha256 of P_r}, "obs": sha256 of the observed rows} from role_matrices' output and each role's
    simulation mask over its fit rows (fb_pilot_s.references(exp, mats)[r]["sim_fit"])."""
    if set(mats) != set(ROLES) or set(sim_fit) != set(ROLES):
        raise Refusal(f"the roles are {sorted(mats)} / {sorted(sim_fit)}, not {sorted(ROLES)}")
    sim = {}
    for r in ROLES:
        fit, mask = np.asarray(mats[r][0]), np.asarray(sim_fit[r], bool)
        if mask.shape != (fit.shape[0],):
            raise Refusal(f"{r}: the simulation mask has shape {mask.shape}, not ({fit.shape[0]},)")
        sim[r] = rows_sha(fit[mask])
    ref_fit, ref_mask = np.asarray(mats["ref"][0]), np.asarray(sim_fit["ref"], bool)
    n_o = int((~ref_mask).sum())
    if ref_mask[:n_o].any() or not ref_mask[n_o:].all():
        raise Refusal("ref: the observed rows are not the fit's leading rows")
    return {"sim": sim, "obs": rows_sha(ref_fit[:n_o])}


def member_digest(comp: dict) -> str:
    return sha256_bytes(json.dumps({"sim": comp["sim"], "obs": comp["obs"]}, sort_keys=True,
                                   separators=(",", ":")).encode())


def reuse_problems(index_path: Path, comp: dict, inputs: dict, want_sha: str = S_REUSE_INDEX_SHA256) -> list[str]:
    """Why step (iii)'s set may NOT serve this member (empty: it may). The INDEX at its pinned sha256; the set's
    policy E1's; each role's reference rows' digest the member's; the INDEX's inputs this row's. The observed rows are
    not in step (iii)'s INDEX: equal inputs make them the same construction's."""
    try:
        raw = Path(index_path).read_bytes()
    except OSError as exc:
        return [f"the step (iii) INDEX is not readable: {exc}"]
    if sha256_bytes(raw) != want_sha:
        return [f"the step (iii) INDEX is not at {want_sha}"]
    index = json.loads(raw)
    bad = []
    s = index.get("sets", {}).get(T1_SET)
    if s is None:
        return [f"the step (iii) INDEX has no set {T1_SET}"]
    if {k: s.get(k) for k in SET_POLICY} != SET_POLICY:
        bad.append(f"set {T1_SET}'s policy is {({k: s.get(k) for k in SET_POLICY})}, not {SET_POLICY}")
    for r in ROLES:
        got = s.get("roles", {}).get(r, {}).get("reference", {}).get("sha256_float64")
        if got != comp["sim"][r]:
            bad.append(f"{r}: the reference rows' digest is {got}, not the member's {comp['sim'][r]}")
    want = {k: inputs.get(k) for k in S_REUSE_INPUTS}
    if index.get("inputs") != want:
        bad.append(f"the INDEX's inputs are {index.get('inputs')}, not this row's {want}")
    return bad


def role_files(edges: Path) -> dict:
    """{role: sha256 of its E1 file} of a built or reused set, from the files themselves."""
    index = json.loads((Path(edges) / "INDEX.json").read_text())
    return {r: sha256_bytes((Path(edges) / v["file"]).read_bytes()) for r, v in index["sets"][T1_SET]["roles"].items()}


def receipt(key: str, comp: dict, edges: str, index_sha256: str, reused_from: str | None, seconds: dict,
            files: dict, roles: dict | None = None, reuse_refused: list | None = None) -> dict:
    """One prep task's record (fs4_t1_entry.py prep writes it)."""
    return {"schema": PREP_SCHEMA, "key": key, "member": member_digest(comp), "sim": comp["sim"], "obs": comp["obs"],
            "edges": edges, "index_sha256": index_sha256, "reused_from": reused_from, "role_files": files,
            "roles": roles or {r: "built" for r in ROLES}, "reuse_refused": reuse_refused or [], "seconds": seconds}


def compose(receipts: list[dict], rows: dict[str, str]) -> dict:
    """members.json from the prep receipts and each row's prep key. Two keys with one member must have built the same
    set (equal role files); the first key's set serves both. A row whose key has no receipt refuses."""
    by_key, members = {}, {}
    for rc in sorted(receipts, key=lambda r: r["key"]):
        if rc.get("schema") != PREP_SCHEMA:
            raise Refusal(f"{rc.get('key')}: not a {PREP_SCHEMA} receipt")
        if rc["key"] in by_key:
            raise Refusal(f"two receipts for prep key {rc['key']}")
        if member_digest({"sim": rc["sim"], "obs": rc["obs"]}) != rc["member"]:
            raise Refusal(f"{rc['key']}: the member digest is not its components'")
        by_key[rc["key"]] = rc
        m = members.get(rc["member"])
        if m is None:
            members[rc["member"]] = {"edges": rc["edges"], "index_sha256": rc["index_sha256"],
                                     "reused_from": rc["reused_from"], "sim": rc["sim"], "obs": rc["obs"],
                                     "roles": rc["roles"], "keys": [rc["key"]], "role_files": rc.get("role_files")}
        else:
            if rc.get("role_files") != m["role_files"] or rc["roles"] != m["roles"]:
                raise Refusal(f"{rc['key']} and {m['keys'][0]} are one member but built different sets")
            m["keys"].append(rc["key"])
    out_rows = {}
    for tid, key in sorted(rows.items()):
        if key not in by_key:
            raise Refusal(f"row {tid}: its prep key {key} has no receipt")
        out_rows[tid] = by_key[key]["member"]
    return {"schema": SCHEMA, "set": T1_SET, "members": members, "rows": out_rows}


def resolve(members_path: Path, task_id: str) -> tuple[str, dict, Path]:
    """(member, entry, edges dir) of one row, or a refusal: the row is listed, its member's set exists, and the set's
    INDEX is at the sha256 members.json records."""
    try:
        doc = json.loads(Path(members_path).read_text())
    except (OSError, ValueError) as exc:
        raise Refusal(f"{members_path} is not readable: {exc}") from None
    if doc.get("schema") != SCHEMA:
        raise Refusal(f"{members_path} is not a {SCHEMA} file")
    member = doc["rows"].get(task_id)
    if member is None:
        raise Refusal(f"row {task_id} is not in {members_path}")
    entry = doc["members"].get(member)
    if entry is None:
        raise Refusal(f"row {task_id}'s member {member} has no set")
    edges = Path(entry["edges"])
    if not edges.is_absolute():
        edges = Path(members_path).resolve().parent / edges
    index = edges / "INDEX.json"
    try:
        got = sha256_bytes(index.read_bytes())
    except OSError as exc:
        raise Refusal(f"row {task_id}'s set is missing: {exc}") from None
    if got != entry["index_sha256"]:
        raise Refusal(f"row {task_id}'s set INDEX is not at {entry['index_sha256']}")
    return member, entry, edges
