"""FDBIAS Amendment A adapter package v2.3: the common core (adapter_i.py, adapter_ii.py and adapter_iii.py plug into it;
it imports none of them, and never s5p_truths or pvl_lib). Nothing it imports is edited.

Threat model: honest mistakes and drift in a single cooperating process, not an in-process adversary (README, Limits).

- Reads: every input goes through amendA/manifest/readset.py (one fixed commit, allowlist + denylist, a read log). The
  ratio files are the manifest's. Each is loaded by fd_f0_regrade's own pin and parsed from the bytes that were hashed.
  The pins are taken from fd_f0_regrade's verified bytes by A0-L's fail-closed AST evaluator, which is itself compiled
  from a0l.py's verified bytes (only its EVALUATOR definitions; nothing else of a0l.py runs, and nothing is imported).
- Adapters: only the three known adapters. Each must be the very module object adapter_i / adapter_ii / adapter_iii, loaded from the
  core's own directory, with model_for and install defined in that module, and its file is read by pin from the commit
  (KNOWN_ADAPTERS). The core's table, not the adapter, names its truths, schemas and code pins.
- Provenance: open_bound() seals each Ratio it creates, recording its truth, canonical bytes and the commit it was read
  from. A Ratio cannot be re-initialised. adapted() accepts only sealed Ratios (or, with allow_synthetic=True, ratios
  sealed by synthetic(), for the harness) whose attributes still equal their seal record; it takes every byte from the
  record, never from the object.
- Snapshot: adapted() reads the caller's mapping once, validates that copy, and builds a read-only snapshot of the seal
  records' canonical bytes. Every call parses a fresh payload from it and re-checks its canonical sha256.
- Checked call path: inside the scope, fd_1b_toys.experiment and fd_1b_toys.half_truth refuse any (truth, ratio) pair
  that is not the bound one: nominal must be bound and come with None, and every other truth with exactly its bound
  ratio (by canonical sha256). They pass the snapshot's fresh payload on, never the caller's object. truth_model refuses
  an unbound truth. If adapter II or III installed a dispatch (s5p's, or pvl_ratio), s5n_pseudo.truth_weight is wrapped
  too: it refuses a ratio that is not one of the scope's bound ratios. Session supplies the ratio itself.
- SINGLE-THREADED USE ONLY: the patches are process-global.
  - adapted() refuses re-entry and nesting from any thread.
  - The wrappers, the replacement truth_model and truth_weight, and every Session method refuse calls from a thread other
    than the opener's, and calls from a Session or wrapper whose scope has ended. Leaving the scope from another thread
    restores everything and then refuses.
  - A `from fd_1b_toys import experiment` (or truth_model) taken BEFORE entry keeps the unchecked original. One taken
    INSIDE the scope keeps the wrapper after exit, where it refuses. Import modules, never their attributes. For
    parallel work, use separate processes.
- Executable code: fd_1b_toys, s5n_pseudo, readset (and, for adapter II, s5p_truths, the same module object adapter II
  installs) must be imported from their pinned repository paths; every loaded module whose file lies in the repository
  must be a tracked file; the tracked tree must be clean, and HEAD must be the commit open_bound read, at open_bound's end,
  at scope entry and at scope exit (normal or not). That is the limit of the guarantee for code that runs: the running
  code is the worktree's, which equals the committed blobs while clean.
- Fine ratios: their rho arrays are pscratch npz files that s5p_truths.load_fine_rho reads directly (hash, then reopen),
  outside readset. adapted() refuses a real (non-synthetic) fine ratio unless external_npz="A0-N", which states that the
  caller is leaving readset's guarantee (NERSC, under A0-N).

Patches made by adapted(), in this process only, and restored on exit whether normal or not (PATCHES):
  fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth; s5n_pseudo.truth_weight and s5n_pseudo.TRUTHS
  (by s5p_truths.install, only if adapter II is enabled), and s5n_pseudo.truth_weight (by adapter_iii.install, only if
  adapter III is enabled); truth_weight is then wrapped by the core. fd_1b_toys.run's
  native install (s5e_candidate.install) is not this package's.
"""
from __future__ import annotations

