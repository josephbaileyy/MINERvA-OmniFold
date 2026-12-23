#!/usr/bin/env python3
"""The data central at M': ``ensemble_data`` C-BIND across a DECLARED producer code delta (fs4-readout, 2026-12-13;
the director's rulings of 2026-12-12, README.md).

The LL5D data-central check re-runs the 135 central ``data_b-_j-`` at the fixed producer M' and asks whether its
product is RS4's. ``ensemble_data``'s C-BIND mode (``prepare_attempt``, ensemble_data.py:900-916) pins every producer
module to the code digests the REFERENCE records, and the reference (the tape copy) records abdc88c5's code. Five of
those files differ at M', so the mode refuses (C-PINS) before it runs. And s5p_numerics writes the producer digests
into the product's meta (a4fde1d9:nd-unfolding/s5p_numerics.py:210), so the strict meta comparison and the product
identity differ at M' even when every array is the same bit for bit.

``ensemble_data.py`` is imported and NOT modified. This entrypoint replaces three of its module functions for this
process only:

* ``code_pins``: the original builds the pins from the reference's ``code_sha256``; then each of the delta's files
  (``tables/code-delta.json``, computed by ``make_dc.py`` from ``git show``) must be pinned at its OLD sha256 and is
  re-pinned at its NEW one. A delta file the reference does not record, at another digest, or missing or not a regular
  file in the producer checkout is a Stop; so is a reference whose ``.py`` key set is not the table's. Every other pin
  is the original's, so ``verify_pins`` still refuses a sixth changed module, and a delta file whose deploy bytes are
  not its new sha256.
* ``check_binding``: before the original runs, the remade meta's ``code_sha256`` is normalized by
  ``fixval_core._meta_code_normalized`` (imported, not copied): each of the delta's keys must hold its NEW sha256 and
  is set to the reference's value, which must be its OLD sha256. The two key sets must be equal. Nothing else in the
  meta is touched, so any other difference fails the original's strict comparison; the arrays are not touched.
* ``publish_verdict``: before the original writes the record, the control ``C-DELTA-VERDICT``: (i) the identity of
  the non-meta arrays equals the reference's (the bitwise core; RS4's C-BIND made RS4's arrays the reference's bit
  for bit); (ii) the identity after the normalization equals RS4's ``product_identity_sha256``
  (``--expect-identity``); (iii) the raw identity, recorded (it differs by construction). PASS needs (i) AND (ii);
  otherwise the verdict is FAIL.

    python3 -B ens_data_delta.py --code-delta F --expect-code-delta-sha256 SHA --expect-identity SHA -- \\
        <ensemble_data.py's argv, C-BIND mode: --reference, never --reference-free or --make-table>

MEASURES, when run: one ensemble_data attempt. CANNOT AUTHORIZE: any job; any change to a reported number.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
ENS = REPO / "nd-unfolding/ensemble"
for _p in (ENS / "fixval", ENS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ensemble_common as ec  # noqa: E402
import ensemble_data as ed  # noqa: E402
import fixval_core as fv  # noqa: E402

SCHEMA = "ensemble-data-code-delta/1"
MODE = "cbind-code-delta-data"
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")
N_DELTA = 5         # the director's count (2026-12-12): five files differ old -> M'; also make_dc.N_DELTA
TABLE = HERE / "tables/code-delta.json"
#: the committed table's sha256, a copy that make_dc.py refuses unless it equals the generated table's (read 2
#: finding 1: a caller-supplied digest alone would authenticate any table at the right path)
TABLE_SHA256 = "4129ccb8642bff5a9bd49f17e119408de43e573681da46fd868ef5a8995c47b4"
ORIGINAL = {"code_pins": ed.code_pins, "check_binding": ed.check_binding, "publish_verdict": ed.publish_verdict}


def load_delta(path, expect_sha256: str) -> dict:
    """The committed code-delta table, refused unless its bytes are the pinned ones and its rows are well formed."""
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expect_sha256:
        raise ed.Stop(f"C-DELTA: {path} is not the pinned code-delta table {expect_sha256}")
    doc = json.loads(raw)
    files, same = doc.get("files"), doc.get("unchanged")
    if doc.get("schema") != SCHEMA or not isinstance(files, list) or not files or not isinstance(same, list):
        raise ed.Stop(f"C-DELTA: {path} is not an {SCHEMA} table")
    if not (HEX40.fullmatch(str(doc.get("old_commit"))) and HEX40.fullmatch(str(doc.get("new_commit")))):
        raise ed.Stop("C-DELTA: the table's commits are not 40 hex")
    if len(files) != N_DELTA:
        raise ed.Stop(f"C-DELTA: the table declares {len(files)} changed files, not the ruled {N_DELTA}")
    rs4 = doc.get("rs4") or {}
    if not all(HEX64.fullmatch(str(rs4.get(k))) for k in ("product_identity_sha256", "reference_sha256",
                                                           "roster_sha256")):
        raise ed.Stop("C-DELTA: the table records no RS4 product identity, reference and roster sha256")
    names = [r.get("path") for r in files] + [r.get("path") for r in same]
    if len({Path(str(n)).name for n in names}) != len(names):
        raise ed.Stop("C-DELTA: the table names a basename twice")
    for r in files:
        if not (HEX64.fullmatch(str(r.get("old_sha256"))) and HEX64.fullmatch(str(r.get("new_sha256")))) \
                or r["old_sha256"] == r["new_sha256"]:
            raise ed.Stop(f"C-DELTA: the row {r.get('path')} does not name two different sha256")
    for r in same:
        if not HEX64.fullmatch(str(r.get("old_sha256"))) or r.get("new_sha256") != r["old_sha256"]:
            raise ed.Stop(f"C-DELTA: the unchanged row {r.get('path')} does not name one sha256 twice")
    return doc


def py_keys(code: dict) -> set:
    return {k for k in code if isinstance(k, str) and k.endswith(".py")}


def metadata_text(path: Path, protected) -> str:
    """a git metadata file's text: fence-checked, then lstat'ed (a regular file, not a symlink, ONE link, so a hard
    link to a fenced file is refused: read 4 finding 5) before it is opened"""
    ed.check_paths([path], protected)
    try:
        st = os.lstat(path)
    except OSError as exc:
        raise ed.Stop(f"C-DELTA: {path}: {exc}") from exc
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise ed.Stop(f"C-DELTA: {path} is not a regular single-link file")
    return path.read_text()


def link_target(path: Path, prefix: str, protected) -> Path:
    """the directory a git link file names (``.git`` with its ``gitdir: `` prefix; ``commondir`` and a worktree's
    ``gitdir`` backlink without one), resolved against the file's directory. The file is fence-checked and must be a
    regular file, not a symlink, BEFORE it is read (read 3 finding 3)."""
    m = re.fullmatch(re.escape(prefix) + r"(\S[^\n]*)\n?", metadata_text(path, protected))
    if not m:
        raise ed.Stop(f"C-DELTA: {path} is not a git link{' (' + prefix.strip() + ')' if prefix else ''}")
    target = Path(m[1])
    target = target if target.is_absolute() else path.parent / target
    ed.check_paths([target], protected)   # as spelled AND resolved, before any caller resolves it (read 4 finding 5)
    return target


def deploy_head(repo) -> str:
    """The producer checkout's HEAD, read from the login's deploy layout WITHOUT running git (so no git metadata,
    config or include is followed: read 3 finding 3). The producer must be a git WORKTREE root of the deploy's wrapper
    clone, ``<repo>/../wrapper/.git`` (``git worktree add --detach``, login_dc.sh): its ``.git`` a regular file
    naming ``<wrapper>/.git/worktrees/<id>``, whose ``commondir`` is the wrapper's ``.git`` and whose ``gitdir``
    backlink is THIS ``.git`` (a copied ``.git`` file in another directory is refused: read 3 finding 2); a
    subdirectory is refused (read 2 finding 2). Every path is checked against ensemble_data's cov2d fence (its pinned
    list, as written and resolved, as ensemble_data.main does) and is not a symlink before it is read. The worktree's
    detached ``HEAD`` must be one 40-hex commit."""
    protected = tuple(Path(p) for p in ed.evw.strict_json(ed.pinned_bytes(ed.FENCE, ed.FENCE_SHA))
                      ["cov2d_protected_paths"])
    protected = tuple(dict.fromkeys([*protected, *(p.resolve() for p in protected)]))
    repo = ed.strict_path(repo, "--producer-repo")
    ed.check_paths([repo], protected)
    dotgit = repo / ".git"
    ed.check_paths([dotgit], protected)
    if dotgit.is_symlink() or not dotgit.is_file():
        raise ed.Stop(f"C-DELTA: {repo} is not a worktree root of the deploy (its .git is not a regular file)")
    wrapper_git = repo.parent / "wrapper" / ".git"
    ed.check_paths([wrapper_git], protected)
    if wrapper_git.is_symlink() or not wrapper_git.is_dir():
        raise ed.Stop(f"C-DELTA: the deploy wrapper {wrapper_git} is not a git directory")
    gitdir = link_target(dotgit, "gitdir: ", protected)
    ed.check_paths([gitdir], protected)
    if gitdir.is_symlink() or not gitdir.is_dir() or gitdir.resolve().parent != wrapper_git.resolve() / "worktrees":
        raise ed.Stop(f"C-DELTA: {repo}'s git directory {gitdir} is not a worktree of the deploy wrapper {wrapper_git}")
    if link_target(gitdir / "commondir", "", protected).resolve() != wrapper_git.resolve():
        raise ed.Stop(f"C-DELTA: {gitdir}'s common directory is not the deploy wrapper {wrapper_git}")
    if link_target(gitdir / "gitdir", "", protected).resolve() != dotgit.resolve():
        raise ed.Stop(f"C-DELTA: {gitdir} belongs to another worktree, not {repo}")
    m = re.fullmatch(r"([0-9a-f]{40})\n?", metadata_text(gitdir / "HEAD", protected))
    if not m:
        raise ed.Stop(f"C-DELTA: {repo}'s HEAD is not one detached commit")
    return m[1]


def make_code_pins(delta: dict):
    def code_pins(meta, repo, writer):
        """The original pins, then each delta file moved from its old sha256 to its new one (module docstring)."""
        code = meta.get("code_sha256")
        if not isinstance(code, dict):
            raise ed.Stop("C-DELTA: the reference records no code_sha256 map")
        want = {Path(r["path"]).name for r in delta["files"]} | {Path(r["path"]).name for r in delta["unchanged"]}
        if py_keys(code) != want:
            raise ed.Stop(f"C-DELTA: the reference's code files {sorted(py_keys(code))} are not the table's "
                          f"{sorted(want)}")
        pins = ORIGINAL["code_pins"](meta, repo, writer)
        repo = Path(repo)
        for r in delta["files"]:
            path = repo / r["path"]
            if path not in pins:
                raise ed.Stop(f"C-DELTA: the reference does not pin {r['path']}")
            if pins[path] != r["old_sha256"]:
                raise ed.Stop(f"C-DELTA: the reference records {r['path']} at {pins[path]}, not the delta's old "
                              f"{r['old_sha256']}")
            if path.is_symlink() or not path.is_file():
                raise ed.Stop(f"C-DELTA: {path} is missing or not a regular file")
            pins[path] = r["new_sha256"]
        for r in delta["unchanged"]:
            path = repo / r["path"]
            if pins.get(path) != r["old_sha256"]:
                raise ed.Stop(f"C-DELTA: the reference records {r['path']} at {pins.get(path)}, not the table's "
                              f"{r['old_sha256']}")
        return pins
    return code_pins


def normalized_meta(remade_meta: dict, saved_meta: dict, delta: dict) -> tuple[dict, dict]:
    """The remade meta with the delta's code digests set to the reference's (fixval_core._meta_code_normalized), and
    the normalization's record. Refuses nothing: a failed key is ``pass`` False."""
    rmeta, smeta = copy.deepcopy(remade_meta), copy.deepcopy(saved_meta)
    rc, sc = rmeta.get("code_sha256"), smeta.get("code_sha256")
    same_keys = isinstance(rc, dict) and isinstance(sc, dict) and set(rc) == set(sc)
    old_ok = isinstance(sc, dict) and all(sc.get(Path(r["path"]).name) == r["old_sha256"] for r in delta["files"])
    try:
        norm = fv._meta_code_normalized(rmeta, smeta, {"files": {Path(r["path"]).name: r["new_sha256"]
                                                                 for r in delta["files"]}})
    except ec.Refused as exc:
        norm = {"pass": False, "error": str(exc), "files": {}}
    complete = sorted(norm.get("files", {})) == sorted(Path(r["path"]).name for r in delta["files"])
    rec = {"pass": bool(norm["pass"] and same_keys and old_ok and complete), "files": norm.get("files"),
           "key_sets_equal": same_keys, "reference_holds_old": old_ok, "all_delta_keys": complete}
    return rmeta, rec


