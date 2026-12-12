#!/usr/bin/env python3
"""ENSEMBLE (B), ``ll5d_b``: C-BIND across the KNOWN_ISSUES 113 fix (the director's option A, 2026-12-12). The roles
the fix does not reach (every role but toy, stat and control) rerun at M' and must reproduce their v1 products BIT
FOR BIT, although three producer files changed between M'^1 and M'. ``ens_ll5d_b.py``, ``ens_capture.py`` and
``ens_ll5d_fix.py`` are imported and never edited.

The allowance is ``CODE_DELTA``: exactly three (path, M'^1 blob, M' blob) triples, each blob named by its sha256
(what a product's meta records) and its git blob id (what a blob-less producer clone can compare without reading a
blob: ``git ls-tree`` at M'^1, never ``git show``). Nothing else may differ.

Subcommands:

* ``run --definition 135 --producer-repo M' --class C --code-reference F... [--stat-reference-argv F] -- unfold
  <ll5d_b's argv>``: ``ens_ll5d_b.run`` unchanged, with ``CBindMode``. Before any producer import: DEF 135, a role
  the fix does not reach, every expected product and every reference a ``C`` product of the pinned 135 release
  manifest, then ``cbind_code_guard`` (the deploy's three files are the M' blobs and were the M'^1 blobs at M'^1, by
  tree; every digest a reference records is the deploy's except the allowance's basenames, which must be the M'^1
  sha256). After the producer import and again after the writer: ``loaded_delta`` (every loaded producer module is
  M'^1's blob at its path, except the three paths). The run record says mode ``cbind-code-delta``.
* ``cbind-check --remade DIR --saved DIR --manifest TSV --out JSON --pins-old SHA --pins-new SHA
  --relocation-verdict V``: rerun-check's flags. For every remade product the manifest names (and no other):
  ``cbind_row``. Writes ``ensemble-cbind/1``; rc 0 PASS, 9 otherwise, 3 when --out exists.

MEASURES, when run: the writer's products, side files and run record, or the cbind-check record. CANNOT AUTHORIZE:
any job, any change to ``ll5d_b`` or to a reported number.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ENS = _HERE.parent
for _p in (_HERE, _ENS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ens_capture as cap  # noqa: E402
import ens_ll5d_b as eb  # noqa: E402
import ens_ll5d_fix as lf  # noqa: E402
import ensemble_common as ec  # noqa: E402
import fixval_core as fv  # noqa: E402

RC_STOP = eb.RC_STOP
MODE = "cbind-code-delta"
SCHEMA = "ensemble-cbind/1"
#: M'^1: the first parent of #2116's merge (M' = a4fde1d9cae498d39161dd0478de95258db36c69), the code every v1 ll5d_b
#: product was made with
MPRIME_1 = "e58e6db723b12e06f55162afe1c480b697f43cbd"
#: (path, M'^1 sha256, M' sha256, M'^1 git blob, M' git blob): the director's ruling, 2026-12-12, exactly
CODE_DELTA = (
    ("nd-unfolding/s5c_unfold.py",
     "510d749a2e82fa448de6172753ae2adc9ebd81a89d4f18bf76beb5faa8bb3968",
     "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de",
     "e21c033b779fc604fa6cda72f1fc71d7f58b1e9c", "88689c7103ad58e736a28432128eb2238c2d8308"),
    ("nd-unfolding/s5n_pseudo.py",
     "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c",
     "c25b7534fb4044ca6f72e933763e46d0670639878effdeef1980f09ef48e5af1",
     "1a1898fe6b5a2c6b66d7b77d4d1f02e1fbb81f59", "882374c5b8e853b21491fa4f0ebb11b8901873a2"),
    ("nd-unfolding/s5c_pseudo.py",
     "d81d4f46fb55f25fdf7ce2e4b9a9a63bf876beaf754bdc250eee974579e11f5d",
     "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
     "64204d0a53218911f8877aa14a2a8e18fd503fa2", "5a6a6e3fa278558902e620f16e236cf65cadd0d4"),
)
USAGE = ("run --definition 135 --producer-repo DIR --class C --code-reference F... [--stat-reference-argv F] -- unfold "
         "<ll5d_b argv> | cbind-check --remade DIR --saved DIR --manifest TSV --out JSON --pins-old SHA --pins-new SHA "
         "--relocation-verdict V")


def delta_record() -> list[dict]:
    return [dict(zip(("path", "old_sha256", "new_sha256", "old_blob", "new_blob"), t)) for t in CODE_DELTA]


def by_base() -> dict[str, tuple]:
    return {Path(t[0]).name: t for t in CODE_DELTA}


# -------------------------------------------------------------------------------------------------- the code

def _git(root: Path, *args: str) -> bytes:
    r = subprocess.run(["git", "-C", str(root), "--literal-pathspecs", *args], capture_output=True)
    if r.returncode != 0:
        raise ec.Refused(f"git {' '.join(args[:2])} in {root}: rc={r.returncode} "
                         f"{r.stderr.decode(errors='replace').strip()[:300]}")
    return r.stdout


def mprime_1_tree(root: Path) -> dict[str, str]:
    """M'^1's blob id per path, from the TREE only (``git ls-tree``): a blob-less clone holds every tree and no
    blob outside its sparse set, so no blob at M'^1 is ever read (ens-build, 2026-12-12)."""
    _git(root, "cat-file", "-e", f"{MPRIME_1}^{{commit}}")
    out = {}
    for line in _git(root, "ls-tree", "-r", "-z", MPRIME_1).decode().split("\0"):
        if line:
            head, rel = line.split("\t", 1)
            kind, blob = head.split()[1:3]
            if kind == "blob":
                out[rel] = blob
    return out