import __future__
import ast
import contextlib
import hashlib
import json
import os
import subprocess
import sys
import threading
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The mutant runner's test copies (kept outside the repository) set BOTH FDBIAS_TRUTHS_REPO (the repository) and
# FDBIAS_TEST_COPY_DIR (this copy's own directory); a leftover FDBIAS_TRUTHS_REPO alone changes nothing.
TEST_COPY = bool(os.environ.get("FDBIAS_TRUTHS_REPO")) and os.environ.get("FDBIAS_TEST_COPY_DIR") == str(HERE)
REPO = Path(TEST_COPY and os.environ["FDBIAS_TRUTHS_REPO"] or subprocess.run(
    ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True,
    env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")}).stdout.strip())
AMENDA = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
ND = REPO / "nd-unfolding"
for p in (str(ND), str(REPO / AMENDA / "manifest")):
    if p not in sys.path:
        sys.path.insert(0, p)

import fd_1b_toys  # noqa: E402
import readset  # noqa: E402
import s5n_pseudo  # noqa: E402

Refusal = readset.Refusal
NATIVE = ("nominal", "W2", "W3")
NATIVE_SCHEMAS = ("s5e-shape-ratio/1",)
FINE_SCHEMA = "s5p-fine-ratio/1"
MANIFEST_SHA256 = "33cf9d5fda1bee1dd44ca5621c66120710b9cbb205339e82bf50623e71a3af9b"  # manifest v2.3
REGRADE = "nd-unfolding/fd_f0_regrade.py"
A0L = f"{AMENDA}/a0l/a0l.py"
READSET = f"{AMENDA}/manifest/readset.py"
CODE_PINS = {
    "nd-unfolding/fd_1b_toys.py": "869a65c3bcce1a3b56ecd197ecdf3b6cf2741e0611f91b582c3064f67967bc08",
    "nd-unfolding/s5n_pseudo.py": "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c",
    REGRADE: "0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2",
    "nd-unfolding/s5e_candidate.py": "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7",
    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",
    READSET: "0f80af67c14f222d253058ac0688609a05fe783a420e1a0b15333291cd50dedd",
    A0L: "937c5e23cbd9c77dea5a3039dd990eceb1bf4108a0196e26c2a4d71fe59c65a4",  # A0-L v2.3
}
# the only adapters, by NAME: the module each must be, its file and pin, and the core's table of its truths, schemas and
# code pins (an adapter module must match this table exactly)
KNOWN_ADAPTERS = {
    "I": {"module": "adapter_i", "file": f"{AMENDA}/adapters/adapter_i.py",
          "sha256": "7b6aa3756ace8d7e1fb56ef0f4e47bff64930caf571122daa8a178a50dc91ad3",
          "truths": ("W1", "stage0c_gibuu"), "schemas": ("s5n-eavail-ratio/1",), "pins": {}},
    "II": {"module": "adapter_ii", "file": f"{AMENDA}/adapters/adapter_ii.py",
           "sha256": "02eeff6af29259854b625df2b4e6a598cfca26c4d1fdec4d26391a48dbfc1f15",
           "truths": ("A7_mnvtune", "A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu"),
           "schemas": ("s5p-coarse-ratio/1", "s5p-fine-ratio/1"),
           "pins": {"nd-unfolding/s5p_truths.py": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913"}},
    "III": {"module": "adapter_iii", "file": f"{AMENDA}/adapters/adapter_iii.py",
            "sha256": "76d9e8c192d1a2e84121d21441797b26d11b5ce8fb09cf077849e995ba3ad143",
            "truths": ("closure_nuwro",), "schemas": ("pvl-ratio/1",),
            "pins": {"nd-unfolding/pv-ladder/pvl_lib.py": "f8a7d2c2fcd37b025ae3c028088d496b1aea7519d347febb3d63da6511015481"}},
}
# C-CLEAN covers the code that runs and nothing else, so git refreshes (re-hashes) no denylisted file.
CLEAN_PATHSPECS = ("nd-unfolding", AMENDA)
# the four real fine-ratio rho files (README, A0-N items): a synthetic fine ratio naming one is refused like a real one
REAL_RHO = {
    "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz": "124e726163b38d24735bacfc67e2d88bec1e47634dc5d294f6460fe4223efb8b",
    "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_mec-F.npz": "2945a15a54dcf71f7ff495555f3cd0efb6c486232c2ddc18d6bbad46579e09b3",
    "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-nuwro_cv-F.npz": "c5e10bd0edf70b8aced95ab8214630998fd1c903683570be30b85e25c12637fd",
    "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-gibuu_cv-F.npz": "d8f52112b010e5adb6a56fa4aa3629b4c98ab62a1cea3b4190af77c3ac33491b",
}
PATCHES = ("fd_1b_toys.truth_model", "fd_1b_toys.experiment", "fd_1b_toys.half_truth", "s5n_pseudo.truth_weight",
           "s5n_pseudo.TRUTHS")


def canon_bytes(ratio: dict) -> bytes:
    return json.dumps(ratio, sort_keys=True).encode()


def canon(ratio: dict | None) -> str | None:
    """The canonical sha256 of a ratio's content (key order and whitespace do not matter)."""
    return None if ratio is None else hashlib.sha256(canon_bytes(ratio)).hexdigest()


class Ratio:
    """A bound ratio: its truth, canonical bytes, file sha256 (fd_f0_regrade's pin, or "synthetic") and manifest path.
    Immutable and initialised once: `data` is a fresh parse of the canonical bytes on every access."""
    __slots__ = ("truth", "blob", "sha256", "path", "canon")

    def __init__(self, truth: str, blob: bytes, sha256: str, path: str | None):
        try:
            object.__getattribute__(self, "truth")
        except AttributeError:
            pass
        else:
            raise Refusal("Ratio is immutable: an initialised Ratio cannot be re-initialised")
        object.__setattr__(self, "truth", truth)
        object.__setattr__(self, "blob", bytes(blob))
        object.__setattr__(self, "sha256", sha256)
        object.__setattr__(self, "path", path)
        object.__setattr__(self, "canon", hashlib.sha256(blob).hexdigest())

    def __setattr__(self, *a):
        raise AttributeError("Ratio is immutable")

    @property
    def data(self) -> dict:
        return json.loads(self.blob)

    @property
    def synthetic(self) -> bool:
        return self.path is None


class _Seal:
    """What open_bound() or synthetic() recorded for a Ratio when it made it: the authority adapted() uses."""
    __slots__ = ("ratio", "truth", "blob", "canon", "path", "commit", "schema")

    def __init__(self, ratio: Ratio, commit: str | None):
        for k, v in (("ratio", ratio), ("truth", ratio.truth), ("blob", ratio.blob), ("canon", ratio.canon),
                     ("path", ratio.path), ("commit", commit), ("schema", json.loads(ratio.blob).get("schema"))):
            object.__setattr__(self, k, v)

    def __setattr__(self, *a):
        raise AttributeError("a seal record is immutable")


_SEALED: dict[int, _Seal] = {}       # id -> seal record, for every Ratio open_bound() created
_SYNTHETIC: dict[int, _Seal] = {}    # id -> seal record, for every Ratio synthetic() created (harness only)


def synthetic(truth: str, data: dict) -> Ratio:
    """A labelled synthetic ratio (harness only); adapted() refuses it unless allow_synthetic=True."""
    r = Ratio(truth, canon_bytes(data), "synthetic", None)
    _SYNTHETIC[id(r)] = _Seal(r, None)
    return r


def _regrade_values(a0l_src: bytes, regrade_src: str):
    """fd_f0_regrade's TRUTHS/RATIO/HYP from its verified source, by A0-L's fail-closed AST evaluator compiled from
    a0l.py's verified bytes: only the definitions a0l.EVALUATOR names are compiled (no other line of a0l.py runs)."""
    names = ("REGRADE_NAMES", "Regrade", "_changes", "_ast_value", "regrade_values")
    picked = {}
    for node in ast.parse(a0l_src).body:
        name = node.name if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else (
            node.targets[0].id if isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name) else None)
        if name in names:
            if name in picked:
                raise Refusal(f"a0l.py defines the evaluator's {name} twice")
            picked[name] = node
    if set(picked) != set(names):
        raise Refusal(f"a0l.py's verified bytes lack the evaluator's {sorted(set(names) - set(picked))}")
    module = ast.Module(body=[picked[n] for n in names], type_ignores=[])
    ns = {"__name__": "a0l_evaluator", "ast": ast, "Refusal": Refusal}
    exec(compile(module, "a0l.py (verified bytes)", "exec", flags=__future__.annotations.compiler_flag,
                 dont_inherit=True), ns)
    return ns["regrade_values"](regrade_src)


def pin_of(truth: str, regrade) -> str | None:
    """The truth's ratio pin, from fd_f0_regrade's verified values (None for nominal)."""
    entry = {t["name"]: t for t in regrade.TRUTHS}[truth]
    if "ident" in entry:
        return entry["ident"]["eavail_ratio_sha256"]
    if "d16" in entry:
        return regrade.HYP[entry["d16"]]
    if truth == "closure_nuwro":       # package v2.3: its ratio is committed (manifest v2.3) and read by adapter III
        return regrade.RATIO["closure_nuwro"]
    raise Refusal(f"{truth}: no committed ratio pin")


def check_adapters(adapters) -> tuple:
    """The adapters, materialised once, each refused unless it is the known adapter module itself."""
    adapters = tuple(adapters)
    names = [getattr(a, "NAME", None) for a in adapters]
    if len(set(names)) != len(names):
        raise Refusal(f"an adapter is enabled twice: {names}")
    for a in adapters:
        k = KNOWN_ADAPTERS.get(getattr(a, "NAME", None))
        if k is None or tuple(a.TRUTHS) != k["truths"] or tuple(a.SCHEMAS) != k["schemas"] or dict(a.CODE_PINS) != k["pins"]:
            raise Refusal(f"adapter {getattr(a, 'NAME', None)!r} does not match the core's table of known adapters")
        mod = k["module"]
        if not isinstance(a, types.ModuleType) or sys.modules.get(mod) is not a \
                or Path(a.__file__).resolve() != HERE / f"{mod}.py":
            raise Refusal(f"adapter {a.NAME!r} is not the module {mod} loaded from {HERE / (mod + '.py')}")
        for fn in ("model_for", "install"):
            f = getattr(a, fn, None)
            if not isinstance(f, types.FunctionType) or f.__module__ != mod \
                    or Path(f.__code__.co_filename).resolve() != HERE / f"{mod}.py":
                raise Refusal(f"adapter {a.NAME!r}: {fn} is not {mod}'s own function")
    return adapters


def check_modules(adapters) -> None:
    """Executable code must come from its pinned repository path, and every loaded module whose file lies in the
    repository must be tracked (an untracked file escapes C-CLEAN)."""
    mods = {"nd-unfolding/fd_1b_toys.py": fd_1b_toys, "nd-unfolding/s5n_pseudo.py": s5n_pseudo, READSET: readset}
    if any(a.NAME == "II" for a in adapters):
        ii = next(a for a in adapters if a.NAME == "II")
        if ii.s5p_truths is not sys.modules.get("s5p_truths"):
            raise Refusal("adapter II's s5p_truths is not the loaded s5p_truths module")
        mods["nd-unfolding/s5p_truths.py"] = ii.s5p_truths
    if any(a.NAME == "III" for a in adapters):
        iii = next(a for a in adapters if a.NAME == "III")
        if iii.pvl_lib is not sys.modules.get("pvl_lib"):
            raise Refusal("adapter III's pvl_lib is not the loaded pvl_lib module")
        mods["nd-unfolding/pv-ladder/pvl_lib.py"] = iii.pvl_lib
    for rel, mod in mods.items():
        if Path(mod.__file__).resolve() != (REPO / rel).resolve():
            raise Refusal(f"{mod.__name__} was imported from {mod.__file__}, not its pinned path {rel}")
    if not TEST_COPY and HERE != (REPO / AMENDA / "adapters").resolve():
        raise Refusal(f"the adapter core runs from {HERE}, not the repository's amendA/adapters")
    inside = repo_module_files()
    untracked = sorted(set(inside) - readset.tracked(REPO, inside))
    if untracked:
        raise Refusal(f"loaded from untracked repository files: {untracked}")


def repo_module_files() -> list:
    """The repository-relative files of every loaded module that lies in the repository."""
    root, inside = REPO.resolve(), set()
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if f:
            p = Path(f).resolve()
            if p.is_relative_to(root):
                inside.add(p.relative_to(root).as_posix())
    return sorted(inside)


def clean_pathspecs() -> tuple:
    """C-CLEAN's pathspecs: the running-code directories, plus every loaded repository module file outside them (a
    dirty transitive module is caught; git refreshes nothing else)."""
    extra = [rel for rel in repo_module_files() if not any(rel == ps or rel.startswith(ps + "/") for ps in CLEAN_PATHSPECS)]
    return CLEAN_PATHSPECS + tuple(extra)


class BoundSet(dict):
    """truth -> Ratio (None for nominal), with the read log and the commit of the ReadSet that loaded them."""
    read_set: list
    commit: str


def scope_pins(adapters) -> dict:
    """The code pins for these enabled adapters: the core's own, each adapter's code pins, and each adapter's file."""
    pins = dict(CODE_PINS)
    for a in adapters:
        pins.update(KNOWN_ADAPTERS[a.NAME]["pins"])
        pins[KNOWN_ADAPTERS[a.NAME]["file"]] = KNOWN_ADAPTERS[a.NAME]["sha256"]
    return pins


def open_bound(truths, adapters=()) -> BoundSet:
    """Load the named truths' ratios by pin from the manifest at HEAD, after checking every pinned code file."""
    adapters = check_adapters(adapters)
    if not readset.clean(REPO, clean_pathspecs()):
        raise Refusal("C-CLEAN: the tree has uncommitted changes to tracked files")
    check_modules(adapters)
    pins = scope_pins(adapters)
    rs = readset.ReadSet(REPO, readset.head(REPO), {readset.MANIFEST_REL, *pins})
    text = {rel: rs.read_pinned(rel, want) for rel, want in pins.items()}
    regrade = _regrade_values(text[A0L], text[REGRADE].decode())
    manifest = rs.load_manifest(MANIFEST_SHA256)
    schemas = {t: NATIVE_SCHEMAS for t in NATIVE}
    for a in adapters:
        schemas.update({t: KNOWN_ADAPTERS[a.NAME]["schemas"] for t in KNOWN_ADAPTERS[a.NAME]["truths"]})
    out = BoundSet()
    for t in truths:
        if t not in schemas:
            raise Refusal(f"{t}: no enabled adapter or native route ({[a.NAME for a in adapters]})")
        if t == "nominal":
            out[t] = None
            continue
        if t not in manifest:
            raise Refusal(f"{t}: not in the ratio manifest")
        rel, msha = manifest[t]
        pin = pin_of(t, regrade)
        if msha != pin:
            raise Refusal(f"{t}: the manifest's sha256 {msha} is not fd_f0_regrade's pin {pin}")
        data = json.loads(rs.read_pinned(rel, pin))
        if data.get("schema") not in schemas[t]:
            raise Refusal(f"{t}: schema {data.get('schema')} is not {schemas[t]}")
        r = Ratio(t, canon_bytes(data), pin, rel)
        _SEALED[id(r)] = _Seal(r, rs.commit)
        out[t] = r
    if not readset.clean(REPO, clean_pathspecs()) or readset.head(REPO) != rs.commit:
        raise Refusal("C-CLEAN: the tree or HEAD changed during open_bound")
    out.read_set, out.commit = list(rs.log), rs.commit
    return out


_LOCK = threading.Lock()
_OWNER: list = [None]
_ACTIVE: list = [None]   # the open scope's token


def _check_live(token) -> None:
    if _ACTIVE[0] is not token:
        raise Refusal("adapted(): this scope has ended (a stale Session or wrapper)")
    if threading.get_ident() != _OWNER[0]:
        raise Refusal("adapted(): called from a thread other than the one that opened the scope (single-threaded use only)")


class _Snapshot:
    """The bound set at entry, as the seal records' canonical bytes in a read-only store; each read is a fresh parse
    whose canonical sha256 is re-checked."""
    __slots__ = ("_nominal", "_store")

    def __init__(self, entries: dict, nominal: bool):
        object.__setattr__(self, "_nominal", nominal)
        object.__setattr__(self, "_store", types.MappingProxyType(dict(entries)))

    def __setattr__(self, *a):
        raise AttributeError("the snapshot is read-only")

    def truths(self) -> tuple:
        return tuple(self._store)

    def canons(self) -> frozenset:
        return frozenset(c for c, _ in self._store.values())

    def _entry(self, truth: str) -> tuple:
        if truth not in self._store:
            raise Refusal(f"{truth} is not bound in this scope")
        return self._store[truth]

    def payload(self, truth: str) -> dict:
        want, blob = self._entry(truth)
        data = json.loads(blob)
        if canon(data) != want:
            raise Refusal(f"{truth}: the snapshot's payload no longer matches its canonical sha256")
        return data

    def check_pair(self, truth: str, ratio) -> dict | None:
        """Refuse an unbound (truth, ratio) pair; return the snapshot's fresh payload to pass on."""
        if truth == "nominal":
            if not self._nominal:
                raise Refusal("nominal is not bound in this scope")
            if ratio is not None:
                raise Refusal("nominal takes no ratio")
            return None
        if canon(ratio) != self._entry(truth)[0]:
            raise Refusal(f"{truth}: the ratio passed is not its bound ratio")
        return self.payload(truth)


class Session:
    """The checked call path for one adapted() scope: the bound ratio is supplied from the snapshot, never by the caller."""

    def __init__(self, token, snap: _Snapshot):
        self._token, self._snap = token, snap

    def ratio(self, truth: str) -> dict | None:
        _check_live(self._token)
        if truth == "nominal":
            return self._snap.check_pair("nominal", None)
        return self._snap.payload(truth)

    def experiment(self, mode, d, seed, inputs, bkg, truth, bank, det_dir, cache):
        return fd_1b_toys.experiment(mode, d, seed, inputs, bkg, truth, self.ratio(truth), bank, det_dir, cache)

    def half_truth(self, seed, inputs, truth):
        return fd_1b_toys.half_truth(seed, inputs, truth, self.ratio(truth))

    def truth_weight(self, truth, inputs):
        r = self.ratio(truth)
        name, amplitude = fd_1b_toys.truth_model(truth)
        return s5n_pseudo.truth_weight(name, inputs, amplitude, r)


def _seal_of(t: str, r, allow_synthetic: bool) -> _Seal:
    """The seal record of a bound Ratio, refused unless it is sealed, for this truth, and unchanged since sealing."""
    if not isinstance(r, Ratio):
        raise Refusal(f"{t}: not a Ratio bound to {t}")
    rec = _SYNTHETIC.get(id(r)) if r.path is None else _SEALED.get(id(r))
    if r.path is None:
        if not allow_synthetic:
            raise Refusal(f"{t}: a synthetic ratio outside the harness")
        if rec is None or rec.ratio is not r:
            raise Refusal(f"{t}: a synthetic Ratio not made by synthetic()")
    elif rec is None or rec.ratio is not r:
        raise Refusal(f"{t}: a Ratio not sealed by open_bound()")
    if (r.truth, r.blob, r.canon, r.path) != (rec.truth, rec.blob, rec.canon, rec.path):
        raise Refusal(f"{t}: the Ratio has changed since it was sealed")
    if rec.truth != t:
        raise Refusal(f"{t}: not a Ratio bound to {t}")
    return rec


@contextlib.contextmanager
def adapted(bound: dict, adapters=(), allow_synthetic: bool = False, external_npz: str | None = None):
    """Install the enabled adapters for the bound truths and yield a Session; restore every patched attribute on exit,
    normal or not, then check C-CLEAN and HEAD (on an exception too). SINGLE-THREADED USE ONLY: re-entry and nesting are
    refused, as are calls from another thread or from a Session whose scope has ended."""
    adapters = check_adapters(adapters)
    entries = tuple(bound.items())        # the caller's mapping is read exactly once
    route = {t: None for t in NATIVE}
    for a in adapters:
        route.update({t: a for t in KNOWN_ADAPTERS[a.NAME]["truths"]})
    seals, nominal = {}, False
    for t, r in entries:
        if t not in route:
            raise Refusal(f"{t} needs an adapter that is not enabled ({[a.NAME for a in adapters]})")
        if t == "nominal":
            if r is not None:
                raise Refusal("nominal takes no ratio")
            nominal = True
            continue
        rec = _seal_of(t, r, allow_synthetic)
        if rec.schema == FINE_SCHEMA and external_npz != "A0-N":
            if rec.path is not None:
                raise Refusal(f"{t}: a real fine ratio reads a pscratch npz outside readset; pass external_npz='A0-N'")
            npz = json.loads(rec.blob).get("rho_npz") or {}
            path = npz.get("path")
            if (isinstance(path, str) and os.path.normpath(path) in REAL_RHO) or npz.get("sha256") in REAL_RHO.values():
                raise Refusal(f"{t}: a synthetic fine ratio names a real pscratch rho file; pass external_npz='A0-N'")
        seals[t] = rec
    commits = {rec.commit for rec in seals.values() if rec.commit is not None}
    if len(commits) > 1:
        raise Refusal(f"the bound ratios were read from different commits: {sorted(commits)}")
    if not readset.clean(REPO, clean_pathspecs()):
        raise Refusal("C-CLEAN: the tree has uncommitted changes to tracked files (scope entry)")
    entry_head = readset.head(REPO)
    if commits and entry_head not in commits:
        raise Refusal("C-HEAD: HEAD is not the commit open_bound read (scope entry)")
    if not seals and not (isinstance(bound, BoundSet) and getattr(bound, "commit", None) == entry_head):
        raise Refusal("C-HEAD: a scope with no sealed ratio needs the BoundSet open_bound returned, at the entry HEAD")
    check_modules(adapters)
    rs = readset.ReadSet(REPO, entry_head, scope_pins(adapters))
    for rel, want in scope_pins(adapters).items():       # this scope's enabled code, verified at the entry HEAD
        rs.read_pinned(rel, want)
    if getattr(s5n_pseudo.truth_weight, "_s5p_truths", False):     # for ANY scope: s5p's dispatch is never pre-installed
        raise Refusal("adapted(): s5p_truths' dispatch is already installed before the scope (run each scope in a "
                      "fresh process)")
    if getattr(s5n_pseudo.truth_weight, "_pvl_truth", False):      # nor adapter III's
        raise Refusal("adapted(): the pvl_ratio dispatch is already installed before the scope")
    snap = _Snapshot({t: (rec.canon, rec.blob) for t, rec in seals.items()}, nominal)
    table = {t: route[t].model_for(snap.payload(t)) for t in snap.truths() if route.get(t) is not None}
    bound_truths = frozenset(snap.truths()) | ({"nominal"} if nominal else frozenset())
    if not _LOCK.acquire(blocking=False):
        raise Refusal("adapted(): a scope is already open (re-entry and nesting are refused; single-threaded use only)")
    token = object()
    saved = (fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth, s5n_pseudo.truth_weight,
             s5n_pseudo.TRUTHS)
    orig_model, orig_exp, orig_half = saved[0], saved[1], saved[2]
    _OWNER[0], _ACTIVE[0] = threading.get_ident(), token
    failure = None
    try:
        for a in adapters:
            a.install()

        def truth_model(truth: str) -> tuple[str, float]:
            _check_live(token)
            if truth not in bound_truths:
                raise Refusal(f"truth_model: {truth} is not bound in this scope")
            return table[truth] if truth in table else orig_model(truth)

        def experiment(mode, d, seed, inputs, bkg, truth, ratio, bank, det_dir, cache):
            _check_live(token)
            return orig_exp(mode, d, seed, inputs, bkg, truth, snap.check_pair(truth, ratio), bank, det_dir, cache)

        def half_truth(seed, inputs, truth, ratio):
            _check_live(token)
            return orig_half(seed, inputs, truth, snap.check_pair(truth, ratio))

        installed = s5n_pseudo.truth_weight
        if any(a.NAME in ("II", "III") for a in adapters):   # adapter II's or III's dispatch: check its direct callers too
            canons = snap.canons()

            def truth_weight(name, inputs, amplitude, ratio):
                _check_live(token)
                if ratio is None and not nominal:
                    raise Refusal("truth_weight: nominal is not bound in this scope")
                if ratio is not None and canon(ratio) not in canons:
                    raise Refusal("truth_weight: the ratio passed is not one of this scope's bound ratios")
                return installed(name, inputs, amplitude, ratio)
            truth_weight._s5p_truths = getattr(installed, "_s5p_truths", False)
            truth_weight._pvl_truth = getattr(installed, "_pvl_truth", False)
            s5n_pseudo.truth_weight = truth_weight

        fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth = truth_model, experiment, half_truth
        yield Session(token, snap)
    except BaseException as e:
        failure = e
        raise
    finally:
        other_thread = threading.get_ident() != _OWNER[0]
        fd_1b_toys.truth_model = saved[0]
        fd_1b_toys.experiment = saved[1]
        fd_1b_toys.half_truth = saved[2]
        s5n_pseudo.truth_weight = saved[3]
        s5n_pseudo.TRUTHS = saved[4]
        _OWNER[0], _ACTIVE[0] = None, None
        _LOCK.release()
        if not readset.clean(REPO, clean_pathspecs()):
            raise Refusal("C-CLEAN: the tree changed during the scope (scope exit)") from failure
        if readset.head(REPO) != entry_head:
            raise Refusal("C-HEAD: HEAD moved during the scope (scope exit)") from failure
        check_modules(adapters)            # modules imported lazily inside the scope are checked too
        if other_thread:
            raise Refusal("adapted(): the scope was exited from a thread other than the one that opened it "
                          "(restored and checked; single-threaded use only)") from failure