def product_line(v: dict) -> str:
    """The product's lines, printed at C-BIND BEFORE the original checks: not the verdict (``final_line`` is)."""
    i, ii, iii = (v.get(k) or {} for k in ("i_arrays_identity", "ii_normalized_identity", "iii_raw_identity"))
    return ("DELTA-PRODUCT " + ("PASS" if v["pass"] else "FAIL")
            + f" (i) arrays={i.get('pass')} remade={i.get('remade')} reference={i.get('reference')}"
            + f" (ii) normalized={ii.get('pass')} remade={ii.get('remade')} expected={ii.get('expected')}"
            + f" (iii) raw={iii.get('remade')} differs={iii.get('differs_from_expected')}"
            + f" normalization={(v.get('normalization') or {}).get('pass')}"
            + " (not the verdict: C-BIND and the record follow)")


def final_line(verdict: str, rc: int, v: dict) -> str:
    """The member's verdict, printed after the original publish_verdict wrote run.json: PASS only when the record's
    verdict is PASS, it returned 0 and C-DELTA-VERDICT passed."""
    ok = verdict == "PASS" and rc == 0 and bool(v.get("pass"))
    return (f"DELTA-VERDICT {'PASS' if ok else 'FAIL'} record={verdict} rc={rc} "
            f"normalized={(v.get('ii_normalized_identity') or {}).get('remade')} "
            f"raw={(v.get('iii_raw_identity') or {}).get('remade')}")


