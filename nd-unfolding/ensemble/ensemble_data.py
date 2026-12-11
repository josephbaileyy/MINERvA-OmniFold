#!/usr/bin/env python3
"""Reproduce one frozen data unfolding and capture its ensemble side files."""
from __future__ import annotations

import argparse
import contextlib
import csv
import importlib
import io
import json
import os
import re
import resource
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import BadZipFile

import numpy as np


def find_repo():
    here = Path(__file__).resolve()
    for root in here.parents:
        if (root / "nd-unfolding/ensemble/ensemble_common.py").is_file():
            return root
    raise ImportError("ensemble_data.py must sit at nd-unfolding/ensemble/ in the repository")


REPO = find_repo()
ND = REPO / "nd-unfolding"
for directory in (ND / "ensemble", ND / "evw5d", ND, REPO / "2d-unfolding"):
    sys.path.insert(0, str(directory))

_previous_bytecode = sys.dont_write_bytecode
sys.dont_write_bytecode = True
try:
    import ensemble_common as common
    import evw5d as evw
finally:
    sys.dont_write_bytecode = _previous_bytecode

WRITERS = ("s5p_numerics", "s5p_universe")
SCHEMA = "ensemble-data/1"
TABLE_SCHEMA = "ensemble-kinematics/1"
# The truth definition is a parameter (declaration §0.1). The reproduction mode defaults to 135, the definition of
# every saved reference; the reference-free mode requires it explicitly.
DEFAULT_DEFINITION = "135"
MODES = ("reproduction", "reference-free")
DONE = "ensemble_data.done"
RC_FAIL, RC_STOP = 3, 8

# The paths recorded by the data branches of each producer (numerics:203-213,
# universe:228-237). Each supplied mapping is from the saved spelling to the rerun spelling.
RELOCATION = {"s5p_numerics": (), "s5p_universe": ("bank", "flux_universe_file")}
INPUT_DIGESTS = ("input_npz_sha256", "bkg_dump_sha256")
COLUMNS = ("entry", *evw.TRUTH_COLS, "fine_index", "reco_partner", "w_prior")
REQUIRED_PRODUCT = {"meta", "shape", "xsec_flat"}
PAPER = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024"
ROSTER = PAPER / "release-finegrid-20261207/RELEASE-MANIFEST.tsv"
ROSTER_SHA = "c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b"
# C-INPUT's 139 receipts are files tracked in the wrapper's own checkout (design note, C-INPUT).
RECEIPT_REPO = REPO
FENCE = PAPER / "fd/rpd-reco/p0e1-20261126/production-config.ready.json"
FENCE_SHA = "f92d034df0db5bf487f689b0efc1eb8862396303647fa1172ad5e6eaa3f4c47a"
# The vertical bank CV from S1's preservation inventory, recorded in the
# reference-run preconditions/listing.json:8491-8497.
S1_BANK_CV_SHA = "072643e1e86ed0f359fa2dc94b87eebe5c9437615c05df5fbeb65e7d89ce9e3b"
FLUX_READER_SHA = "75cb60531ea87f0738d26842183babbe16c3bdab9817548326492e7e675bd28c"
DATA_CLASSES = {
    "s5p_numerics": {"central (CV) result", "C_stat set A", "C_seed", "laterals", "C_resp", "C_PL,5D"},
    "s5p_universe": {"universes"},
}
READ_ERRORS = (OSError, ValueError, KeyError, TypeError, EOFError, BadZipFile, common.Refused, evw.Failed)


class Stop(Exception):
    """An invocation, freshness or binding premise failed."""


def metadata(arrays):
    value = evw.strict_json(str(arrays["meta"]))
    if not isinstance(value, dict):
        raise ValueError("NPZ meta must be a JSON object")
    return value


def meta_array(meta):
    return np.array(json.dumps(meta, sort_keys=True))


def pinned_bytes(path, digest):
    raw = path.read_bytes()
    if common.sha256_bytes(raw) != digest:
        raise Stop(f"C-PINS: {path} differs from its SHA-256 pin")
    return raw


def hash_pin(path, digest):
    # Through O_NOATIME: the pinned inputs are shared with members whose writers guard their atimes (LL5D re-smoke 3,
    # 2026-12-11: plain reads of the shared --npz moved its atime under those guards).
    if common.sha256_file_noatime(path) != digest:
        raise Stop(f"C-PINS: {path} differs from its SHA-256 pin")


def absent(path):
    # Unlike exists(), this refuses even a dangling symlink.
    if os.path.lexists(path):
        raise Stop(f"C-FRESH: {path} already exists")


def under_root(path, root):
    if not path.is_relative_to(root) or path == root:
        raise Stop(f"{path} must be strictly under {root}")
    return path


def create_out(path, root):
    absent(path)
    out = under_root(path.resolve(), root.resolve())
    out.mkdir(mode=0o700, parents=True)
    return out


def fresh_product(path, out, started_ns):
    under_root(path.resolve(strict=True), out)
    info = path.lstat()
    # The bound writer writes a new NPZ and renames it (s5n_pseudo.py:347-355).
    # mtime records the write and ctime records the inode change at publish.
    if not stat.S_ISREG(info.st_mode) or min(info.st_mtime_ns, info.st_ctime_ns) <= started_ns:
        raise Stop(f"C-FRESH: {path} is not a fresh regular file")
    return {"pass": True, "start_ns": started_ns, "mtime_ns": info.st_mtime_ns,
            "ctime_ns": info.st_ctime_ns}


def producer_args(path, writer):
    raw = path.read_bytes()
    argv = evw.strict_json(raw)
    if not isinstance(argv, list) or not all(isinstance(arg, str) for arg in argv):
        raise Stop("--argv-json must contain a list of producer argument strings")
    # Mirror the option names to refuse argparse abbreviations and duplicate
    # output/member selectors before the writer can touch any output path.
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False, exit_on_error=False)
    for name in ("npz", "bkg", "expect-npz-sha256", "expect-bkg-sha256", "tag", "out"):
        parser.add_argument(f"--{name}", required=True)
    for name in ("config", "capacity", "iters", "estimator-seed", "threads"):
        parser.add_argument(f"--{name}")
    if writer == "s5p_numerics":
        parser.add_argument("--construction", choices=("data",), required=True)
        parser.add_argument("--pairs", required=True)
        for name in ("truth", "amplitude", "eavail-ratio"):
            parser.add_argument(f"--{name}")
    else:
        parser.add_argument("--bank", required=True)
        parser.add_argument("--universes", required=True)
        parser.add_argument("--weights-dir")
        parser.add_argument("--flux-universe-file")
    options = [arg.partition("=")[0] for arg in argv if arg.startswith("--")]
    if "--" in options or len(options) != len(set(options)):
        raise Stop("producer argv contains a repeated option or '--'")
    try:
        args = parser.parse_args(argv)
    except (argparse.ArgumentError, SystemExit) as exc:
        raise Stop("invalid producer argv") from exc
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", args.tag):
        raise Stop("unsafe producer tag")
    return argv, args, common.sha256_bytes(raw)


def member_name(writer, args):
    if writer == "s5p_numerics":
        # The single data pair determines the basename (numerics:57-70,177-181).
        numerics = importlib.import_module(writer)
        pairs = numerics.parse_pairs(args.pairs)
        if len(pairs) != 1:
            raise Stop("expected one data bootstrap/jitter pair")
        _, jitter = pairs[0]
        return numerics.product_name(args.tag, *pairs[0]), jitter
    # The universe branch replaces ':' with '_' and prefixes --tag (universe:211-215).
    if not re.fullmatch(r"CV|[A-Za-z0-9_.+-]+:[0-9]+", args.universes):
        raise Stop("expected one universe, BAND:IDX or CV")
    return f"{args.tag}_{args.universes.replace(':', '_')}.npz", None


def rewrite_output(argv, out):
    argv = list(argv)
    for index, arg in enumerate(argv):
        if arg == "--out":
            argv[index + 1] = str(out)
            break
        if arg.startswith("--out="):
            argv[index] = f"--out={out}"
            break
    return argv


def roster_member(path, digest, writer, name, reference_digest):
    rows = csv.DictReader(io.StringIO(pinned_bytes(path, digest).decode()), delimiter="\t")
    groups = {row["ensemble"] for row in rows
              if row["file_name"] == name and row["sha256"] == reference_digest
              and row["content"] == "fine-grid unfold" and row["ensemble"] in DATA_CLASSES[writer]}
    if not groups:
        raise Stop(f"{name} with the requested reference digest is absent from the frozen data roster")
    return sorted(groups)


def check_paths(paths, protected):
    """Refuse a path that is or lies under a cov2d protected path: first as written, so a fenced spelling is refused
    before resolve() stats anything (read 1 of #1913, B3b), then with every symlink resolved."""
    for path in filter(None, paths):
        path = Path(path)
        lexical = Path(os.path.abspath(path))
        if any(lexical.is_relative_to(root) for root in protected):
            raise Stop(f"read or write intersects a cov2d protected path: {path}")
        real = path.resolve()
        if any(real.is_relative_to(root) for root in protected):
            raise Stop(f"read or write intersects a cov2d protected path: {path}")