def deploy_delta(root: Path) -> dict:
    """The deploy's three files: each tracked at its path, its bytes the M' blob (sha256 and git blob id), and M'^1's
    tree naming the M'^1 blob there. Refuses otherwise."""
    root = Path(root)
    old_tree, tracked = mprime_1_tree(root), cap._tracked_blobs(root)
    for path, old_sha, new_sha, old_blob, new_blob in CODE_DELTA:
        if old_tree.get(path) != old_blob:
            raise ec.Refused(f"code delta: M'^1 {MPRIME_1[:12]} has {path} at blob {old_tree.get(path)}, not the "
                             f"allowance's old blob {old_blob}")
        if tracked.get(path) != new_blob:
            raise ec.Refused(f"code delta: the deploy tracks {path} at blob {tracked.get(path)}, not the allowance's "
                             f"new blob {new_blob}")
        raw = (root / path).read_bytes()
        if cap._git_blob(raw) != new_blob or hashlib.sha256(raw).hexdigest() != new_sha:
            raise ec.Refused(f"code delta: the deploy's {path} is not the allowance's new blob {new_sha}")
    return {"pass": True, "mprime_1": MPRIME_1, "files": delta_record()}


def cbind_code_guard(references: list, deploy_root) -> dict:
    """Before any unfold: ``deploy_delta``; then, per reference, every FILE digest its meta records in
    ``code_sha256``: a key whose basename is an allowance file must be that file's M'^1 sha256 (and pins the M'
    one); every other must be the deploy's tracked file of that basename, found uniquely (as
    ``ens_capture.code_guard``). A reference that records none of the three is a plain reproduction
    (``ens_ll5d_b.py``). Each row's ``files`` is the M' set, which ``pinned_code`` and the module-origin check use.
    Refuses on any failure."""
    if not references:
        raise ec.Refused("C-BIND code delta: no --code-reference")
    if deploy_root is None:
        raise ec.Refused("C-BIND code delta: no producer checkout given (--producer-repo)")
    deploy_root = Path(deploy_root)
    delta = deploy_delta(deploy_root)
    names, allowed = cap._tracked_by_basename(deploy_root), by_base()
    rows = []
    for ref in references:
        _, arr = ec.read_npz_hashed(ref)
        record = json.loads(str(arr["meta"])).get("code_sha256") or {}
        files = {k: v for k, v in record.items() if isinstance(v, str) and cap._HEX64.fullmatch(v)}
        if not files:
            raise ec.Refused(f"C-BIND code delta: {Path(ref).name} records no code digest")
        effective, moved, bad = {}, {}, {}
        for key, want in sorted(files.items()):
            base = key.rsplit(":", 1)[-1]
            if base in allowed:
                path, old_sha, new_sha = allowed[base][:3]
                if want != old_sha:
                    bad[key] = {"want": want, "why": f"not the allowance's old {path} {old_sha}"}
                    continue
                effective[key], moved[key] = new_sha, {"reference": want, "deploy": new_sha}
                continue
            hits = names.get(base, [])
            if len(hits) != 1:
                bad[key] = {"want": want, "why": f"{len(hits)} tracked files named {base}"}
                continue
            have = hashlib.sha256((deploy_root / hits[0]).read_bytes()).hexdigest()
            if have != want:
                bad[key] = {"want": want, "have": have, "file": hits[0], "why": "outside the code delta"}
                continue
            effective[key] = want
        if bad:
            raise ec.Refused(f"C-BIND code delta: {Path(ref).name}: {json.dumps(bad)[:1500]}")
        if not moved:
            raise ec.Refused(f"C-BIND code delta: {Path(ref).name} records none of the delta's files: a plain "
                             "reproduction (ens_ll5d_b.py)")
        rows.append({"reference": Path(ref).name, "pass": True, "n_files": len(files), "files": effective,
                     "reference_files": files, "code_delta": moved})
    return {"pass": True, "mode": MODE, "deploy_delta": delta, "rows": rows}