def make_check_binding(delta: dict, state: dict, expect_identity: str):
    def check_binding(writer, remade, saved, captured, relocation, lateral=False):
        """The three lines are computed and printed HERE (with their digests), before the original C-BIND, and put
        into its result, so a run that then stops at C-BIND keeps them in STOP.json's controls."""
        rmeta, norm = normalized_meta(ed.metadata(remade), ed.metadata(saved), delta)
        normalized = {**remade, "meta": ed.meta_array(rmeta)}
        state.update(remade=remade, saved=saved, normalized=normalized, normalization=norm)
        state["verdict"] = delta_verdict(state, expect_identity, ec.product_identity_sha256(remade))
        print(product_line(state["verdict"]), flush=True)
        result = ORIGINAL["check_binding"](writer, normalized, saved, captured, relocation, lateral=lateral)
        result["code_delta_normalization"] = norm
        result["code_delta_verdict"] = state["verdict"]
        result["pass"] = bool(result["pass"] and norm["pass"])
        return result
    return check_binding


def arrays_identity(arrays: dict) -> str:
    return ec.product_identity_sha256({k: v for k, v in arrays.items() if k != "meta"})


def delta_verdict(state: dict, expect_identity: str, raw_identity) -> dict:
    """C-DELTA-VERDICT's three lines (module docstring); ``pass`` is (i) AND (ii) AND the normalization's pass (each
    delta key at its M' sha, the reference at its old sha, the key sets equal): a key off its M' sha is replaced all
    the same by the normalizer, so (ii) alone cannot see it."""
    if not all(k in state for k in ("remade", "saved", "normalized")):
        return {"pass": False, "error": "no product reached C-BIND"}
    i_have, i_want = arrays_identity(state["remade"]), arrays_identity(state["saved"])
    ii_have = ec.product_identity_sha256(state["normalized"])
    out = {"i_arrays_identity": {"remade": i_have, "reference": i_want, "pass": i_have == i_want},
           "ii_normalized_identity": {"remade": ii_have, "expected": expect_identity,
                                      "pass": ii_have == expect_identity},
           "iii_raw_identity": {"remade": raw_identity, "differs_from_expected": raw_identity != expect_identity},
           "normalization": state.get("normalization")}
    out["pass"] = bool(out["i_arrays_identity"]["pass"] and out["ii_normalized_identity"]["pass"]
                       and (state.get("normalization") or {}).get("pass"))
    return out