# --------------------------------------------------------------------------------------------- allowed read roots
# The ESS read guard (ess_capture.install_guard) refuses a plain read anywhere under ess.PROTECTED (/pscratch,
# /global/cfs) outside its allowed roots. The pilot deploys this wrapper, its producer clones and its staged inputs
# under /pscratch, so the allowed roots are taken from the invocation, never written here: the output root, this
# wrapper's own checkout, the producer checkout and each --input-root the package declares (the ruling of 2026-12-09,
# after jobs 62899491/2 stopped on a plain read of the deploy's argv JSON). A read anywhere else under a protected
# tree still needs O_NOATIME. The cov2d paths are refused for every open (install_fence), and no root may lie on or
# above one (cov2d's fence review of #1913).

TAPE_PART = ".tape"
# the producer options whose values are files or directories the producer (or ROOT, unseen by the hook) opens
FILE_OPTIONS = ("--npz", "--bkg", "--bank", "--weights-dir", "--flux-universe-file", "--eavail-ratio")


def strict_path(value, what):
    """A path as WRITTEN: non-empty, absolute, with no '..' or '.tape' component. Checked before abspath() or resolve()
    could make it absolute or erase a component (read 1 of #1913, B2)."""
    text = os.fspath(value) if isinstance(value, (str, os.PathLike)) else None
    if not text:
        raise Stop(f"{what}: an empty or non-string path {value!r}")
    path = Path(text)
    if not path.is_absolute() or ".." in path.parts or TAPE_PART in path.parts:
        raise Stop(f"{what} must be absolute, with no '..' or '.tape' component: {text}")
    return path


def cli_paths(a):
    """Every path the invocation names, each checked as written (strict_path)."""
    named = {"--out-root": [a.out_root], "--producer-repo": [a.producer_repo], "--input-root": a.input_root,
             "--out": [a.out], "--table": [a.table], "--argv-json": [a.argv_json], "--relocation": [a.relocation],
             "--read-pins": [a.read_pins], "--reference": [a.reference], "--roster": [a.roster],
             "--input-manifest": [a.input_manifest], "--validation": [a.validation]}
    return [strict_path(path, opt) for opt, paths in named.items() for path in paths if path is not None]


def allowed_roots(out_root, producer_repo, input_roots, protected):
    """Each allowed root as (absolute, resolved) paths, from the spellings as written: an alias spelling of a root is
    then a root too (read 1 of #1913, B1a). Each must be an existing directory below '/' that neither is, lies under,
    nor contains a protected tree or a cov2d path."""
    roots = []
    for root in (out_root, REPO, producer_repo, *input_roots):
        root = strict_path(root, "an allowed read root")
        check_paths([root], protected)
        real = root.resolve(strict=True)
        if not real.is_dir() or real == Path(real.anchor):
            raise Stop(f"an allowed read root must be a directory below '/': {root}")
        if TAPE_PART in real.parts:
            raise Stop(f"an allowed read root names {TAPE_PART}: {root}")
        for top in evw.ess.PROTECTED:
            top = Path(top).resolve()
            if top.is_relative_to(real):
                raise Stop(f"an allowed read root may not be or contain the protected tree {top}: {root}")
        lexical = Path(os.path.abspath(root))
        for fenced in protected:
            if fenced.is_relative_to(lexical) or fenced.is_relative_to(real):
                raise Stop(f"an allowed read root contains the cov2d protected path {fenced}: {root}")
        roots.append((lexical, real))
    return roots


def within(path, roots):
    """True if the path, both as written and with every symlink resolved, lies inside one of the allowed roots."""
    path = Path(path)
    lexical, real = Path(os.path.abspath(path)), path.resolve()
    if TAPE_PART in lexical.parts or TAPE_PART in real.parts:
        return False
    inside = lambda p: any(p.is_relative_to(a) or p.is_relative_to(r) for a, r in roots)
    return inside(lexical) and any(real.is_relative_to(r) for _, r in roots)


def fenced_in(token, protected):
    """The first cov2d path a token names anywhere in it, at a path boundary (cov2d's fence review of #1913, item 2)."""
    token = re.sub("/+", "/", token)
    for fenced in protected:
        if re.search(r"(?<![A-Za-z0-9_.+-])" + re.escape(str(fenced)) + r"(?![A-Za-z0-9_.+-])", token):
            return fenced
    return None


def argv_paths(argv, protected):
    """Every path the producer argv names, as a token or as an --option=value's value. A value with a '/' and every
    value of a producer file option must be ONE path, written absolute (strict_path): ROOT opens what the argv names
    where the audit hook cannot see it, so nothing may resolve against the producer's working directory."""
    paths = []
    for index, token in enumerate(argv):
        fenced = fenced_in(token, protected)
        if fenced is not None:
            raise Stop(f"a producer argument names the cov2d protected path {fenced}: {token}")
        name, eq, value = token.partition("=") if token.startswith("--") else ("", "", token)
        if "/" in name:
            raise Stop(f"a producer option name holds a '/': {token}")
        file_value = (eq and name in FILE_OPTIONS) or (not name and index and argv[index - 1] in FILE_OPTIONS)
        if "/" in value or file_value:
            if "," in value or ":" in value:
                raise Stop(f"a producer argument names a list of paths: {token}")
            paths.append(strict_path(value, f"the producer argument {token}"))
    return paths


def json_paths(path, field):
    """The paths a relocation (the rerun spellings, its inner values) or read-pins (its keys) JSON names; each must be
    a path as strict_path requires (an empty one is the working directory: read 1 of #1913, B2)."""
    if path is None:
        return []
    obj = evw.strict_json(path.read_bytes())
    if not isinstance(obj, dict):
        raise Stop(f"{path} must be a JSON object")
    if field == "relocation":
        if not all(isinstance(m, dict) for m in obj.values()):
            raise Stop(f"{path}: each relocation field must map saved to rerun spellings")
        values = [v for m in obj.values() for v in m.values()]
    else:
        values = list(obj)
    return [strict_path(value, f"{path}: a {field} entry") for value in values]


def check_reads_within(a, roots, protected):
    """The static pre-guard check: every path this invocation and its producer argv name, including files that a
    compiled library (ROOT) opens where Python's audit hook cannot see them, lies inside the allowed roots."""
    named = [*filter(None, (a.argv_json, a.reference, a.table, a.relocation, a.read_pins, a.roster, a.input_manifest,
                             a.validation, a.out))]
    # The CLI's own files first, so that the JSON files read below are known to lie inside the roots.
    require_within(named, roots, protected)
    argv = evw.strict_json(a.argv_json.read_bytes())
    if not isinstance(argv, list) or not all(isinstance(arg, str) for arg in argv):
        raise Stop("--argv-json must contain a list of producer argument strings")
    # The producer's --out is replaced by the attempt's own directory (rewrite_output), so it is not read.
    out_at = [i + 1 for i, arg in enumerate(argv) if arg == "--out"]
    argv = [arg for i, arg in enumerate(argv) if i not in out_at and not arg.startswith("--out=")]
    paths = [*argv_paths(argv, protected), *json_paths(a.relocation, "relocation"),
             *json_paths(a.read_pins, "read-pins")]
    require_within(paths, roots, protected)


def require_within(paths, roots, protected):
    check_paths(paths, protected)
    for path in paths:
        if not within(path, roots):
            raise Stop(f"a named read lies outside the allowed roots (out-root, wrapper, producer, --input-root): "
                       f"{path}")


def on_protected_tree(path):
    """True if the path, as written or resolved, lies under ess.PROTECTED (where the audit hook would refuse a read)."""
    tops = [Path(top) for top in evw.ess.PROTECTED] + [Path(os.path.realpath(top)) for top in evw.ess.PROTECTED]
    forms = (Path(os.path.abspath(path)), Path(os.path.realpath(path)))
    return any(form.is_relative_to(top) for form in forms for top in tops)


# git's own files that the wrapper's git calls (rev-parse, ls-files) read in its git and common directories
GIT_METADATA = ("HEAD", "index", "config", "config.worktree", "commondir", "gitdir")
# a HOME with nothing in it, so no git reads a user's config (older git ignores GIT_CONFIG_GLOBAL)
GIT_HOME = "/nonexistent-ensemble-git-home"


