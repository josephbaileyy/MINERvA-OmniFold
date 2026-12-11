#!/usr/bin/env python3
"""Fix study step (iv), the T0 cells: the entry point of every new row (STEP4-T0-INTERFACE-SPEC.md §3 W1, W2; §9).

    fs4_t0_entry.py --install {B0,R} [--signal-only] -- estimator_stability_probe.py --candidate control \
        {stability,closure} -- <runner args>
    fs4_t0_entry.py --install {B0,R} -- s5e_candidate.py --candidate {B0,R} -- <s5n_pseudo args>
    fs4_t0_entry.py --audit-only <record.json> -- estimator_stability_probe.py truth-control <args>

No bound file is edited. For one invocation this module rebinds names the bound code resolves at call time:

* **W1, the install.** ``s5p_numerics`` and ``s5p_nullexp`` accept only ``--config R`` and call
  ``s5e_candidate.install(a.config)`` by attribute; ``s5e_candidate.main`` calls it by its module global. The rebound
  install installs ``--install``'s parameters: under the probe, the call must come with ``"R"``; under s5e_candidate,
  with ``--install``'s own name. It must be called exactly once before the product is written. With ``B0`` the
  product's ``meta["config"]`` still reads ``"R"`` (argparse requires it): the cell's B factor is
  ``meta["code_sha256"]["candidate"]``, which the bound install writes, never ``"config"``.
* **W2, the signal-only expectation closure** (``--signal-only``, closure mode only). ``s5n_pseudo.build_pseudo`` is
  rebound so that the call from ``s5p_nullexp.build``'s expectation branch (``ExpectationRNG`` in place) gets
  ``no_background=True``; any other call refuses. The product must then read no background events and no refinement.
* **The witnesses**, on every new product, in one block ``meta["fs4"]`` (no existing key is changed):
  the install and its call count, every refinement classifier's parameters (``s5n_pseudo.recorded_classifier``),
  ``signal_only``, and every file opened under the staged bank and detector roots (a Python audit hook on ``open``).
* **The roots** (cov2d, §2.2). The parsed ``--npz``/``--bkg`` must be the staged inputs and ``--bank``/
  ``--detector-dir`` the staged roots, all read from ``relocation.json`` (pinned below). The audit hook refuses any
  open, listing or chdir at or under an original root (``relocation.json``'s originals and the detector dump's parent)
  or under an original input or its directory (the FD-STAB queue's own lines), as named or with symlinks resolved; a
  listing by an unreadable descriptor refuses. Those strings are built here, never written here, and the list fails
  closed (each input named once, every entry absolute).
* **The staged fine ratios** (the T0 fix of 2026-12-10). A generator F null (schema s5p-fine-ratio/1) names its
  ``rho_npz`` on the cluster under an original root, so the bound ``s5p_truths.load_fine_rho`` would open an original
  (job 62963719's six failures). ``ratio-relocation.json`` (pinned below) gives, per F null, the staged copy and its
  sha256; ``s5p_truths.load_fine_rho`` is rebound to read the staged copy, whose sha256 must be the hypothesis file's
  (the bound loader checks it). The hypothesis files are unchanged; their originals are read from them, never written
  here. The staged ratio root is the third of ``opened_roots``, and every file opened under it is recorded.
* **The truth control** runs under ``--audit-only``: the same hook, no rebinding, and a record of what it opened.

The audit hook sees what Python opens (``open``, ``os.open``, ``np.load``); a file a C library opens itself is not
seen. The bank and detector universes are read by numpy.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import sys
from pathlib import Path

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))

SCHEMA = "fs4-t0-product/1"
INSTALLS = ("B0", "R")
PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024"
RELOCATION = f"{PKG}/ensemble-20261207/ll5d-package/newpins-20261208/relocation.json"
RELOCATION_SHA256 = "b66bc9c208d0be22cb4b8b96067d83ffad450ad4fecd31659b56f19aab23435e"
FDSTAB_QUEUE = f"{PKG}/fd/receipts-stab-a1r/connect/queue.tsv"
FDSTAB_QUEUE_SHA256 = "d391858c1f5f2655f9fbc9d38beff29d9a4ae830ea7b3cf9365a2d2f4958bfeb"
STAGED_INPUTS = {"npz": "inputs/of_inputs_5d.npz", "bkg": "inputs/bkg_dump.npz"}  # under relocation's stage_root
RATIO_RELOCATION = f"{PKG}/ensemble-20261207/fix-study-20261209/step4/t0-fix/ratio-relocation.json"
RATIO_RELOCATION_SHA256 = "827679e265e38c70d75ee2a6e2bfcca6f833225000a90f59cbd9aadbcf155212"
PROBE, S5E = "estimator_stability_probe.py", "s5e_candidate.py"
PATH_EVENTS = {"open": 0, "os.scandir": 0, "os.listdir": 0, "glob.glob": 0, "os.chdir": 0}  # event: path arg index


class Refusal(Exception):
    pass


def sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _pinned(repo: Path, rel: str, sha: str) -> Path:
    p = repo / rel
    got = sha256_path(p)
    if got != sha:
        raise Refusal(f"{rel} is {got}, pinned {sha}")
    return p


def forbidden(rel: dict, queue_text: str) -> list[str]:
    """The original paths no row may touch: relocation's two original roots and the detector dump's parent, and each
    original input the FD-STAB queue names with its parent directory. Fails closed: each input must be named, by
    exactly one absolute path, and every entry must be an absolute path below the filesystem root."""
    out = [rel["bank"][0], rel["detector_dir"][0], os.path.dirname(rel["detector_dir"][0].rstrip("/"))]
    for opt in ("--npz", "--bkg"):
        vals = set()
        for line in queue_text.splitlines():
            cols = line.split("\t")
            if opt in cols:
                vals.add(cols[cols.index(opt) + 1])
        if len(vals) != 1:
            raise Refusal(f"the FD-STAB queue names {len(vals)} original {opt} paths, not 1")
        v = vals.pop()
        out += [v, os.path.dirname(v.rstrip("/"))]
    out = sorted({f.rstrip("/") for f in out})
    bad = [f for f in out if not os.path.isabs(f) or os.path.normpath(f) != f or f.count("/") < 2]
    if bad:
        raise Refusal(f"a forbidden root is not an absolute path below /: {bad}")
    return out


def staged_ratios(repo: Path, forbid: list[str]) -> tuple[str, dict]:
    """(the staged ratio root, {original rho_npz path: (staged path, sha256)}) from ratio-relocation.json. Fails
    closed: each hypothesis file at its pin and of the fine schema, the staged copy's basename and sha256 its rho_npz's,
    every staged path under the root, and the root under no original root."""
    return ratio_map(json.loads(_pinned(repo, RATIO_RELOCATION, RATIO_RELOCATION_SHA256).read_text()), repo, forbid)


def ratio_map(doc: dict, repo: Path, forbid: list[str]) -> tuple[str, dict]:
    """staged_ratios on a ratio-relocation document (fs4-ratio-relocation/1)."""
    root = doc["stage_root"].rstrip("/")
    if not os.path.isabs(root) or os.path.normpath(root) != root or touches(root, forbid):
        raise Refusal(f"the staged ratio root {root} is not an absolute path outside every original root")
    out = {}
    for f in doc["files"]:
        hyp = json.loads(_pinned(repo, f["hypothesis"], f["hypothesis_sha256"]).read_text())
        rho = hyp.get("rho_npz") or {}
        if hyp.get("schema") != "s5p-fine-ratio/1" or not rho.get("path"):
            raise Refusal(f"{f['hypothesis']} is not a fine ratio with a rho_npz")
        staged = os.path.normpath(f["staged"])
        if (os.path.dirname(staged) != root or os.path.basename(staged) != os.path.basename(rho["path"])
                or f["sha256"] != rho["sha256"] or touches(staged, forbid)):
            raise Refusal(f"{f['hypothesis']}: its staged rho_npz is not {root}/<its basename> at its sha256")
        if rho["path"] in out:
            raise Refusal(f"{f['hypothesis']}: a second entry for one rho_npz")
        out[rho["path"]] = (staged, f["sha256"])
    return root, out


def roots(repo: Path) -> dict:
    """The staged paths a row must name and the original paths no row may touch, from the bound records."""
    rel = json.loads(_pinned(repo, RELOCATION, RELOCATION_SHA256).read_text())
    stage = rel["stage_root"].rstrip("/")
    forbid = forbidden(rel, _pinned(repo, FDSTAB_QUEUE, FDSTAB_QUEUE_SHA256).read_text())
    ratio_root, ratios = staged_ratios(repo, forbid)
    return {"npz": f"{stage}/{STAGED_INPUTS['npz']}", "bkg": f"{stage}/{STAGED_INPUTS['bkg']}",
            "bank": rel["bank"][1].rstrip("/"), "detector_dir": rel["detector_dir"][1].rstrip("/"),
            "ratios_root": ratio_root, "ratios": ratios, "forbid": forbid}


def opened_roots(staged: dict) -> dict:
    """The roots under which every opened file is recorded (meta["fs4"]["opened_roots"])."""
    return {"bank": staged["bank"], "detector_dir": staged["detector_dir"], "ratios": staged["ratios_root"]}


def under(path: str, root: str) -> bool:
    return path == root or path.startswith(root + "/")


def fd_path(fd: int) -> str | None:
    """The path an open descriptor names (Linux /proc, or macOS F_GETPATH); None if it cannot be read."""
    try:
        return os.readlink(f"/proc/self/fd/{fd}")
    except OSError:
        pass
    try:
        import fcntl
        return os.fsdecode(fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).rstrip(b"\0"))
    except (ImportError, AttributeError, OSError):
        return None


def _abs(arg, event: str) -> str | None:
    """The absolute path an audited call names; None when there is none to check. A listing or chdir by a descriptor
    that cannot be resolved refuses (fail closed); an ``open`` of a descriptor re-wraps a file already opened by name."""
    if arg is None and event != "open":
        return os.getcwd()  # os.listdir() / os.scandir() with no argument list the working directory
    if isinstance(arg, int):
        if event == "open":
            return None
        p = fd_path(arg)
        if p is None:
            raise PermissionError(f"fs4: {event} of descriptor {arg}, whose path cannot be read, is refused")
        return os.path.normpath(p)
    try:
        p = os.fsdecode(os.fspath(arg))
    except TypeError:
        return None
    return os.path.normpath(p if os.path.isabs(p) else os.path.join(os.getcwd(), p))


def touches(p: str, forbid: list[str]) -> bool:
    """Whether a path, as named or with its symlinks resolved, is at or under a forbidden root (also resolved)."""
    names = {p, os.path.realpath(p)}
    return any(under(n, f) or under(n, os.path.realpath(f)) for n in names for f in forbid)


def audit_hook(staged: dict, st: dict):
    """The audit hook: refuses any open, listing or chdir at or under an original root, and records into st["opened"]
    every file opened under the staged bank, detector and ratio roots. It acts while st["live"] holds (default true):
    the entry clears it when its runner returns, since an audit hook cannot be removed and a test process outlives it."""
    recorded = [staged["bank"], staged["detector_dir"]] + ([staged["ratios_root"]] if staged.get("ratios_root") else [])

    def hook(event, args):
        if event not in PATH_EVENTS or not args or not st.get("live", True):
            return
        try:
            p = _abs(args[PATH_EVENTS[event]], event)
        except PermissionError:
            st["forbidden"].append([event, repr(args[PATH_EVENTS[event]])])
            raise
        if p is None:
            return
        if touches(p, staged["forbid"]):
            st["forbidden"].append([event, p])
            raise PermissionError(f"fs4: {event} of an original path is refused")
        if event == "open" and any(under(p, r) for r in recorded):
            st["opened"].add(p)
    return hook


def signal_only_problems(builds: int, meta: dict) -> list[str]:
    """Why a signal-only closure's product may not be written: each failed condition, by name."""
    exp, ref = meta.get("experiment", {}), meta.get("refinement", {})
    out = []
    if builds != 1:
        out.append(f"built {builds} times, not once")
    if exp.get("pseudo_background_events") != 0.0:
        out.append("background events are not 0")
    if ref.get("ran") is not False:
        out.append("the refinement ran")
    if ref.get("n_template_rows") != 0:
        out.append("the refinement has template rows")
    return out