def make_publish_verdict(delta: dict, state: dict, delta_ref: dict):
    def publish_verdict(out, record, digests, verdict):
        """C-DELTA-VERDICT into the record (the line computed at C-BIND; its raw identity must be the record's), and
        a failing one makes the verdict FAIL."""
        v = state.get("verdict") or {"pass": False, "error": "no product reached C-BIND"}
        raw = (v.get("iii_raw_identity") or {}).get("remade")
        if v["pass"] and raw != record.get("product_identity_sha256"):
            v = {**v, "pass": False, "error": f"the raw identity {raw} is not the record's "
                                              f"{record.get('product_identity_sha256')}"}
        record.setdefault("controls", {})["C-DELTA-VERDICT"] = v
        record["code_delta"] = {"mode": MODE, **delta_ref, "old_commit": delta["old_commit"],
                                "new_commit": delta["new_commit"], "files": delta["files"]}
        if not v["pass"]:
            verdict = "FAIL"
        rc = ORIGINAL["publish_verdict"](out, record, digests, verdict)
        print(final_line(verdict, rc, v), flush=True)
        return rc
    return publish_verdict


def parse(argv):
    if "--" not in argv:
        raise SystemExit("usage: ens_data_delta.py --code-delta F --expect-code-delta-sha256 SHA --expect-identity SHA "
                         "-- <ensemble_data argv>")
    at = argv.index("--")
    ap = argparse.ArgumentParser(prog="ens_data_delta.py")
    ap.add_argument("--code-delta", type=Path, required=True)
    ap.add_argument("--expect-code-delta-sha256", required=True)
    ap.add_argument("--expect-identity", required=True)
    a = ap.parse_args(argv[:at])
    rest = argv[at + 1:]
    if not HEX64.fullmatch(a.expect_identity) or not HEX64.fullmatch(a.expect_code_delta_sha256):
        ap.error("--expect-identity and --expect-code-delta-sha256 are sha256")
    # ensemble_data's OWN parser: the values checked here are the ones its main will use (read 1 finding 3)
    inner = ed.parse_cli(rest)
    if inner.reference is None or inner.reference_free or inner.make_table:
        ap.error("the ensemble_data argv must be C-BIND mode: --reference, no --reference-free or --make-table")
    return a, rest, inner