def loaded_delta(root, origins: dict) -> dict:
    """Every loaded producer module (``module_origins``' origins: name -> file) is, at its path in the producer
    checkout ``root``, the blob M'^1's tree names there, except the allowance's three paths, which must be its M'
    blob. Blob ids only: the deploy side hashed from the loaded bytes, M'^1's from its tree. Never raises: a record
    with ``pass``."""
    try:
        root = Path(root).resolve()
        old_tree, new = mprime_1_tree(root), {t[0]: t[4] for t in CODE_DELTA}
        differ, outside, rows = [], {}, 0
        for name, f in sorted(origins.items()):
            p = Path(f).resolve()
            if root not in p.parents:
                outside[name] = f"{p} is not under the producer checkout"
                continue
            rel = p.relative_to(root).as_posix()
            blob = cap._git_blob(p.read_bytes())
            rows += 1
            if rel in new:
                if blob != new[rel]:
                    outside[name] = f"{rel} is blob {blob}, not the allowance's new blob {new[rel]}"
                differ.append(rel)
                continue
            if old_tree.get(rel) != blob:
                outside[name] = f"{rel} is blob {blob}; M'^1 has {old_tree.get(rel)}"
        return {"pass": bool(rows) and not outside, "n_files": rows, "differ": sorted(set(differ)),
                "outside_allowance": outside}
    except Exception as exc:                          # a failed check FAILS the run, never crashes it
        return {"pass": False, "error": f"{type(exc).__name__}: {exc}"}


class CBindMode(cap.RunMode):
    """The reproduction mode across the code delta, for the roles the fix does not reach."""

    def __init__(self, opts: dict, refs: list, *, writer: str, role: str):
        if opts.get("reference_free"):
            raise ec.Refused("C-BIND code delta is a reproduction: --reference-free belongs to ens_ll5d_fix.py")
        super().__init__(dict(opts, reference_free=False), refs, writer=writer, role=role)
        self.loaded = None

    def _guard(self, deploy_root, code_sha256, writer_argv, expected):
        cap.check_product_names(expected)
        if self.definition != "135":
            raise ec.Refused(f"C-BIND code delta on {self.definition}: a v1 reference exists on 135 only")
        if self.role in lf.FIX_ROLES:
            raise ec.Refused(f"C-BIND code delta: role {self.role!r} is one the fix reaches {lf.FIX_ROLES}: "
                             "ens_ll5d_fix.py --fix-validation")
        if not self.refs:
            raise ec.Refused("C-BIND code delta: no --code-reference")
        if self.klass is None:
            raise ec.Refused("C-BIND code delta needs --class: the member's release class")
        release = cap.release_products(classes=True)
        for n in sorted(set(expected) | {Path(r).name for r in self.refs}):
            if self.klass not in release.get(n, ()):
                raise ec.Refused(f"C-BIND code delta: {n} is not a {self.klass!r} product of the 135 release manifest")
        return cbind_code_guard(self.refs, deploy_root)

    def record(self) -> dict:
        rec = super().record()
        rec.update(mode=MODE, code_delta=delta_record(), mprime_1=MPRIME_1, loaded_delta=self.loaded,
                   fixval_code_sha256=fv.fixval_code_digests())
        return rec