def audit_only(argv: list[str], repo: Path) -> int:
    """``--audit-only <record.json> -- estimator_stability_probe.py truth-control <args>``: the bound truth control
    (ADDENDUM-A1 §2) under the same audit hook as the rows, with no rebinding. The record lists every file it opened
    under the staged roots, and any refused access; a refused access exits 2."""
    if len(argv) < 5 or argv[2] != "--" or argv[3] != PROBE or argv[4] != "truth-control":
        raise Refusal("usage: fs4_t0_entry.py --audit-only <record.json> -- estimator_stability_probe.py truth-control ...")
    record, rest = Path(argv[1]), argv[4:]
    staged = roots(repo)
    st = {"opened": set(), "forbidden": []}
    here = sha256_path(Path(__file__).resolve())
    sys.addaudithook(audit_hook(staged, st))  # cannot be removed; one truth control per process
    rc = "raised"
    try:
        import estimator_stability_probe
        rc = estimator_stability_probe.main(rest)
    finally:
        st["live"] = False
        record.write_text(json.dumps({
            "schema": "fs4-t0-audit/1", "entry": "probe-truth-control", "rc": rc, "opened": sorted(st["opened"]),
            "forbidden": st["forbidden"], "opened_roots": opened_roots(staged),
            "code_sha256": {"fs4_t0_entry.py": here, "relocation.json": RELOCATION_SHA256,
                            "ratio-relocation.json": RATIO_RELOCATION_SHA256}}, indent=1) + "\n")
    return 2 if st["forbidden"] else rc