def install(delta: dict, expect_identity: str, delta_ref: dict) -> dict:
    state = {}
    ed.code_pins = make_code_pins(delta)
    ed.check_binding = make_check_binding(delta, state, expect_identity)
    ed.publish_verdict = make_publish_verdict(delta, state, delta_ref)
    return state


def main(argv=None) -> int:
    a, rest, inner = parse(list(sys.argv[1:] if argv is None else argv))
    try:
        if a.code_delta.resolve() != TABLE.resolve():
            raise ed.Stop(f"C-DELTA: {a.code_delta} is not this package's committed table {TABLE}")
        if a.expect_code_delta_sha256 != TABLE_SHA256:
            raise ed.Stop(f"C-DELTA: --expect-code-delta-sha256 is not the committed table's {TABLE_SHA256}")
        delta = load_delta(a.code_delta, a.expect_code_delta_sha256)
        if a.expect_identity != delta["rs4"]["product_identity_sha256"]:
            raise ed.Stop(f"C-DELTA: --expect-identity {a.expect_identity} is not the table's RS4 identity "
                          f"{delta['rs4']['product_identity_sha256']}")
        rs4 = delta["rs4"]
        if inner.expect_reference_sha256 != rs4["reference_sha256"] or inner.expect_roster_sha256 != rs4["roster_sha256"]:
            raise ed.Stop(f"C-DELTA: the reference/roster sha256 {inner.expect_reference_sha256}/"
                          f"{inner.expect_roster_sha256} are not RS4's {rs4['reference_sha256']}/{rs4['roster_sha256']}")
        prod = inner.producer_repo
        head = deploy_head(prod)
        if head != delta["new_commit"]:
            raise ed.Stop(f"C-DELTA: the producer checkout {prod} is at {head}, not M' {delta['new_commit']}")
    except (ed.Stop, OSError, ValueError) as exc:
        print(f"ens_data_delta: STOP {exc}", file=sys.stderr)
        return ed.RC_STOP
    install(delta, a.expect_identity, {"table": str(a.code_delta), "table_sha256": a.expect_code_delta_sha256})
    return ed.main(rest)


if __name__ == "__main__":
    sys.exit(main())