def run_main(rest: list[str]) -> int:
    if "--" not in rest:
        print(f"usage: {USAGE}", file=sys.stderr)
        return 2
    try:
        refs, wargv, opts = cap.split_run_args(rest, extra=("--stat-reference-argv",))
        if opts.get("reference_free"):
            raise ValueError("--reference-free belongs to ens_ll5d_fix.py")
    except ValueError as exc:
        print(f"{exc}\nusage: {USAGE}", file=sys.stderr)
        return 2
    try:
        sra = opts.get("stat_reference_argv")
        ref_argv = json.loads(Path(sra).read_text()) if sra else None
        a = eb.parse_writer_argv(wargv)
        cap.require_new_out(Path(a.out))
        cap.dry_run_switch(Path(a.out))                      # before any producer import
        mode = CBindMode(opts, refs, writer=eb.WRITER, role=a.role)
        eb.preflight(wargv, mode, opts["producer_repo"])
        mods = eb.load_modules(opts["producer_repo"], pinned=mode.pinned_code())
        mode.loaded = loaded_delta(mods["_producer_root"], mods["_module_origins"]["origins"])
        if not mode.loaded["pass"]:
            raise ec.Refused(f"C-BIND code delta: loaded modules: {json.dumps(mode.loaded)[:1500]}")
        rc = eb.run(wargv, ref_argv, mods, refs, opts["producer_repo"], definition=opts["definition"], mode=mode)
        # lazy imports inside the writer: every module loaded by now, checked again
        after = loaded_delta(mods["_producer_root"], cap.module_origins(mods["_producer_dirs"], {})["origins"])
    except cap.STOP_ERRORS as exc:
        print(json.dumps({"ens_ll5d_cbind": "STOP", "refused": cap.refusal(exc)}), flush=True)
        return RC_STOP
    if not after["pass"]:
        print(json.dumps({"ens_ll5d_cbind": "STOP", "loaded_delta_after": after}), flush=True)
        return RC_STOP
    return rc


# ------------------------------------------------------------------------------------------------ cbind-check

def code_delta_meta(saved, remade) -> dict:
    """The two metas' ``code_sha256``: the same keys; a key whose basename is an allowance file saved at its M'^1
    sha256 and remade at its M' one; every other key equal. At least one allowance key (else no delta ran)."""
    saved, remade, allowed = saved or {}, remade or {}, by_base()
    rows, ok = {}, isinstance(saved, dict) and isinstance(remade, dict) and sorted(saved) == sorted(remade)
    n_delta = 0
    for key in sorted(set(saved) | set(remade)):
        s, r = saved.get(key), remade.get(key)
        base = key.rsplit(":", 1)[-1]
        if base in allowed:
            n_delta += 1
            good = s == allowed[base][1] and r == allowed[base][2]
            rows[key] = {"saved": s, "remade": r, "pass": good}
        else:
            good = s == r and s is not None
            if not good:
                rows[key] = {"saved": s, "remade": r, "pass": False}
        ok &= good
    return {"pass": bool(ok and n_delta), "keys_equal": sorted(saved) == sorted(remade), "n_delta": n_delta,
            "rows": rows}