def parse(argv: list[str]) -> tuple[str, bool, str, list[str]]:
    """(install, signal_only, entry, entry argv) or Refusal."""
    if len(argv) < 4 or argv[0] != "--install" or argv[1] not in INSTALLS:
        raise Refusal("usage: fs4_t0_entry.py --install {B0,R} [--signal-only] -- <entry> <args>")
    install, i = argv[1], 2
    signal_only = argv[i:i + 1] == ["--signal-only"]
    i += signal_only
    if argv[i:i + 1] != ["--"] or len(argv) < i + 2:
        raise Refusal("the entry follows a bare --")
    entry, rest = argv[i + 1], argv[i + 2:]
    if entry == PROBE:
        if len(rest) < 4 or rest[0] != "--candidate" or rest[1] != "control" or rest[2] not in ("stability", "closure") \
                or rest[3] != "--":
            raise Refusal("the probe entry is --candidate control {stability,closure} -- <args>")
        if signal_only and rest[2] != "closure":
            raise Refusal("--signal-only is a closure")
    elif entry == S5E:
        if len(rest) < 3 or rest[0] != "--candidate" or rest[1] != install or rest[2] != "--":
            raise Refusal(f"the s5e entry is --candidate {install} -- <args> (the candidate is --install's)")
        if signal_only:
            raise Refusal("--signal-only is a probe closure, not an s5e row")
    else:
        raise Refusal(f"unknown entry {entry!r}")
    return install, signal_only, entry, rest