@contextlib.contextmanager
def bounded_git():
    """The environment of the wrapper's git calls: every inherited GIT_* variable removed (GIT_DIR, GIT_INDEX_FILE,
    GIT_CONFIG_GLOBAL and the others each redirect what git reads), no system or global config, and an empty HOME
    (read 2 of #1913, item 1). The environment is restored afterwards."""
    keys = [key for key in os.environ if key.startswith("GIT_")] + ["HOME", "XDG_CONFIG_HOME"]
    saved = {key: os.environ.get(key) for key in keys}
    for key in keys:
        os.environ.pop(key, None)
    os.environ.update(HOME=GIT_HOME, XDG_CONFIG_HOME=GIT_HOME, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    try:
        yield
    finally:
        for key in ("GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", *keys):
            os.environ.pop(key, None)
        os.environ.update({key: value for key, value in saved.items() if value is not None})


def check_git_dirs(repo, roots, protected):
    """git reads its metadata in a child process the audit hook never sees (ensemble_common.check_receipts and
    check_tracked), so the hook's rule is applied here, before the guard: the checkout's git directory and common
    directory each lie inside an allowed root or off every protected tree, and on no cov2d path (read 1 of #1913,
    B1b). Each git file is checked before it is probed or read: the .git entry, the gitfile, commondir (read 2,
    item 1). No metadata file may be a symlink, no object alternates may exist, and no repository config may include
    another file, set a worktree or name an fsmonitor. git then runs in bounded_git() and must report the same two
    directories."""
    def vet(path, what):
        check_paths([path], protected)
        if on_protected_tree(path) and not within(path, roots):
            raise Stop(f"the {what} of {repo} lies on a protected tree outside the allowed roots: {path}")
        return Path(os.path.realpath(path))

    def plain_file(path):
        check_paths([path], protected)
        if os.path.islink(path) or not path.is_file():
            raise Stop(f"{repo}: the git file {path} is a symlink or not a regular file")
        return path

    repo = Path(repo)
    dotgit = repo / ".git"
    check_paths([dotgit], protected)
    if os.path.islink(dotgit) or not (dotgit.is_dir() or dotgit.is_file()):
        raise Stop(f"{repo} is not a git checkout with a .git directory or gitfile")
    if dotgit.is_dir():
        gitdir = vet(dotgit, "git directory")
    else:
        link = re.fullmatch(rb"gitdir: ([^\n]+)\n?", plain_file(dotgit).read_bytes())
        if not link:
            raise Stop(f"{dotgit} is not a gitfile")
        gitdir = vet(repo / os.fsdecode(link.group(1)), "git directory")
    common = gitdir
    if os.path.lexists(gitdir / "commondir"):
        common = vet(gitdir / plain_file(gitdir / "commondir").read_text().rstrip("\n"), "git common directory")
    for directory in {gitdir, common}:
        for name in GIT_METADATA:
            if os.path.islink(directory / name):
                raise Stop(f"{repo}: the git file {directory / name} is a symlink")
    if os.path.lexists(common / "objects" / "info" / "alternates"):
        raise Stop(f"{repo}: the git object store borrows from elsewhere (objects/info/alternates)")
    for config in (common / "config", gitdir / "config.worktree"):
        if os.path.lexists(config) and re.search(r"(?im)^\s*\[\s*include|fsmonitor|^\s*worktree\s*=",
                                                 plain_file(config).read_text()):
            raise Stop(f"{repo}: the git config {config} includes another file, sets a worktree or an fsmonitor")
    with bounded_git():
        r = subprocess.run(["git", "-C", str(repo), "rev-parse", "--absolute-git-dir", "--git-common-dir"],
                           capture_output=True, text=True)
    seen = r.stdout.splitlines()
    if r.returncode != 0 or len(seen) != 2 or [Path(os.path.realpath(seen[0])),
                                               Path(os.path.realpath(repo / seen[1]))] != [gitdir, common]:
        raise Stop(f"{repo}: git reports git directories {seen} other than the checkout's own {[gitdir, common]}")


# The cov2d paths, refused for EVERY open under the guard, O_NOATIME or not (cov2d's fence review of #1913, item 1:
# ess_capture lets an O_NOATIME open through anywhere, and O_NOATIME is undecided on CFS).
_FENCE = {"active": False, "fenced": (), "hooked": False}


# a listing moves a directory's atime (relatime), and CPython audits it as os.listdir / os.scandir (cov2d, note 1)
FENCE_EVENTS = {"open": "an open", "os.listdir": "a listing", "os.scandir": "a listing"}


def _fence_audit(event, args):
    if event not in FENCE_EVENTS or not _FENCE["active"]:
        return
    path = args[0]
    if not isinstance(path, (str, bytes, os.PathLike)):
        return
    text = os.fsdecode(path)
    for form in (os.path.abspath(text), os.path.realpath(text)):
        if TAPE_PART in Path(form).parts:
            raise PermissionError(f"ensemble_data: {FENCE_EVENTS[event]} of a {TAPE_PART} path {form}")
        if any(form == fenced or form.startswith(fenced.rstrip("/") + "/") for fenced in _FENCE["fenced"]):
            raise PermissionError(f"ensemble_data: {FENCE_EVENTS[event]} of the cov2d protected path {form} "
                                  f"(refused for every open or listing, O_NOATIME or not)")


def install_fence(protected):
    if not _FENCE["hooked"]:
        sys.addaudithook(_fence_audit)
        _FENCE["hooked"] = True
    _FENCE.update(active=True, fenced=tuple(str(path) for path in protected))


def read_pins(writer, args, ref_meta, supplemental, protected):
    """The reproduction mode's read pins: the signal and background from the producer argv, the rest from the
    reference's meta and --read-pins."""
    def pin(role, path):
        if role == "npz":
            return args.expect_npz_sha256
        if role == "bkg":
            return args.expect_bkg_sha256
        if role == "eavail_ratio":
            return ref_meta["eavail_ratio_sha256"]
        if role == "bank_cv":
            return supplemental.get(str(path.resolve()), S1_BANK_CV_SHA)
        if role == "flux":
            return supplemental.get(str(path.resolve()))
        return ref_meta["bank_weight_sha256"][role.partition(":")[2]]
    return read_pins_by(writer, args, protected, pin)


def read_pins_by(writer, args, protected, pin):
    """Every file the writer reads, each with ``pin(role, path)``'s SHA-256: roles npz, bkg, eavail_ratio, bank_cv,
    flux and weight:<key>."""
    pins = {Path(args.npz): pin("npz", Path(args.npz))}
    if Path(args.bkg).resolve() == Path(args.npz).resolve():
        raise Stop("signal and background paths must be distinct")
    pins[Path(args.bkg)] = pin("bkg", Path(args.bkg))
    if writer == "s5p_numerics":
        if args.eavail_ratio is not None:
            pins[Path(args.eavail_ratio)] = pin("eavail_ratio", Path(args.eavail_ratio))
    else:
        cv = Path(args.bank) / "cv.npz"
        pins[cv] = pin("bank_cv", cv)
        if args.universes.startswith("Flux:"):
            if not args.flux_universe_file:
                raise Stop("a Flux universe requires --flux-universe-file")
            flux = Path(args.flux_universe_file)
            pins[flux] = pin("flux", flux)
        if args.universes != "CV":
            # Probe the same detector denominator filename as weight_keys
            # (s5p_universe.py:83-95), then pin precisely the files it will open.
            wdir = Path(args.weights_dir or args.bank)
            tag = args.universes.replace(":", "_")
            check_paths([wdir / f"{tag}_denom_nd.npy"], protected)
            universe = importlib.import_module(writer)
            for key in universe.weight_keys(wdir, tag):
                weight = wdir / f"{tag}_{key}.npy"
                pins[weight] = pin(f"weight:{key}", weight)
    check_paths(pins, protected)
    for path, pin in pins.items():
        if not isinstance(pin, str) or not re.fullmatch(r"[0-9a-f]{64}", pin):
            raise Stop(f"C-PINS: missing or invalid SHA-256 pin for {path}")
    return pins


def code_pins(meta, repo, writer):
    digests = meta["code_sha256"]
    required = {f"{writer}.py", "s5p_numerics.py", "s5c_unfold.py", "s5e_trace.py",
                "omnifold_nn_core.py", "xsec_nd.py", "unfold_2d_omnifold_unbinned.py"}
    if not required <= digests.keys():
        raise Stop("C-PINS: reference does not identify all required producer modules")
    pins = {}
    for name, digest in digests.items():
        if re.fullmatch(r"[a-zA-Z0-9_]+\.py", name):
            directory = "2d-unfolding" if name == "unfold_2d_omnifold_unbinned.py" else "nd-unfolding"
            pins[repo / directory / name] = digest
    inspect = repo / "nd-unfolding/s5p_stage1_inspect.py"
    pins[inspect] = evw.ess.CODE_SHA["nd-unfolding/s5p_stage1_inspect.py"]
    return pins


def verify_pins(pins):
    for path, pin in pins.items():
        hash_pin(path, pin)


def check_binding(writer, remade, saved, captured, relocation, lateral=False):
    """Normalize only declared path fields on a copy, then call shared C-BIND."""
    if not isinstance(relocation, dict) or set(relocation) - set(RELOCATION[writer]):
        raise ValueError("relocation contains an undeclared path field")
    saved_meta, new_meta = metadata(saved), metadata(remade)
    for field, paths in relocation.items():
        if not isinstance(paths, dict) or not all(
            isinstance(src, str) and isinstance(dst, str) for src, dst in paths.items()
        ):
            raise ValueError(f"relocation for {field} must map saved path strings to rerun path strings")
        if isinstance(saved_meta.get(field), str) and saved_meta[field] in paths:
            saved_meta[field] = paths[saved_meta[field]]
    changed_lateral_pins = {}
    if lateral and writer == "s5p_numerics":
        for field in INPUT_DIGESTS:
            if saved_meta[field] != new_meta[field]:
                changed_lateral_pins[field] = {"saved": saved_meta[field], "remade": new_meta[field]}
                saved_meta[field] = new_meta[field]
    result = common.check_rerun(remade, {**saved, "meta": meta_array(saved_meta)})
    result["captured_equals_remade"] = evw.same_bits(np.ravel(captured, order="C"), remade["xsec_flat"])
    result["captured_shape_equals_remade"] = tuple(remade["shape"]) == captured.shape
    result["lateral_pin_changes"] = changed_lateral_pins
    result["pass"] = bool(result["pass"] and result["captured_equals_remade"]
                          and result["captured_shape_equals_remade"])
    return result


def capture_unfold(writer, driver, argv):
    # Generalized EVW5D capture (evw5d.py:550-575). Both branches call
    # numerics.unfold_one -> driver.unfold (numerics:112-116, universe:225-227).
    onc = driver.onc
    real_loop, real_unfold = onc.omnifold_loop, driver.unfold
    loops, unfolds = [], []

    def loop(*args, **kwargs):
        value = real_loop(*args, **kwargs)
        loops.append(value[1])
        return value

    def unfold(*args, **kwargs):
        value = real_unfold(*args, **kwargs)
        unfolds.append((args[0] if args else kwargs["inputs"], value[0]))
        return value

    onc.omnifold_loop, driver.unfold = loop, unfold
    try:
        rc = writer.main(argv)
    finally:
        onc.omnifold_loop, driver.unfold = real_loop, real_unfold
    if rc != 0 or len(loops) != 1 or len(unfolds) != 1:
        raise Stop(f"C-FRESH: {writer.__name__}.main returned {rc}, "
                   f"observed {len(loops)} loops and {len(unfolds)} unfolds")
    return (*unfolds[0], np.asarray(loops[0]))


def base_rows(path, npz_sha, flat_index, definition):
    # The same NPZ keys as s5c_unfold.load_inputs (:97-103), with no pickle
    # or unrelated arrays loaded for table creation/validation.
    with common.open_noatime(path) as fh, np.load(fh, allow_pickle=False) as archive:     # the shared --npz
        inputs = {key: archive[key] for key in ("pass_truth", "pass_reco", "w_truth", "MCgen")}
        edges = [np.asarray(archive[f"edges_{i}"], float) for i in range(int(archive["nedges"]))]
    inputs["edges"] = edges
    if inputs["MCgen"].dtype != np.float32 or inputs["MCgen"].ndim != 2 or inputs["MCgen"].shape[1] != 5:
        raise common.Refused("the signal dump must have five float32 truth coordinates")
    shape = (len(inputs["MCgen"]),)
    if any(inputs[key].shape != shape for key in ("pass_truth", "pass_reco", "w_truth")):
        raise common.Refused("the signal dump's selections and priors must align with MCgen")
    # The row key is EVW5D's: entry is the row's index in the npz's MCgen, over its
    # pass_truth rows in order (evw5d.py:25,185-189; declaration §3.1).
    evw_table = evw.build_table(inputs, np.float64(1), flat_index)
    table = {key: evw_table[key] for key in COLUMNS}
    table["meta"] = meta_array({
        "schema": TABLE_SCHEMA, "definition": definition, "input_npz_sha256": npz_sha, "n_rows": table["entry"].size,
        "entry_sha256": common.entry_sha256(table["entry"]), "edges_sha256": common.edges_sha256(edges),
    })
    return table, inputs["pass_truth"], edges


def make_table(path, root, args, trace, definition):
    absent(path)
    path = under_root(path.resolve(), root)
    signal = Path(args.npz)
    hash_pin(signal, args.expect_npz_sha256)
    table, _, edges = base_rows(signal, args.expect_npz_sha256, trace.flat_index, definition)
    reporting_grid(edges)
    hash_pin(signal, args.expect_npz_sha256)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as work:
        tmp = Path(work) / path.name
        digest = common.write_npz_x(tmp, table)
        os.link(tmp, path)  # publish atomically with no overwrite, including concurrent builds
    print(f"{digest}  {path}")


def load_table(path, args, flat_index, definition):
    # The table can be over 1 GB. Hash around the parse to avoid holding ZIP bytes
    # and a second complete set of truth columns in memory at the same time.
    before = common.sha256_file(path)
    with np.load(path, allow_pickle=False) as archive:
        if sorted(archive.files) != sorted((*COLUMNS, "meta")):
            raise Stop("C-ROW: unexpected table members")
        table = {key: archive[key] for key in archive.files}
    hash_pin(path, before)
    expected, mask, edges = base_rows(Path(args.npz), args.expect_npz_sha256, flat_index, definition)
    if not all(evw.same_bits(table[key], value) for key, value in expected.items()):
        raise Stop("C-ROW: the table does not reproduce the pinned signal dump")
    table_meta = metadata(table)
    common.check_entry(table_meta, table["entry"])
    if table_meta.get("definition") != definition or table_meta.get("input_npz_sha256") != args.expect_npz_sha256:
        raise Stop("C-ROW: the table's definition or signal dump is not this run's")
    return table, before, mask, edges


def reporting_grid(edges):
    s1 = importlib.import_module("s5p_stage1_inspect")
    xsec = importlib.import_module("xsec_nd")
    h2_path, h2_sha = evw.ess.REPO["h2"]
    h2 = evw.strict_json(pinned_bytes(REPO / h2_path, h2_sha))
    # Same C-GRID operands and frozen fine-to-reporting map as EVW5D:666-681.
    cmap, n_boxes = s1.coarse_map(s1.H2_EDGES)
    hm = np.asarray(h2["h2_to_reporting_cell"], int)
    if (hm.size != n_boxes or int(h2["n_reporting_cells"]) != evw.N_CELLS
            or len(edges) != len(s1.AXES)
            or not all(np.array_equal(e, s1.FINE[axis]) for e, axis in zip(edges, s1.AXES))):
        raise common.Refused("C-GRID: fine edges or H2 reporting map differ from the bound grid")
    fm = np.where(cmap >= 0, hm[cmap], -1).astype("<i4")
    vol = s1.fine_volume()
    shape = tuple(len(e) - 1 for e in edges)
    if (common.sha256_bytes(fm.tobytes()) != evw.ess.FINE_MAP_SHA256
            or h2["fine_map_sha256_int32le"] != evw.ess.FINE_MAP_SHA256
            or evw.max_rel(vol, xsec._bin_volume(shape, edges).ravel(order="C")) > evw.VOLUME_RTOL):
        raise common.Refused("C-GRID: reporting map digest or bin volumes differ")
    return vol, fm


def read_column(path, written_digest, in_memory, expected_meta, shared_entry, table_meta, table_sha256):
    digest, arrays = common.read_npz_hashed(path)
    if digest != written_digest or set(arrays) != {"w", "meta"}:
        raise common.Refused("C-FILE: column digest or members differ")
    meta, weights = metadata(arrays), arrays["w"]
    dtype = meta.get("dtype")
    if not isinstance(dtype, str) or dtype not in common.F_RTOL or weights.dtype != np.dtype(dtype):
        raise common.Refused("C-FILE: column array dtype differs from its meta")
    common.check_row(meta, table_meta, table_sha256, shared_entry)
    if meta != expected_meta or weights.shape != shared_entry.shape or not evw.same_bits(weights, in_memory):
        raise common.Refused("C-FILE: column bytes, shape or meta differ from what was written")
    return digest, weights


def row_operands(inputs, pushes, table, base_mask, edges, jitter, flat_index):
    # Bootstrap changes weights only (s5n_pseudo.py:207-219). Universe input
    # replacement preserves row order and selections (s5p_universe.py:64-80,109-128).
    mask = inputs["pass_truth"]
    entry = table["entry"]
    if (not evw.same_bits(mask, base_mask) or pushes.shape != entry.shape
            or not evw.same_bits(inputs["pass_reco"][mask], table["reco_partner"])):
        raise common.Refused("C-KEY: the truth selection, pushes or reco partners differ")
    if common.edges_sha256(inputs["edges"]) != common.edges_sha256(edges):
        raise common.Refused("C-GRID: captured fine edges differ from the signal dump")
    coords = np.column_stack([table[key] for key in evw.TRUTH_COLS])
    sample = inputs["MCgen"][mask]
    if jitter is None:
        if not evw.same_bits(sample, coords):
            raise common.Refused("C-KEY: captured truth coordinates differ from the table")
        sample = coords
    else:
        # Numerics checks fine membership itself (:183-191). The stored
        # coordinates retain the original values (declaration §3.1).
        for axis in range(coords.shape[1]):
            original = coords[:, axis]
            step = sample[:, axis] - original
            if not np.all(np.abs(step) <= np.spacing(np.abs(original)).astype(float) / 2):
                raise common.Refused("C-KEY: captured truth exceeds the declared rounding perturbation")
        if not np.array_equal(flat_index(sample, edges), table["fine_index"]):
            raise common.Refused("C-KEY: captured fine indices differ from the table")
    prior = inputs["w_truth"][mask]
    return coords, sample, prior, pushes * prior  # s5c_unfold.py:135-145


def check_union_published(union, union_edges, coords, weights, fine_index, xsec_flat, fine_edges):
    """C-UNION (b), comparing integrated cross sections per published 5D cell."""
    expected_edges = common.union_edges(fine_edges)
    shape = tuple(len(edge) - 1 for edge in expected_edges)
    if (len(union_edges) != len(expected_edges) or np.shape(union) != shape
            or not all(np.array_equal(a, b) for a, b in zip(union_edges, expected_edges))):
        raise common.Refused("C-UNION (b): unexpected side grid")
    published = [np.asarray(common.PUB_PT), *fine_edges[1:]]
    # Independent histogramdd sums over coordinates. The production union path
    # uses flat_index and bincount for both parent factors and the destination.
    parents, _ = np.histogramdd(coords, bins=fine_edges, weights=weights)
    target = np.asarray(xsec_flat).reshape(parents.shape) * common.volume(fine_edges)
    if np.any((target != 0) & (parents == 0)):
        raise common.Refused("C-UNION (b): nonzero parent cross section has no row weight")
    phi = np.divide(target, parents, out=np.zeros_like(parents), where=parents != 0).ravel()
    inside = fine_index >= 0
    contribution = np.zeros(weights.shape, dtype=np.float64)
    contribution[inside] = weights[inside] * phi[fine_index[inside]]
    direct, _ = np.histogramdd(coords, bins=published, weights=contribution)

    integrated = union * common.volume(union_edges)
    parent_pt = np.searchsorted(published[0], union_edges[0][:-1], side="right") - 1
    projected = np.zeros_like(direct)
    np.add.at(projected, parent_pt, integrated)
    max_rel = evw.max_rel(projected, direct)
    return {"max_rel": max_rel, "rtol": common.UNION_RTOL, "pass": bool(max_rel <= common.UNION_RTOL)}


def wrapper_code_digests():
    here = Path(__file__).resolve().parent
    return {name: common.sha256_file(here / name) for name in ("ensemble_data.py", "ensemble_common.py")}


def check_fine_index(coords, fine_index, edges):
    """C-IDX: the rows' fine index reproduces histogramdd's unweighted count in every fine cell, exactly."""
    n_cells = int(np.prod([len(edge) - 1 for edge in edges]))
    inside = fine_index >= 0
    by_index = np.bincount(fine_index[inside], minlength=n_cells)
    by_hist, _ = np.histogramdd(coords, bins=edges)
    equal = by_index.size == n_cells and np.array_equal(by_index, by_hist.ravel(order="C").astype(np.int64))
    return {"n_inside": int(np.count_nonzero(inside)), "pass": bool(equal)}


def write_column(work, entry, weights, record, table_meta):
    controls = record["controls"]
    controls["C-ENTRY"] = evw.check_entries(entry)
    if not controls["C-ENTRY"]["pass"]:
        raise common.Refused("C-ENTRY: invalid table keys")

    dtype = record["dtype"]
    column = common.make_column(entry, entry, weights, dtype)
    meta = common.column_meta(entry, entry, dtype, definition=record["definition"],
                              input_npz_sha256=record["input_npz_sha256"], table_sha256=record["table_sha256"],
                              product_identity_sha256=record["product_identity_sha256"], **mode_meta(record))
    column_path = work / f'{record["stem"]}.w.npz'
    started = time.monotonic()
    written = common.write_npz_x(column_path, {"w": column, "meta": meta_array(meta)})
    record["seconds_write_column"] = time.monotonic() - started
    column_sha, saved = read_column(column_path, written, column, meta, entry, table_meta, record["table_sha256"])
    controls["C-FILE"] = {"pass": True}
    controls["C-ROW"] = {"pass": True}
    return column_path, column_sha, saved, meta


def check_precision(saved, dtype, sample, inputs, maps, extract, ref_xsec, grid, fine_index):
    hist, stored_xsec = None, None

    def rehist(col64):
        # Reuse the captured unfolding's completeness and coordinates, including
        # its jitter, universe denominator and flux where applicable.
        nonlocal hist, stored_xsec
        hist, _ = np.histogramdd(sample, bins=inputs["edges"], weights=col64)
        stored_xsec = extract(hist, maps["comp"], inputs["flux"], float(inputs["data_pot"]),
                              float(inputs["n_nucleons"]), inputs["edges"])[0].ravel(order="C")
        return stored_xsec

    vol, fine_map = grid
    zero_cells = evw.cell_integrals(ref_xsec, vol, fine_map) == 0

    def cells(xs):
        result = evw.cell_integrals(xs, vol, fine_map)
        # check_f divides by the reference. Encode exact agreement at zero as
        # 1 / 1 and a nonzero result at a zero reference as inf / 1.
        result[zero_cells] = np.where(result[zero_cells] == 0, 1.0, np.inf)
        return result

    fidelity = common.check_f(saved, dtype, rehist, ref_xsec, cells)
    # C-SELF by a second code path (EVW5D's row contributions, evw5d.py:161-176): each stored row's
    # 1e4 w / (c_f flux_f N POT) summed into its reported cell, with no histogramdd and no extraction.
    nd = len(inputs["edges"])
    rows, extra = evw.contributions(np.asarray(saved, np.float64), fine_index, maps["comp"], inputs["flux"],
                                    inputs["n_nucleons"], inputs["data_pot"], maps["good"], fine_map, nd)
    ref_cells = evw.cell_integrals(ref_xsec, vol, fine_map)
    rows_rel = evw.max_rel(rows, ref_cells)
    self_check = {"f_from_rows_max_rel": rows_rel, "rtol": common.F16_RTOL[dtype], **extra,
                  "pass": bool(rows_rel <= common.F16_RTOL[dtype])}
    if dtype == "float64":
        exact = evw.same_bits(stored_xsec, ref_xsec)
        self_check.update(xsec_bit_for_bit=exact, **{"pass": bool(self_check["pass"] and exact)})
    return fidelity, self_check, hist


def column_controls(work, inputs, pushes, table, base_mask, edges, jitter, trace, grid, ref_xsec, record):
    controls = record["controls"]
    coords, sample, prior, weights = row_operands(inputs, pushes, table, base_mask, edges, jitter, trace.flat_index)
    extract = importlib.import_module("xsec_nd").extract_cross_section_nd
    maps = evw.driver_maps(inputs, weights, prior, sample, extract)
    if not evw.same_bits(maps["xs"].ravel(order="C"), ref_xsec):
        raise common.Refused("C-GRID: driver maps do not reproduce the captured extraction")
    controls["C-GRID"] = {"pass": True}
    entry, dtype = table["entry"], record["dtype"]
    column_path, column_sha, saved, meta = write_column(work, entry, weights, record, metadata(table))
    controls["C-F"], controls["C-SELF"], hist = check_precision(
        saved, dtype, sample, inputs, maps, extract, ref_xsec, grid, table["fine_index"]
    )
    fine_index = table["fine_index"]
    controls["C-FLOW"] = evw.check_flow({"fine_index": fine_index, "w_unfolded": saved, "w_prior": prior},
                                        {"ofin": maps["ofin"]}, hist, int(np.count_nonzero(base_mask)))
    weight_rel = evw.max_rel(hist, maps["unf"])
    # The row set from the CAPTURED unfolding's own selection (EVW5D's key), not from the table.
    captured_rows = np.flatnonzero(inputs["pass_truth"]).astype(np.uint32)
    row_set_ok = (meta["row_set_sha256"] == common.entry_sha256(captured_rows)
                  and evw.same_bits(captured_rows, entry))
    ordered_weights = evw.same_bits(saved, weights.astype(dtype, copy=False))
    controls["C-KEY"] = {"row_set_equal": row_set_ok, "ordered_weights_equal": ordered_weights,
                         "fine_weight_max_rel": weight_rel, "rtol": common.F_RTOL[dtype],
                         "pass": bool(row_set_ok and ordered_weights and weight_rel <= common.F_RTOL[dtype])}
    # The side and C-UNION (b) are built from the STORED column (read back from disk, at --dtype), never the pre-cast
    # float64 weights: a re-projection from the published column then reproduces the side bit for bit (Codex A
    # TASK-6; LR, the director's ruling 2026-12-09). For float64 the two are equal (C-KEY ordered_weights_equal).
    return column_path, column_sha, coords, np.asarray(saved, np.float64), maps["good"].ravel(order="C")


def union_controls(work, coords, weights, fine_index, product, edges, flat_index, good, record):
    ref_xsec = product["xsec_flat"]
    union, union_edges = common.union_histogram(coords, weights, fine_index, ref_xsec, edges,
                                                flat_index, good_flat=good)
    # The link to the product is its rerun-stable identity, not the raw sha256 (which changes with slurm_job;
    # second read 3, finding 1). The raw sha256 is in run.json and SHA256SUMS.
    meta = {"schema": common.SCHEMA_UNION, "definition": record["definition"], **mode_meta(record),
            "product_identity_sha256": record["product_identity_sha256"],
            "input_npz_sha256": record["input_npz_sha256"], "table_sha256": record["table_sha256"],
            "fine_edges_sha256": common.edges_sha256(edges), "union_edges_sha256": common.edges_sha256(union_edges),
            "code_sha256": wrapper_code_digests(), "normalization": record["normalization"]}
    # No per-run field (job, host, timing) goes in the side file: C-REPEAT compares it bit for bit.
    path = work / f'{record["stem"]}.union.npz'
    arrays = {f"union_edges_{i}": edge for i, edge in enumerate(union_edges)}
    arrays.update(union_xsec=union, meta=meta_array(meta))
    started = time.monotonic()
    digest = common.write_npz_x(path, arrays)
    record["seconds_write_union"] = time.monotonic() - started
    read_digest, readback = common.read_npz_hashed(path)
    if read_digest != digest or metadata(readback) != meta:
        raise common.Refused("union side file digest or meta differs from what was written")
    saved_edges = [readback[f"union_edges_{i}"] for i in range(len(edges))]
    controls = record["controls"]
    controls["C-UNION (a)"] = common.check_union(readback["union_xsec"], saved_edges, ref_xsec, edges)
    controls["C-UNION (b)"] = check_union_published(readback["union_xsec"], saved_edges, coords,
                                                    weights, fine_index, ref_xsec, edges)
    controls["C-IDX"] = check_fine_index(coords, fine_index, edges)
    common.check_product_link(metadata(readback), product)
    controls["C-LINK"] = {"product_identity_sha256": record["product_identity_sha256"], "pass": True}
    # The union controls above ran on the side file as read back from disk (read_npz_hashed).
    controls["C-READBACK"] = {"side_file_sha256": read_digest, "pass": read_digest == digest}
    return path, digest


def prepare_attempt(a, writer_out, protected, record):
    check_paths((a.argv_json, a.reference, a.table, a.roster, a.relocation, a.read_pins), protected)
    argv, args, argv_sha = producer_args(a.argv_json, a.writer)
    ref_sha, saved = evw.read_npz(a.reference)
    if ref_sha != a.expect_reference_sha256 or set(saved) != REQUIRED_PRODUCT:
        raise Stop("C-BIND: reference digest or data product members differ")
    ref_meta = metadata(saved)
    code = code_pins(ref_meta, a.producer_repo, a.writer)
    if a.writer == "s5p_universe" and args.universes.startswith("Flux:"):
        # universe:116-122 loads this reader lazily; its J28/J29 implementation
        # is bound separately because universe:233-235 omits it from code_sha256.
        code[a.producer_repo / "nd-unfolding/flux_universe.py"] = FLUX_READER_SHA
    check_paths(code, protected)
    verify_pins(code)
    check_module_origins(code)

    name, jitter = member_name(a.writer, args)
    groups = roster_member(a.roster, a.expect_roster_sha256, a.writer, name, ref_sha)
    lateral = groups == ["laterals"]
    provided = (args.expect_npz_sha256, args.expect_bkg_sha256)
    if not lateral and provided != tuple(ref_meta[key] for key in INPUT_DIGESTS):
        raise Stop("C-PINS: signal or background pin differs from the reference")
    supplemental = evw.strict_json(a.read_pins.read_bytes()) if a.read_pins else {}
    if not isinstance(supplemental, dict):
        raise Stop("--read-pins must contain a JSON object mapping paths to SHA-256 digests")
    relocation = evw.strict_json(a.relocation.read_bytes()) if a.relocation else {}
    pins = read_pins(a.writer, args, ref_meta, supplemental, protected)
    verify_pins(pins)
    effective = rewrite_output(argv, writer_out)
    record.update(producer_argv=effective, task_argv=argv, task_argv_sha256=argv_sha,
                  data_classes=groups, input_npz_sha256=args.expect_npz_sha256,
                  reference=str(a.reference.resolve()), reference_sha256=ref_sha,
                  roster=str(a.roster.resolve()), roster_sha256=a.expect_roster_sha256,
                  table=str(a.table.resolve()),
                  reads={str(path): digest for path, digest in pins.items()},
                  code={str(path): digest for path, digest in code.items()}, relocation=relocation,
                  reference_code_sha256=ref_meta["code_sha256"])
    return name, jitter, args, effective, saved, relocation, lateral, pins, code


def mode_meta(record):
    """The meta fields only the reference-free mode writes (declaration §0.1: input_manifest_sha256)."""
    if record["mode"] == "reference-free":
        return {"input_manifest_sha256": record["input_manifest_sha256"]}
    return {}


def validation_code(val, writer):
    """C-SAMECODE: the class's PASSING 135 validation, run by THIS wrapper, names the producer code set."""
    bind = val.get("controls", {}).get("C-BIND") if isinstance(val.get("controls"), dict) else None
    checks = (("verdict", val.get("verdict") == "PASS"), ("mode", val.get("mode") == "reproduction"),
              ("C-BIND", isinstance(bind, dict) and bind.get("pass") is True),
              ("definition", val.get("definition") == "135"), ("writer", val.get("writer") == writer),
              ("wrapper sha256", val.get("wrapper_code_sha256") == wrapper_code_digests()))
    failed = [name for name, ok in checks if not ok]
    if failed:
        raise Stop(f"C-SAMECODE: the validation's {', '.join(failed)} is not this run's")
    code = val.get("reference_code_sha256")
    files = {k: v for k, v in code.items() if re.fullmatch(r"[a-zA-Z0-9_]+\.py", k)} if isinstance(code, dict) else {}
    if not files or not all(isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in files.values()):
        raise Stop("C-SAMECODE: the validation records no producer code set")
    return files


def no_saved_reference(name):
    """C-NOREF: on 135, a member with a saved reference runs C-BIND, never the reference-free mode."""
    rows = csv.DictReader(io.StringIO(pinned_bytes(ROSTER, ROSTER_SHA).decode()), delimiter="\t")
    if any(row["file_name"] == name and row["content"] == "fine-grid unfold" for row in rows):
        raise Stop(f"C-NOREF: {name} has a saved 135 reference; it runs C-BIND")


def prepare_reference_free(a, writer_out, protected, record, roots):
    """C-SAMECODE, the frozen roster and C-INPUT, all before the writer is imported."""
    check_paths((a.argv_json, a.table, a.roster, a.input_manifest, a.validation), protected)
    # The done chain opens the SHA256SUMS and run record its marker names beside it: each is checked before it is
    # opened (read 1 of #1913, B3c).
    raw = a.validation.read_bytes()
    if common.sha256_bytes(raw) != a.expect_validation_sha256:
        raise Stop(f"{a.validation} is not the pinned done marker")
    marker = evw.strict_json(raw)
    sums = marker.get("sha256sums", "SHA256SUMS") if isinstance(marker, dict) else None
    if not isinstance(sums, str) or not sums or Path(sums).name != sums:
        raise Stop(f"{a.validation}: the marker's sha256sums {sums!r} is not a file name beside it")
    require_within([a.validation.parent / sums, a.validation.parent / "run.json"], roots, protected)
    argv, args, argv_sha = producer_args(a.argv_json, a.writer)
    manifest_raw = pinned_bytes(a.input_manifest, a.expect_input_manifest_sha256)
    try:
        entries = common.input_manifest(manifest_raw, a.definition)
        _, val = common.done_chain(a.validation, a.expect_validation_sha256, SCHEMA, "run.json")
    except common.Refused as exc:
        raise Stop(str(exc)) from None
    code_set = validation_code(val, a.writer)
    code = code_pins({"code_sha256": code_set}, a.producer_repo, a.writer)
    if a.writer == "s5p_universe" and args.universes.startswith("Flux:"):
        code[a.producer_repo / "nd-unfolding/flux_universe.py"] = FLUX_READER_SHA
    check_paths(code, protected)
    verify_pins(code)
    # the validation's EXECUTED producer set (its record's ``code``), not its product's metadata: a Flux member needs a
    # Flux validation (read 1, M5); and every file is the producer checkout's tracked blob
    executed = val.get("code")
    want = {Path(k).name: v for k, v in executed.items()} if isinstance(executed, dict) else None
    if {path.name: digest for path, digest in code.items()} != want:
        raise Stop("C-SAMECODE: this member's producer file set is not the one the validation executed")
    try:
        with bounded_git():
            common.check_tracked(code, a.producer_repo)
    except common.Refused as exc:
        raise Stop(str(exc)) from None
    check_module_origins(code)

    name, jitter = member_name(a.writer, args)
    stem = name[:-len(".npz")] if name.endswith(".npz") else name
    try:
        row = common.roster_row(pinned_bytes(a.roster, a.expect_roster_sha256), a.definition, a.writer, stem,
                                argv_sha)
    except common.Refused as exc:
        raise Stop(str(exc)) from None
    if row["class"] not in DATA_CLASSES[a.writer]:
        raise Stop(f"the roster's class {row['class']!r} is not a data class of {a.writer}")
    classes = val.get("data_classes")
    if not isinstance(classes, list) or row["class"] not in classes:    # a list member, never a substring (M5)
        raise Stop(f"C-SAMECODE: the validation is not of the class {row['class']!r}")
    if a.definition == "135":
        no_saved_reference(name)
    matched = []

    def pin(role, path):
        try:
            entry = common.match_input(path, entries)
        except common.Refused as exc:
            raise Stop(str(exc)) from None
        matched.append(entry)
        return entry["sha256"]

    pins = read_pins_by(a.writer, args, protected, pin)
    if (args.expect_npz_sha256, args.expect_bkg_sha256) != (pins[Path(args.npz)], pins[Path(args.bkg)]):
        raise Stop("C-INPUT: the producer argv's signal or background pin is not the input manifest's")
    try:
        with bounded_git():
            receipts = common.check_receipts(matched, RECEIPT_REPO)
    except common.Refused as exc:
        raise Stop(str(exc)) from None
    verify_pins(pins)
    effective = rewrite_output(argv, writer_out)
    record.update(producer_argv=effective, task_argv=argv, task_argv_sha256=argv_sha,
                  data_classes=[row["class"]], roster_row=row, input_npz_sha256=args.expect_npz_sha256,
                  roster=str(a.roster.resolve()), roster_sha256=a.expect_roster_sha256,
                  input_manifest=str(a.input_manifest.resolve()),
                  input_manifest_sha256=a.expect_input_manifest_sha256, input_receipts=receipts,
                  validation={"done": str(a.validation.resolve()), "sha256": a.expect_validation_sha256},
                  reference_code_sha256=code_set, table=str(a.table.resolve()),
                  reads={str(path): digest for path, digest in pins.items()},
                  code={str(path): digest for path, digest in code.items()})
    return name, jitter, args, effective, pins, code, code_set


def check_product_record(remade, xs, pins, args, code_set):
    """In place of C-BIND, with no saved reference: C-CAPTURE (the capture half of check_binding), and the product's
    own record of its code and inputs (C-SAMECODE (b), C-INPUT (b))."""
    meta = metadata(remade)
    recorded = meta.get("code_sha256")
    py = {k: v for k, v in recorded.items() if k.endswith(".py")} if isinstance(recorded, dict) else None
    inputs = {key: meta.get(key) for key in INPUT_DIGESTS}
    want = {"input_npz_sha256": pins[Path(args.npz)], "bkg_dump_sha256": pins[Path(args.bkg)]}
    capture = {"captured_equals_remade": evw.same_bits(np.ravel(xs, order="C"), remade["xsec_flat"]),
               "captured_shape_equals_remade": tuple(remade["shape"]) == np.shape(xs)}
    return {"C-CAPTURE": {**capture, "pass": all(capture.values())},
            "C-SAMECODE": {"product_code_equals_set": py == code_set, "pass": py == code_set},
            "C-INPUT": {"product_inputs": inputs, "pass": inputs == want}}


def check_module_origins(code):
    for path in code:
        loaded = sys.modules.get(path.stem)
        if loaded is not None and Path(loaded.__file__).resolve() != path.resolve():
            raise Stop(f"C-PINS: {path.stem} was loaded from {loaded.__file__}, expected {path}")


def run_member(a, out, protected, record, roots):
    # Put the writer's own product in a private subtree so a stopped attempt
    # can discard any producer temporaries and leave exactly STOP.json.
    writer_out = out / "product"
    writer_out.mkdir(mode=0o700)
    if a.reference_free:
        name, jitter, args, argv, pins, code, code_set = prepare_reference_free(a, writer_out, protected, record, roots)
    else:
        name, jitter, args, argv, saved, relocation, lateral, pins, code = prepare_attempt(
            a, writer_out, protected, record
        )
    trace = importlib.import_module("s5e_trace")
    table, table_sha, mask, edges = load_table(a.table, args, trace.flat_index, a.definition)
    grid = reporting_grid(edges)
    record["table_sha256"] = table_sha
    target = writer_out / name
    writer = importlib.import_module(a.writer)
    driver = importlib.import_module("s5c_unfold")
    check_module_origins(code)

    absent(target)
    elapsed_start = time.monotonic()
    started_ns = time.time_ns()
    d, xs, pushes = capture_unfold(writer, driver, argv)
    record["seconds_producer"] = time.monotonic() - elapsed_start
    controls = record["controls"]
    controls["C-FRESH"] = fresh_product(target, out, started_ns)
    controls["C-FRESH"].update(omnifold_loops=1, unfolds=1)
    stray = sorted(p.name for p in writer_out.iterdir() if p != target)
    if stray:                                       # ONE product per member (read 1, M6)
        raise Stop(f"C-FRESH: the writer left {stray[:5]} beside its product")
    product_sha, remade = evw.read_npz(target)
    if set(remade) != REQUIRED_PRODUCT:
        raise Stop("C-BIND: unexpected producer product members")
    if a.reference_free:
        controls.update(check_product_record(remade, xs, pins, args, code_set))
        failed = [k for k in ("C-CAPTURE", "C-SAMECODE", "C-INPUT") if not controls[k]["pass"]]
        if failed:
            raise Stop(f"{', '.join(failed)}: the product is not this member's capture, code set or inputs")
    else:
        controls["C-BIND"] = check_binding(a.writer, remade, saved, xs, relocation, lateral=lateral)
        if not controls["C-BIND"]["pass"]:
            raise Stop("C-BIND: rerun does not reproduce the reference")

    record.update(product_sha256=product_sha, product_identity_sha256=common.product_identity_sha256(remade),
                  stem=target.stem,
                  seconds_unfold=metadata(remade).get("seconds_unfold"),
                  numpy_version=np.__version__, python_version=sys.version.split()[0],
                  lightgbm_version=getattr(sys.modules.get("lightgbm"), "__version__", None))
    # The extraction's normalization inputs, from the writer's own load_inputs dict, bound to the pinned --npz digest
    # (LR's spec, the director, 2026-12-09): in run.json and in the union side file's meta.
    record["normalization"] = common.normalization_of(d, record["input_npz_sha256"])
    digests = {str(target.relative_to(out)): product_sha}
    try:
        with tempfile.TemporaryDirectory(dir=out, prefix=".validate-") as pending:
            work = Path(pending)
            col, col_sha, coords, weights, good = column_controls(
                work, d, pushes, table, mask, edges, jitter, trace, grid, remade["xsec_flat"], record
            )
            side, side_sha = union_controls(work, coords, weights, table["fine_index"],
                                            remade, edges, trace.flat_index, good, record)
            records = ({a.validation: a.expect_validation_sha256, a.input_manifest: a.expect_input_manifest_sha256,
                        a.roster: a.expect_roster_sha256} if a.reference_free
                       else {a.reference: a.expect_reference_sha256})
            verify_pins({**pins, **code, **records, a.table: table_sha, target: product_sha})
            check_module_origins(code)
            controls["C-PINS"] = {"pass": True}
            if all(result["pass"] for result in controls.values()):
                for path, digest, sub in ((col, col_sha, "ensemble-columns"), (side, side_sha, "ensemble-union")):
                    (writer_out / sub).mkdir(mode=0o700)
                    published = writer_out / sub / path.name
                    path.rename(published)
                    digests[str(published.relative_to(out))] = digest
                # The published bytes are the checked bytes: a file changed after its record FAILS (the director,
                # 2026-12-09). The product is re-hashed with them.
                changed = [rel for rel, digest in digests.items() if common.sha256_file(out / rel) != digest]
                # and nothing else is published beside them (read 1, M6)
                extra = sorted(q.relative_to(out).as_posix() for q in writer_out.rglob("*")
                               if not q.is_dir() and q.relative_to(out).as_posix() not in digests)
                controls["C-REHASH"] = {"changed": changed, "extra": extra, "pass": not changed and not extra}
    except (Stop, RuntimeError, *READ_ERRORS) as exc:
        record["validation_error"] = str(exc)

    verdict = "FAIL" if "validation_error" in record or not all(
        result["pass"] for result in controls.values()) else "PASS"
    try:
        return publish_verdict(out, record, digests, verdict)
    except OSError as exc:
        print(f"ensemble_data: FAIL publishing verdict: {exc}", file=sys.stderr)
        return RC_FAIL


def publish_verdict(out, record, digests, verdict):
    # ru_maxrss is KiB on Linux and bytes on macOS.
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    record.update(verdict=verdict, peak_rss_kib=rss // 1024 if sys.platform == "darwin" else rss)
    run = out / "run.json"
    common.write_json_atomic(run, record)
    digests[run.name] = common.sha256_file(run)
    sums = out / "SHA256SUMS"
    with sums.open("x", encoding="ascii") as stream:
        stream.write(evw.sums_text(digests))
    common.write_json_atomic(out / DONE, {"schema": SCHEMA, "verdict": verdict, "products": digests,
                                        "sha256sums_sha256": common.sha256_file(sums)})
    return 0 if verdict == "PASS" else RC_FAIL


def cli_path(value):
    """argparse's path type: Path('') is '.', so the empty spelling is refused here (read 1 of #1913, B2)."""
    if not value:
        raise argparse.ArgumentTypeError("an empty path names the working directory")
    return Path(value)


def parse_cli(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--writer", choices=WRITERS, required=True)
    parser.add_argument("--argv-json", type=cli_path, required=True)
    parser.add_argument("--reference", type=cli_path)
    parser.add_argument("--expect-reference-sha256")
    parser.add_argument("--table", type=cli_path, required=True)
    parser.add_argument("--make-table", action="store_true")
    parser.add_argument("--dtype", choices=tuple(common.F_RTOL), default="float32")
    parser.add_argument("--out", type=cli_path)
    parser.add_argument("--out-root", type=cli_path, required=True)
    parser.add_argument("--relocation", type=cli_path, help="JSON path mappings keyed by producer meta field")
    parser.add_argument("--read-pins", type=cli_path, help="JSON absolute-path SHA-256 pins for bank CV and flux files")
    parser.add_argument("--roster", type=cli_path,
                        help="frozen roster: the release-format TSV (default) or, reference-free, ensemble-roster/1")
    parser.add_argument("--expect-roster-sha256")
    parser.add_argument("--producer-repo", type=cli_path, default=REPO, help="read-only producer checkout")
    parser.add_argument("--input-root", type=cli_path, action="append", default=[],
                        help="a directory of staged inputs that may be read plainly (repeatable; the package's)")
    parser.add_argument("--definition", choices=common.DEFINITIONS,
                        help=f"truth definition (declaration §0.1); default {DEFAULT_DEFINITION} except reference-free")
    parser.add_argument("--reference-free", action="store_true",
                        help="a member with no saved reference: C-SAMECODE, C-INPUT and the frozen roster")
    parser.add_argument("--input-manifest", type=cli_path, help="ensemble-inputs/1 JSON (reference-free)")
    parser.add_argument("--expect-input-manifest-sha256")
    parser.add_argument("--validation", type=cli_path, help="the class's passing 135 validation done marker")
    parser.add_argument("--expect-validation-sha256")
    args = parser.parse_args(argv)
    use_reference = (args.reference, args.expect_reference_sha256)
    free = (args.input_manifest, args.expect_input_manifest_sha256, args.validation, args.expect_validation_sha256)
    roster = (args.roster, args.expect_roster_sha256)
    if args.make_table:
        if any(use_reference) or args.out or args.reference_free or any(free) or any(roster):
            parser.error("--make-table is separate from a member run")
    elif args.reference_free:
        if any(use_reference) or args.relocation or args.read_pins:
            parser.error("--reference-free refuses --reference, --expect-reference-sha256, --relocation and "
                         "--read-pins: its pins are the input manifest's")
        if not (all(free) and all(roster) and args.out and args.definition):
            parser.error("--reference-free requires --definition, --input-manifest, --expect-input-manifest-sha256, "
                         "--validation, --expect-validation-sha256, --roster, --expect-roster-sha256 and --out")
    else:
        if any(free):
            parser.error("the input manifest and validation options belong to --reference-free")
        if not (all(use_reference) and args.out):
            parser.error("a member run requires --reference, --expect-reference-sha256 and --out")
        if any(roster) and not all(roster):
            parser.error("--roster and --expect-roster-sha256 go together")
        if args.definition == "139" and not args.roster:
            parser.error("a 139 reproduction (C-ANCHOR) names its roster: the default is the 135 release manifest")
    if not args.make_table and not args.reference_free and not args.roster:
        args.roster, args.expect_roster_sha256 = ROSTER, ROSTER_SHA
    args.definition = args.definition or DEFAULT_DEFINITION
    return args


def main(argv=None):
    a = parse_cli(argv)
    out = None
    record = {"schema": SCHEMA, "writer": a.writer, "dtype": a.dtype, "controls": {},
              "mode": MODES[a.reference_free], "definition": a.definition, "wrapper_code_sha256": wrapper_code_digests(),
              "slurm_job": os.environ.get("SLURM_JOB_ID"), "slurm_step": os.environ.get("SLURM_STEP_ID"),
              # C-REPEAT needs each attempt's node ("on ANOTHER node"); the class verifier refuses a null one.
              "node": os.environ.get("SLURMD_NODENAME"), "hostname": socket.gethostname()}
    saved_path = list(sys.path)
    bytecode = sys.dont_write_bytecode
    guard = evw.ess._GUARD.copy()
    sys.dont_write_bytecode = True
    try:
        # The fence first (read 1 of #1913, B3a): every path the invocation names is checked as written, then against
        # the cov2d paths as written and resolved, before anything is probed, resolved by main or opened.
        protected = tuple(Path(path) for path in evw.strict_json(pinned_bytes(FENCE, FENCE_SHA))
                          ["cov2d_protected_paths"])
        # each also as resolved (a metadata lookup; nothing is opened), so no check depends on the fence's spelling
        protected = tuple(dict.fromkeys([*protected, *(path.resolve() for path in protected)]))
        named = cli_paths(a)
        check_paths([REPO, *([RECEIPT_REPO] if a.reference_free else []), *named], protected)
        if a.out is not None:
            # Refuse first, so an existing attempt is never modified.
            absent(a.out)
        root = a.out_root.resolve()
        # A member reads the kinematics table that --make-table wrote, possibly under another pass's root (the
        # repeat pass reads the main pass's table), and a reference-free member reads its validation's records, which
        # can lie under another pass's root (REPORT-11 pt 2): so their directories are roots.
        derived = [] if a.make_table else [Path(os.path.abspath(a.table)).parent]
        if a.reference_free:
            derived.append(Path(os.path.abspath(a.validation)).parent)
        # The spellings as written (not resolved), so an alias of a root is a root too (read 1 of #1913, B1a).
        roots = allowed_roots(a.out_root, a.producer_repo, [*a.input_root, *derived], protected)
        check_reads_within(a, roots, protected)
        if a.reference_free:
            for repo in (RECEIPT_REPO, a.producer_repo):
                check_git_dirs(repo, roots, protected)
        a.producer_repo = a.producer_repo.resolve()
        if a.out is not None:
            out = create_out(a.out, root)
        # Plain reads are permitted inside the allowed roots only (see allowed_roots); the cov2d paths never.
        evw.ess.install_guard(evw.ess.PROTECTED, [str(real) for _, real in roots], getattr(os, "O_NOATIME", 0))
        install_fence(protected)
        sys.path[:0] = [str(a.producer_repo / sub) for sub in ("nd-unfolding", "2d-unfolding")]
        if a.make_table:
            check_paths([a.argv_json], protected)
            _, args, _ = producer_args(a.argv_json, a.writer)
            check_paths([args.npz, a.table], protected)
            for name in ("s5e_trace.py", "s5p_stage1_inspect.py", "xsec_nd.py"):
                rel = f"nd-unfolding/{name}"
                hash_pin(a.producer_repo / rel, evw.ess.CODE_SHA[rel])
            trace = importlib.import_module("s5e_trace")
            make_table(a.table, root, args, trace, a.definition)
            return 0
        return run_member(a, out, protected, record, roots)
    except (Stop, RuntimeError, ImportError, *READ_ERRORS) as exc:
        if out is not None:
            work = out / "product"
            if work.is_dir():
                shutil.rmtree(work)
            record.update(verdict="STOP", error=str(exc))
            common.write_json_atomic(out / "STOP.json", record)
        print(f"ensemble_data: STOP: {exc}", file=sys.stderr)
        return RC_STOP
    finally:
        sys.path[:] = saved_path
        sys.dont_write_bytecode = bytecode
        evw.ess._GUARD.clear()
        evw.ess._GUARD.update(guard)
        _FENCE.update(active=False, fenced=())


if __name__ == "__main__":
    sys.exit(main())