def cbind_row(remade: Path, saved: Path, saved_sha256: str, pins_pair, relocation_verdict) -> dict:
    """C-BIND for one product across the code delta: the saved reference hashed to the manifest's sha256 first;
    every non-meta array equal bit for bit, dtype and shape included (``ensemble_common.check_rerun``; no tolerance);
    the meta strict but for PER_RUN, the A3 pins pair (``ens_capture.rerun_check``'s rules) and ``code_sha256``,
    which ``code_delta_meta`` checks instead."""
    s_sha, s_arr = ec.read_npz_hashed(saved)
    if s_sha != saved_sha256:
        raise ec.Refused(f"{Path(saved).name}: sha256 {s_sha} is not the manifest's {saved_sha256}")
    r_sha, r_arr = ec.read_npz_hashed(remade)
    r_meta, s_meta = json.loads(str(r_arr["meta"])), json.loads(str(s_arr["meta"]))
    one_sided = [f for f in ec.PER_RUN if cap._has_dotted(r_meta, f) != cap._has_dotted(s_meta, f)]
    a3 = {"per_run_symmetric": {"one_sided": one_sided, "pass": not one_sided}}
    old, new = pins_pair
    if not (cap._hex64(old) and cap._hex64(new) and old != new):
        raise ec.Refused(f"the bound pins pair is not two distinct full sha256s: {pins_pair!r}")
    got = {"saved": s_meta.pop("pins_sha256", None), "remade": r_meta.pop("pins_sha256", None)}
    a3["pins_pair"] = {**got, "relocation_verdict": relocation_verdict,
                       "pass": got["saved"] == old and got["remade"] == new and relocation_verdict == "PASS"}
    code = code_delta_meta(s_meta.pop("code_sha256", None), r_meta.pop("code_sha256", None))
    out = ec.check_rerun(dict(r_arr, meta=json.dumps(r_meta)), dict(s_arr, meta=json.dumps(s_meta)))
    out.update(product=Path(remade).name, code_delta=code, a3=a3, saved_sha256=s_sha, remade_sha256=r_sha)
    out["pass"] = bool(out["pass"] and out["meta_equal_minus_per_run"] is True and code["pass"]
                       and all(v["pass"] for v in a3.values()))
    return out


def cbind_check_dir(remade: Path, saved: Path, manifest: Path, pins_pair, relocation_verdict) -> dict:
    want = lf.read_manifest(manifest)
    names, member_set = cap.rerun_member_set(remade, want, "ll5d_*.npz")
    rows = []
    for name in names:
        m = lf.PRODUCT.fullmatch(name)
        if m is not None and m.group(2) in lf.FIX_ROLES:
            raise ec.Refused(f"{name}: a role the fix reaches {lf.FIX_ROLES}: fixval-check, never C-BIND")
        rows.append(cbind_row(Path(remade) / name, Path(saved) / name, want[name], pins_pair, relocation_verdict))
    ok = all(r["pass"] for r in rows)
    return {"schema": SCHEMA, "pass": bool(ok and rows and not member_set["missing"] and not member_set["extra"]),
            "n_checked": len(rows), "member_set": member_set, "code_delta": delta_record(), "mprime_1": MPRIME_1,
            "rows": rows}


def check_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="ens_ll5d_cbind cbind-check")
    for k in ("remade", "saved", "manifest", "out"):
        p.add_argument(f"--{k}", type=Path, required=True)
    for k in ("pins-old", "pins-new", "relocation-verdict"):
        p.add_argument(f"--{k}", required=True)
    o = p.parse_args(argv)
    if o.out.exists():
        print(f"refusing to overwrite {o.out}", file=sys.stderr)
        return 3
    try:
        res = cbind_check_dir(o.remade, o.saved, o.manifest, (o.pins_old, o.pins_new), o.relocation_verdict)
    except cap.STOP_ERRORS as exc:
        print(json.dumps({"cbind": "STOP", "refused": cap.refusal(exc)}), flush=True)
        return RC_STOP
    ec.write_json_atomic(o.out, res)
    print(json.dumps({"cbind": "PASS" if res["pass"] else "FAIL", "n_checked": res["n_checked"],
                      "member_set": res["member_set"],
                      "rows": [{"product": r["product"], "pass": r["pass"]} for r in res["rows"]]}), flush=True)
    return 0 if res["pass"] else RC_STOP


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["run"]:
        return run_main(argv[1:])
    if argv[:1] == ["cbind-check"]:
        return check_main(argv[1:])
    print(f"usage: {USAGE}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
