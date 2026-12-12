#!/usr/bin/env python3
"""ENSEMBLE (B), ``ll5d_b``: C-BIND across the KNOWN_ISSUES 113 fix (the director's option A, 2026-12-12). The
(role, item)s the fix does not reach (``fix_reaches``: every role but toy and stat, and every control item but
setA_b1) rerun at M' and must reproduce their v1 products BIT
FOR BIT, although three producer files changed between M'^1 and M'. ``ens_ll5d_b.py``, ``ens_capture.py`` and
``ens_ll5d_fix.py`` are imported and never edited.

The allowance is ``CODE_DELTA``: exactly three (path, M'^1 blob, M' blob) triples, each blob named by its sha256
(what a product's meta records) and its git blob id (what a blob-less producer clone can compare without reading a
blob: ``git ls-tree`` at M'^1, never ``git show``). Nothing else may differ.

Subcommands:

* ``run --definition 135 --producer-repo M' --class C --code-reference F... [--stat-reference-argv F] -- unfold
  <ll5d_b's argv>``: ``ens_ll5d_b.run`` unchanged, with ``CBindMode``. Before any producer import: DEF 135, the
  writer argv's --role the mode's and none of its --items, nor any expected product, one the fix reaches; every
  expected product and every reference a ``C`` product
  of the pinned 135 release manifest, each reference the release's bytes, then ``cbind_code_guard``: the deploy is
  M' (``MPRIME``) checked out clean; its three files are the M' blobs and were the M'^1 blobs at M'^1, by tree; every
  digest a reference records is the deploy's except the allowance's basenames, which must be the M'^1 sha256 (aliases
  agree). After the producer import and again after the writer: ``loaded_delta`` (every loaded producer module, no
  symlink, is M'^1's blob at its path, except the three paths; so fd_xcov, which #2116 also changed, may not load).
  The run record says mode ``cbind-code-delta``; the post-writer verdict is written beside the done marker
  (``<stem>.cbind-after.json``). A SystemExit from a producer import is a STOP.
* ``cbind-check --remade DIR --saved DIR --manifest TSV --out JSON --pins-old SHA --pins-new SHA
  --relocation-verdict V``: rerun-check's flags. Each manifest row is the release's own (name, sha256) of a cbind
  role; ``run_evidence`` requires in DIR passing cbind runs (done chain, mode, DEF 135, allowance, M', M'^1, passing
  loaded_delta before and after) that recorded each product's sha256, of its release class. For every remade product
  the manifest names (and no other): ``cbind_row``. Writes ``ensemble-cbind/1``; rc 0 PASS, 9 otherwise, 3 when --out
  exists. ``run`` alone never certifies a product: the C-BIND verdict is cbind-check's.

MEASURES, when run: the writer's products, side files and run record, or the cbind-check record. CANNOT AUTHORIZE:
any job, any change to ``ll5d_b`` or to a reported number.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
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
#: M': the producer commit the deploy must be checked out at, clean (read 1, BLOCKER 1: the full M'^1 -> M' diff also
#: changes nd-unfolding/fd_xcov.py, which no cbind role may load, and adds a test; ``loaded_delta`` refuses either)
MPRIME = "a4fde1d9cae498d39161dd0478de95258db36c69"
AFTER_SCHEMA = "ensemble-cbind-after/1"
#: ll5d_b.product_name: ll5d_<truth>_<role>_<item>.npz, any role
PRODUCT = re.compile(r"ll5d_([a-z0-9]+)_([a-z]+)_([A-Za-z0-9_]+)\.npz")
#: the items of each role the fix reaches (ens-build's read r2, BLOCKER 1; ll5d-repin-fixed-20261212/split_sets.py's
#: ``affected`` and PLAN.md's table): toy and stat on every item (None), control only on setA_b1. The other controls
#: (MaRES_0, Flux_0, GEANT_Pion_0) take route cbind. Its roles are ens_ll5d_fix's FIX_ROLES, exactly
FIX_ITEMS = {"toy": None, "stat": None, "control": frozenset({"setA_b1"})}
if set(FIX_ITEMS) != set(lf.FIX_ROLES):
    raise ImportError(f"FIX_ITEMS {sorted(FIX_ITEMS)} is not ens_ll5d_fix.FIX_ROLES {lf.FIX_ROLES}")


def fix_reaches(role, item) -> bool:
    """True iff the KNOWN_ISSUES 113 fix reaches the member (role, item): its product goes to fixval, never cbind."""
    if role not in FIX_ITEMS:
        return False
    items = FIX_ITEMS[role]
    return items is None or item in items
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
    """The deploy is M', clean: HEAD is ``MPRIME``, whose first parent is ``MPRIME_1``, with no tracked file changed
    in the index or the worktree (``git status``, no blob read). Its three files: each the one tracked file of its
    basename, at its path, a regular file (never a symlink), its bytes the M' blob (sha256 and git blob id); M'^1's
    tree names the M'^1 blob there. Refuses otherwise."""
    root = Path(root)
    head = _git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    if head != MPRIME:
        raise ec.Refused(f"code delta: the deploy's HEAD {head} is not M' {MPRIME}")
    parent = _git(root, "rev-parse", "--verify", f"{MPRIME}^1").decode().strip()
    if parent != MPRIME_1:
        raise ec.Refused(f"code delta: M'^1 is {parent}, not {MPRIME_1}")
    dirty = _git(root, "status", "--porcelain=v1", "--untracked-files=no", "--no-renames").decode().strip()
    if dirty:
        raise ec.Refused(f"code delta: the deploy has uncommitted changes to tracked files: {dirty[:500]}")
    # git status trusts an assume-unchanged entry (delta read, MAJOR): none may exist, and the three allowance files
    # must be materialized (tag H, not skip-worktree S)
    tags = {}
    for line in _git(root, "ls-files", "-v", "-z").decode().split("\0"):
        if line:
            tags[line[2:]] = line[0]
    hidden = sorted(rel for rel, tag in tags.items() if tag.islower())
    if hidden:
        raise ec.Refused(f"code delta: the deploy marks {hidden[:5]} assume-unchanged: git status cannot vouch for them")
    unmade = sorted(t[0] for t in CODE_DELTA if tags.get(t[0]) != "H")
    if unmade:
        raise ec.Refused(f"code delta: the allowance files {unmade} are not checked out (git ls-files -v)")
    old_tree, tracked, names = mprime_1_tree(root), cap._tracked_blobs(root), cap._tracked_by_basename(root)
    for path, old_sha, new_sha, old_blob, new_blob in CODE_DELTA:
        if old_tree.get(path) != old_blob:
            raise ec.Refused(f"code delta: M'^1 {MPRIME_1[:12]} has {path} at blob {old_tree.get(path)}, not the "
                             f"allowance's old blob {old_blob}")
        if names.get(Path(path).name) != [path]:
            raise ec.Refused(f"code delta: the deploy tracks {names.get(Path(path).name)} named {Path(path).name}, "
                             f"not exactly {path}")
        if tracked.get(path) != new_blob:
            raise ec.Refused(f"code delta: the deploy tracks {path} at blob {tracked.get(path)}, not the allowance's "
                             f"new blob {new_blob}")
        if (root / path).is_symlink() or not (root / path).is_file():
            raise ec.Refused(f"code delta: the deploy's {path} is not a regular file")
        raw = (root / path).read_bytes()
        if cap._git_blob(raw) != new_blob or hashlib.sha256(raw).hexdigest() != new_sha:
            raise ec.Refused(f"code delta: the deploy's {path} bytes are not the allowance's new blob {new_sha}")
    return {"pass": True, "mprime": MPRIME, "mprime_1": MPRIME_1, "files": delta_record()}