def entry_kind(entry: str, rest: list[str]) -> str:
    return f"probe-{rest[2]}" if entry == PROBE else "s5e-candidate"


def check_namespace(ns, staged: dict, closure: bool) -> str | None:
    """The decision on the runner's own parse (last value wins, abbreviations resolved)."""
    for key in ("npz", "bkg"):
        if str(getattr(ns, key)) != staged[key]:
            return f"--{key} must be the staged input {staged[key]}"
    for key, opt in (("bank", "--bank"), ("detector_dir", "--detector-dir")):
        v = getattr(ns, key, None)
        if closure and v is None:
            return f"a closure names {opt}"
        if v is not None and str(v).rstrip("/") != staged[key]:
            return f"{opt} must be the staged root {staged[key]}"
    if getattr(ns, "data", False) or getattr(ns, "no_background", False):
        return "a T0 row is a pseudo-experiment with its background: no --data, no --no-background"
    return None


def jsonable(x):
    return json.loads(json.dumps(x, default=str, sort_keys=True))


def run(argv: list[str], repo: Path) -> int:
    install, signal_only, entry, rest = parse(argv)
    staged = roots(repo)
    closure = entry == PROBE and rest[2] == "closure"
    import s5e_candidate
    import s5n_pseudo
    import s5p_truths
    here = sha256_path(Path(__file__).resolve())
    st = {"install_calls": 0, "builds": 0, "parsed": 0, "writes": 0, "opened": set(), "forbidden": [], "fits": []}

    hook = audit_hook(staged, st)

    orig_install = s5e_candidate.install
    expected_arg = "R" if entry == PROBE else install

    def rebound_install(candidate):
        st["install_calls"] += 1
        if candidate != expected_arg:
            raise RuntimeError(f"fs4: install called with {candidate!r}, expected {expected_arg!r}")
        if st["install_calls"] != 1:
            raise RuntimeError("fs4: install called more than once")
        return orig_install(install)

    orig_rc = s5n_pseudo.recorded_classifier

    @contextlib.contextmanager
    def recorded_classifier(u2d, record):
        start = len(record)
        with orig_rc(u2d, record):
            yield
        st["fits"].extend(jsonable(p) for p in record[start:])

    orig_build = s5n_pseudo.build_pseudo

    def build_pseudo(*args, **kw):
        if signal_only:
            import s5p_nullexp
            if s5n_pseudo.np.random.default_rng is not s5p_nullexp.ExpectationRNG:
                raise RuntimeError("fs4: the signal-only closure is the expectation branch only")
            if "no_background" in kw or len(args) > 7:
                raise RuntimeError("fs4: build_pseudo was called with its own no_background")
            st["builds"] += 1
            return orig_build(*args, **kw, no_background=True)
        return orig_build(*args, **kw)

    orig_write = s5n_pseudo.write_product

    def write_product(out, arrays, meta):
        why = None
        if st["install_calls"] != 1:
            why = f"install ran {st['install_calls']} times, not once"
        elif st["parsed"] < 1:
            why = "the runner's arguments were never checked"
        elif st["forbidden"]:
            why = f"an original path was touched: {st['forbidden']}"
        elif "fs4" in meta:
            why = "the product already carries an fs4 block"
        elif signal_only and signal_only_problems(st["builds"], meta):
            why = ("the signal-only closure must build once with no background events and no refinement: "
                   + "; ".join(signal_only_problems(st["builds"], meta)))
        if why:
            raise RuntimeError(f"fs4: refusing to write: {why}")
        block = {"schema": SCHEMA, "install": install, "install_calls": st["install_calls"],
                 "refine_fits": list(st["fits"]), "signal_only": signal_only, "opened": sorted(st["opened"]),
                 "opened_roots": opened_roots(staged),
                 "entry": entry_kind(entry, rest),
                 "code_sha256": {"fs4_t0_entry.py": here, "relocation.json": RELOCATION_SHA256,
                                 "ratio-relocation.json": RATIO_RELOCATION_SHA256}}
        st["fits"].clear()
        st["writes"] += 1
        return orig_write(out, arrays, {**meta, "fs4": block})

    orig_load_rho = s5p_truths.load_fine_rho

    def load_fine_rho(ratio):
        """The fine ratio's staged copy: the bound loader on it, with the hypothesis file's own sha256."""
        rho = ratio.get("rho_npz") or {}
        if rho.get("path") not in staged["ratios"]:
            raise RuntimeError(f"fs4: the fine ratio {os.path.basename(str(rho.get('path')))} has no staged copy")
        path, sha = staged["ratios"][rho["path"]]
        if rho.get("sha256") != sha:
            raise RuntimeError(f"fs4: the staged {os.path.basename(path)} is pinned {sha}, the hypothesis file says "
                               f"{rho.get('sha256')}")
        return orig_load_rho({**ratio, "rho_npz": {"path": path, "sha256": sha}})

    orig_parse = argparse.ArgumentParser.parse_args

    def parse_args(self, args=None, namespace=None):
        ns = orig_parse(self, args, namespace)
        if hasattr(ns, "npz"):
            why = check_namespace(ns, staged, closure)
            if why:
                print(f"refusing: {why}", file=sys.stderr)
                raise SystemExit(2)
            st["parsed"] += 1
        return ns

    sys.addaudithook(hook)  # cannot be removed; one row per process
    names = [(s5e_candidate, "install", rebound_install), (s5n_pseudo, "recorded_classifier", recorded_classifier),
             (s5n_pseudo, "build_pseudo", build_pseudo), (s5n_pseudo, "write_product", write_product),
             (argparse.ArgumentParser, "parse_args", parse_args), (s5p_truths, "load_fine_rho", load_fine_rho)]
    saved = [(m, k, getattr(m, k)) for m, k, _ in names]
    for m, k, v in names:
        setattr(m, k, v)
    try:
        if entry == PROBE:
            import estimator_stability_probe
            rc = estimator_stability_probe.main(rest)
        else:
            rc = s5e_candidate.main(rest)
    finally:
        st["live"] = False
        for m, k, v in saved:
            setattr(m, k, v)
    if rc == 0 and st["writes"] != 1:
        print(f"fs4: a T0 row writes one product; this one wrote {st['writes']}", file=sys.stderr)
        return 5
    return rc


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        if argv[:1] == ["--audit-only"]:
            return audit_only(argv, _ND.parent)
        return run(argv, _ND.parent)
    except Refusal as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