def check_aliases(record, what: str) -> None:
    """A code record's keys that name a .py file (``x.py`` or ``prefix:x.py``) each hold a full sha256, and the keys
    that name one basename agree (read 1, MAJOR 4: an alias with another value would otherwise go unchecked)."""
    if not isinstance(record, dict):
        raise ec.Refused(f"{what} is not a mapping")
    seen = {}
    for key, value in record.items():
        base = str(key).rsplit(":", 1)[-1]
        if not base.endswith(".py"):
            continue
        if not (isinstance(value, str) and cap._HEX64.fullmatch(value)):
            raise ec.Refused(f"{what}: {key} is not a sha256 ({str(value)[:80]!r})")
        if seen.setdefault(base, value) != value:
            raise ec.Refused(f"{what}: the keys naming {base} disagree")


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
        check_aliases(record, f"{Path(ref).name}'s code_sha256")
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
            if os.path.islink(f) or p.name != Path(f).name:
                outside[name] = f"{f} is a symlink"
                continue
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
        wa = eb.parse_writer_argv(writer_argv)
        reached = sorted({f"{self.role}/{it}" for it in wa.item_list if fix_reaches(self.role, it)}
                         | {n for n in expected if (m := PRODUCT.fullmatch(Path(n).name)) is None
                            or fix_reaches(m.group(2), m.group(3))})
        if reached:
            raise ec.Refused(f"C-BIND code delta: {reached} is one the fix reaches {FIX_ITEMS}: "
                             "ens_ll5d_fix.py --fix-validation")
        if not self.refs:
            raise ec.Refused("C-BIND code delta: no --code-reference")
        if self.klass is None:
            raise ec.Refused("C-BIND code delta needs --class: the member's release class")
        if wa.role != self.role:
            raise ec.Refused(f"C-BIND code delta: the writer's --role is not the mode's {self.role!r}")
        release, digests = cap.release_products(classes=True), cap.release_products()
        for n in sorted(set(expected) | {Path(r).name for r in self.refs}):
            if self.klass not in release.get(n, ()):
                raise ec.Refused(f"C-BIND code delta: {n} is not a {self.klass!r} product of the 135 release manifest")
        for r in self.refs:
            if ec.sha256_file(r) != digests[Path(r).name]:
                raise ec.Refused(f"C-BIND code delta: the code reference {r} is not the release's bytes")
        return cbind_code_guard(self.refs, deploy_root)

    def record(self) -> dict:
        rec = super().record()
        rec.update(mode=MODE, code_delta=delta_record(), mprime=MPRIME, mprime_1=MPRIME_1, loaded_delta=self.loaded,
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
        # lazy imports inside the writer: every module loaded by now, checked again; the verdict is written beside
        # each done marker, and cbind-check requires a passing one (read 1, MAJOR 6: the marker is written first)
        after = loaded_delta(mods["_producer_root"], cap.module_origins(mods["_producer_dirs"], {})["origins"])
        write_after(Path(a.out), after)
    except cap.STOP_ERRORS as exc:
        print(json.dumps({"ens_ll5d_cbind": "STOP", "refused": cap.refusal(exc)}), flush=True)
        return RC_STOP
    except SystemExit as exc:                  # a producer module's import or the writer exiting (read 1, MAJOR 8)
        print(json.dumps({"ens_ll5d_cbind": "STOP", "refused": f"SystemExit({exc.code!r})"}), flush=True)
        return RC_STOP
    if not after["pass"]:
        print(json.dumps({"ens_ll5d_cbind": "STOP", "loaded_delta_after": after}), flush=True)
        return RC_STOP
    return rc


def after_path(done: Path) -> Path:
    return done.with_name(done.name[:-len(".done")] + ".cbind-after.json")


def write_after(out: Path, after: dict) -> None:
    """Beside this process's done marker (ens_ll5d_b.run names it ``RUN-<truth>-<role>-<job>-<pid>``; delta read,
    MAJOR: never another invocation's) in the run's out directory: its sha256 and the post-writer loaded_delta."""
    for done in sorted(out.glob(f"RUN-*-{os.getpid()}.done")):
        ec.write_json_atomic(after_path(done), {"schema": AFTER_SCHEMA, "done": done.name,
                                                "done_sha256": ec.sha256_file(done), "pass": bool(after["pass"]),
                                                "loaded_delta_after": after})


# ------------------------------------------------------------------------------------------------ cbind-check

def code_delta_meta(saved, remade) -> dict:
    """The two metas' ``code_sha256``: the same keys; a key whose basename is an allowance file saved at its M'^1
    sha256 and remade at its M' one; every other key equal. At least one allowance key (else no delta ran)."""
    saved, remade, allowed = saved or {}, remade or {}, by_base()
    rows, ok = {}, isinstance(saved, dict) and isinstance(remade, dict) and sorted(saved) == sorted(remade)
    for side, rec in (("saved", saved), ("remade", remade)):
        try:
            check_aliases(rec, f"the {side} code_sha256")
        except ec.Refused as exc:
            rows[f"<{side} aliases>"] = {"pass": False, "why": str(exc)}
            ok = False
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
    if Path(remade).name != Path(saved).name:      # the product is the saved name on both sides (delta read 3, MAJOR)
        raise ec.Refused(f"{Path(remade).name}: the remade product is not the saved {Path(saved).name}")
    s_sha, s_arr = ec.read_npz_hashed(saved)
    if s_sha != saved_sha256:
        raise ec.Refused(f"{Path(saved).name}: sha256 {s_sha} is not the manifest's {saved_sha256}")
    r_sha, r_arr = ec.read_npz_hashed(remade)
    r_meta, s_meta = json.loads(str(r_arr["meta"])), json.loads(str(s_arr["meta"]))
    m = PRODUCT.fullmatch(Path(saved).name)
    if m is None or s_meta.get("role") != m.group(2) or fix_reaches(m.group(2), m.group(3)):
        raise ec.Refused(f"{Path(saved).name}: its meta's role {s_meta.get('role')!r} is not a cbind role named by "
                         f"its file name")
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


def run_evidence(remade: Path) -> tuple[dict, list]:
    """The cbind runs that made the remade directory's products (read 1, BLOCKER 3): every ``RUN-*.done`` a PASS
    done chain whose record is a cbind run (mode, DEF 135, a cbind role, this allowance, M' and M'^1, a passing
    pre-writer loaded_delta) with a passing post-writer record beside it. Returns ({product: (sha256, class)},
    [one summary per run]). Refuses on any failure, or when there is no run."""
    products, runs = {}, []
    dones = sorted(Path(remade).glob("RUN-*.done"))
    if not dones:
        raise ec.Refused(f"{remade}: no cbind run's done marker (RUN-*.done)")
    for done in dones:
        dsha = ec.sha256_file(done)
        marker, run = ec.done_chain(done, dsha, cap.SCHEMA_DONE)
        want = {"mode": MODE, "definition": "135", "code_delta": delta_record(), "mprime": MPRIME,
                "mprime_1": MPRIME_1}
        bad = sorted(k for k, v in want.items() if run.get(k) != v)
        if bad or not (run.get("loaded_delta") or {}).get("pass") \
                or (run.get("code_guard") or {}).get("mode") != MODE:
            raise ec.Refused(f"{done.name}: not a passing cbind run ({bad or 'role, loaded_delta or code guard'})")
        ap = after_path(done)
        after = json.loads(ap.read_text()) if ap.is_file() else {}
        if after.get("schema") != AFTER_SCHEMA or after.get("done_sha256") != dsha or after.get("pass") is not True \
                or (after.get("loaded_delta_after") or {}).get("pass") is not True:
            raise ec.Refused(f"{done.name}: no passing post-writer record {ap.name}")
        # the products this run's own writer argv names (delta read, BLOCKER: a run credited with another's product)
        try:
            a = eb.parse_writer_argv(run.get("writer_argv") or [])
        except (SystemExit, ec.Refused, TypeError):
            raise ec.Refused(f"{done.name}: its run record has no ll5d_b writer argv") from None
        if a.role != run.get("role") or any(fix_reaches(a.role, it) for it in a.item_list):
            raise ec.Refused(f"{done.name}: not a passing cbind run (its writer's role and items: one the fix reaches)")
        named = {f"ll5d_{a.truth}_{a.role}_{it}.npz" for it in a.item_list}
        for rec in run.get("side_files") or ():
            prod = rec.get("product")
            if prod not in named or marker["products"].get(prod) != rec.get("product_sha256"):
                raise ec.Refused(f"{done.name}: {prod} is not a product its writer argv names, at its marker's digest")
            if prod in products:
                raise ec.Refused(f"{prod}: made by two runs in {remade}")
            products[prod] = (rec.get("product_sha256"), run.get("class"))
        runs.append({"done": done.name, "done_sha256": dsha, "class": run.get("class"), "role": run.get("role")})
    return products, runs


def cbind_check_dir(remade: Path, saved: Path, manifest: Path, pins_pair, relocation_verdict) -> dict:
    """``cbind_row`` for every remade product the manifest names, each manifest row the pinned 135 release's own
    (name and sha256) and each product made by a passing cbind run of its release class (``run_evidence``)."""
    want = lf.read_manifest(manifest)
    release, classes = cap.release_products(), cap.release_products(classes=True)
    for name, sha in sorted(want.items()):
        if release.get(name) != sha:
            raise ec.Refused(f"{name}: not the pinned 135 release manifest's product at {sha}")
        m = PRODUCT.fullmatch(name)
        if m is None or fix_reaches(m.group(2), m.group(3)):
            raise ec.Refused(f"{name}: not a cbind role's product (the fix reaches it {FIX_ITEMS}: fixval-check)")
    names, member_set = cap.rerun_member_set(remade, want, "ll5d_*.npz")
    made, runs = run_evidence(remade) if names else ({}, [])
    rows = []
    for name in names:
        row = cbind_row(Path(remade) / name, Path(saved) / name, want[name], pins_pair, relocation_verdict)
        sha, klass = made.get(name, (None, None))
        row["run"] = {"recorded_sha256": sha, "class": klass,
                      "pass": sha == row["remade_sha256"] and klass in classes.get(name, ())}
        row["pass"] = bool(row["pass"] and row["run"]["pass"])
        rows.append(row)
    ok = all(r["pass"] for r in rows)
    return {"schema": SCHEMA, "pass": bool(ok and rows and not member_set["missing"] and not member_set["extra"]),
            "n_checked": len(rows), "member_set": member_set, "code_delta": delta_record(), "mprime": MPRIME,
            "mprime_1": MPRIME_1, "runs": runs, "rows": rows}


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
