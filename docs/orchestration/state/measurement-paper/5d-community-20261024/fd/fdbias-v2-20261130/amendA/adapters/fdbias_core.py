"""FDBIAS Amendment A adapter package v2.1: the common core (adapter_i.py and adapter_ii.py plug into it; it imports
neither, and never s5p_truths). Nothing it imports is edited.

- Reads: every input goes through amendA/manifest/readset.py (one fixed commit, allowlist + denylist, a read log). The
  ratio files are the manifest's. Each is loaded by fd_f0_regrade's own pin (taken from fd_f0_regrade's verified bytes
  by A0-L's fail-closed AST evaluator, never from an import) and parsed from the bytes that were hashed.
- Adapters: only the two known adapters, by NAME, with the core's own table of their truths, schemas and code pins (an
  adapter module cannot widen the allowlist).
- Provenance: open_bound() seals each Ratio it creates. adapted() accepts only sealed Ratios (or, with
  allow_synthetic=True, ratios sealed by synthetic(), for the harness). A Ratio built by hand is refused.
- Snapshot: at entry, adapted() takes an immutable snapshot (canonical JSON bytes) of the bound set. Every call parses a
  fresh payload from it and re-checks its canonical sha256, so no caller object or later edit reaches the driver.
- Checked call path: inside the scope, fd_1b_toys.experiment and fd_1b_toys.half_truth refuse any (truth, ratio) pair
  that is not the bound one: nominal must be bound and come with None, and every other truth with exactly its bound
  ratio (by canonical sha256). They then pass the snapshot's fresh payload on, never the caller's object. Session
  supplies the ratio itself.
- SINGLE-THREADED USE ONLY: the patches are process-global.
  - adapted() refuses re-entry and nesting from any thread.
  - The wrappers, the replacement truth_model and every Session method refuse calls from a thread other than the
    opener's, and refuse calls from a Session whose scope has ended.
  - A `from fd_1b_toys import experiment` (or truth_model) taken BEFORE entry keeps the unchecked original. One taken
    INSIDE the scope keeps the wrapper after exit, where it refuses. Import modules, never their attributes. For
    parallel work, use separate processes.
- Executable code: fd_1b_toys, s5n_pseudo (and, for adapter II, s5p_truths) must be imported from their pinned repository
  paths, and the tracked tree must be clean at open_bound, at scope entry and at scope exit. That is the limit of the
  guarantee for code that runs: the running code is the worktree's, which equals the pinned blobs while clean.
- Fine ratios: their rho arrays are pscratch npz files that s5p_truths.load_fine_rho reads directly (hash, then reopen),
  outside readset. adapted() refuses a real (non-synthetic) fine ratio unless external_npz="A0-N", which states that the
  caller is leaving readset's guarantee (NERSC, under A0-N).

Patches made by adapted(), in this process only, and restored on exit whether normal or not (PATCHES):
  fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth; s5n_pseudo.truth_weight and s5n_pseudo.TRUTHS
  (by s5p_truths.install, only if adapter II is enabled). fd_1b_toys.run's native install (s5e_candidate.install) is
  not this package's.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
# FDBIAS_TRUTHS_REPO (mutant runner only) points copies of these files, kept outside the repository, at the repository.
REPO = Path(os.environ.get("FDBIAS_TRUTHS_REPO") or subprocess.run(
    ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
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
MANIFEST_SHA256 = "c44a1d7544c0368dedbce48e031b10c3f201c0d3e88462680aaed5a6ef0b4f29"
REGRADE = "nd-unfolding/fd_f0_regrade.py"
CODE_PINS = {
    "nd-unfolding/fd_1b_toys.py": "869a65c3bcce1a3b56ecd197ecdf3b6cf2741e0611f91b582c3064f67967bc08",
    "nd-unfolding/s5n_pseudo.py": "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c",
    REGRADE: "0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2",
    "nd-unfolding/s5e_candidate.py": "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7",
    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",
    f"{AMENDA}/manifest/readset.py": "7312bf5e5465e70262583eeda9d300c00937fb2e4c4c102669ccf8b5a6458a59",
    f"{AMENDA}/a0l/a0l.py": "62987578d20e485a8bb4c9d5b44acfe74ef70736254c6f0d510138072fa80f47",
}
# the only adapters, by NAME (an adapter module must match this table exactly)
KNOWN_ADAPTERS = {
    "I": {"truths": ("W1", "stage0c_gibuu"), "schemas": ("s5n-eavail-ratio/1",), "pins": {}},
    "II": {"truths": ("A7_mnvtune", "A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu"),
           "schemas": ("s5p-coarse-ratio/1", "s5p-fine-ratio/1"),
           "pins": {"nd-unfolding/s5p_truths.py": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913"}},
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
    Immutable: `data` is a fresh parse of the canonical bytes on every access."""
    __slots__ = ("truth", "blob", "sha256", "path", "canon")

    def __init__(self, truth: str, blob: bytes, sha256: str, path: str | None):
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


_SEALED: dict[int, Ratio] = {}       # id -> Ratio, for every Ratio open_bound() created
_SYNTHETIC: dict[int, Ratio] = {}    # id -> Ratio, for every Ratio synthetic() created (harness only)


def synthetic(truth: str, data: dict) -> Ratio:
    """A labelled synthetic ratio (harness only); adapted() refuses it unless allow_synthetic=True."""
    r = Ratio(truth, canon_bytes(data), "synthetic", None)
    _SYNTHETIC[id(r)] = r
    return r


def _regrade_values(src: str):
    """fd_f0_regrade's TRUTHS/RATIO/HYP from its verified source, by A0-L's fail-closed AST evaluator (no import)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("a0l_for_core", REPO / AMENDA / "a0l" / "a0l.py")
    a0l = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(a0l)
    return a0l.regrade_values(src)


def pin_of(truth: str, regrade) -> str | None:
    """The truth's ratio pin, from fd_f0_regrade's verified values (None for nominal)."""
    entry = {t["name"]: t for t in regrade.TRUTHS}[truth]
    if "ident" in entry:
        return entry["ident"]["eavail_ratio_sha256"]
    if "d16" in entry:
        return regrade.HYP[entry["d16"]]
    raise Refusal(f"{truth}: no committed ratio pin (closure_nuwro's ratio is read by A0-N)")


def check_adapters(adapters) -> None:
    names = [getattr(a, "NAME", None) for a in adapters]
    if len(set(names)) != len(names):
        raise Refusal(f"an adapter is enabled twice: {names}")
    for a in adapters:
        k = KNOWN_ADAPTERS.get(getattr(a, "NAME", None))
        if k is None or tuple(a.TRUTHS) != k["truths"] or tuple(a.SCHEMAS) != k["schemas"] or dict(a.CODE_PINS) != k["pins"]:
            raise Refusal(f"adapter {getattr(a, 'NAME', None)!r} does not match the core's table of known adapters")


def check_modules(adapters) -> None:
    """Executable code must come from its pinned repository path (not another sys.path entry or a stale copy)."""
    mods = {"nd-unfolding/fd_1b_toys.py": fd_1b_toys, "nd-unfolding/s5n_pseudo.py": s5n_pseudo}
    if any(a.NAME == "II" for a in adapters):
        import s5p_truths
        mods["nd-unfolding/s5p_truths.py"] = s5p_truths
    for rel, mod in mods.items():
        if Path(mod.__file__).resolve() != (REPO / rel).resolve():
            raise Refusal(f"{mod.__name__} was imported from {mod.__file__}, not its pinned path {rel}")


class BoundSet(dict):
    """truth -> Ratio (None for nominal), with the read log of the ReadSet that loaded them."""
    read_set: list


def open_bound(truths, adapters=()) -> BoundSet:
    """Load the named truths' ratios by pin from the manifest at HEAD, after checking every pinned code file."""
    check_adapters(adapters)
    if not readset.clean(REPO):
        raise Refusal("C-CLEAN: the tree has uncommitted changes to tracked files")
    check_modules(adapters)
    pins = dict(CODE_PINS)
    for a in adapters:
        pins.update(KNOWN_ADAPTERS[a.NAME]["pins"])
    rs = readset.ReadSet(REPO, readset.head(REPO), {readset.MANIFEST_REL, *pins})
    text = {rel: rs.read_pinned(rel, want) for rel, want in pins.items()}
    regrade = _regrade_values(text[REGRADE].decode())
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
        _SEALED[id(r)] = r
        out[t] = r
    out.read_set = list(rs.log)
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
    """The bound set at entry, as canonical bytes; each read is a fresh parse whose canonical sha256 is re-checked."""

    def __init__(self, bound: dict):
        self.nominal = "nominal" in bound
        self.store = {t: (r.canon, r.blob) for t, r in bound.items() if r is not None}

    def payload(self, truth: str) -> dict:
        want, blob = self.store[truth]
        data = json.loads(blob)
        if canon(data) != want:
            raise Refusal(f"{truth}: the snapshot's payload no longer matches its canonical sha256")
        return data

    def check_pair(self, truth: str, ratio) -> dict | None:
        """Refuse an unbound (truth, ratio) pair; return the snapshot's fresh payload to pass on."""
        if truth == "nominal":
            if not self.nominal:
                raise Refusal("nominal is not bound in this scope")
            if ratio is not None:
                raise Refusal("nominal takes no ratio")
            return None
        if truth not in self.store:
            raise Refusal(f"{truth} is not bound in this scope")
        if canon(ratio) != self.store[truth][0]:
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
        if truth not in self._snap.store:
            raise Refusal(f"{truth} is not bound in this scope")
        return self._snap.payload(truth)

    def experiment(self, mode, d, seed, inputs, bkg, truth, bank, det_dir, cache):
        return fd_1b_toys.experiment(mode, d, seed, inputs, bkg, truth, self.ratio(truth), bank, det_dir, cache)

    def half_truth(self, seed, inputs, truth):
        return fd_1b_toys.half_truth(seed, inputs, truth, self.ratio(truth))

    def truth_weight(self, truth, inputs):
        r = self.ratio(truth)
        name, amplitude = fd_1b_toys.truth_model(truth)
        return s5n_pseudo.truth_weight(name, inputs, amplitude, r)


@contextlib.contextmanager
def adapted(bound: dict, adapters=(), allow_synthetic: bool = False, external_npz: str | None = None):
    """Install the enabled adapters for the bound truths and yield a Session; restore every patched attribute on exit,
    normal or not. SINGLE-THREADED USE ONLY: re-entry and nesting are refused, as are calls from another thread or from
    a Session whose scope has ended."""
    check_adapters(adapters)
    route = {t: None for t in NATIVE}
    for a in adapters:
        route.update({t: a for t in KNOWN_ADAPTERS[a.NAME]["truths"]})
    for t, r in bound.items():
        if t not in route:
            raise Refusal(f"{t} needs an adapter that is not enabled ({[a.NAME for a in adapters]})")
        if t == "nominal":
            if r is not None:
                raise Refusal("nominal takes no ratio")
            continue
        if not isinstance(r, Ratio) or r.truth != t:
            raise Refusal(f"{t}: not a Ratio bound to {t}")
        if r.synthetic:
            if not allow_synthetic:
                raise Refusal(f"{t}: a synthetic ratio outside the harness")
            if _SYNTHETIC.get(id(r)) is not r:
                raise Refusal(f"{t}: a synthetic Ratio not made by synthetic()")
        elif _SEALED.get(id(r)) is not r:
            raise Refusal(f"{t}: a Ratio not sealed by open_bound()")
        if not r.synthetic and r.data.get("schema") == FINE_SCHEMA and external_npz != "A0-N":
            raise Refusal(f"{t}: a real fine ratio reads a pscratch npz outside readset; pass external_npz='A0-N'")
    if not readset.clean(REPO):
        raise Refusal("C-CLEAN: the tree has uncommitted changes to tracked files (scope entry)")
    check_modules(adapters)
    snap = _Snapshot(bound)
    table = {t: route[t].model_for(snap.payload(t)) for t in snap.store if route.get(t) is not None}
    if not _LOCK.acquire(blocking=False):
        raise Refusal("adapted(): a scope is already open (re-entry and nesting are refused; single-threaded use only)")
    token = object()
    saved = (fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth, s5n_pseudo.truth_weight,
             s5n_pseudo.TRUTHS)
    orig_model, orig_exp, orig_half = saved[0], saved[1], saved[2]
    _OWNER[0], _ACTIVE[0] = threading.get_ident(), token
    ok = False
    try:
        for a in adapters:
            a.install()

        def truth_model(truth: str) -> tuple[str, float]:
            _check_live(token)
            return table[truth] if truth in table else orig_model(truth)

        def experiment(mode, d, seed, inputs, bkg, truth, ratio, bank, det_dir, cache):
            _check_live(token)
            return orig_exp(mode, d, seed, inputs, bkg, truth, snap.check_pair(truth, ratio), bank, det_dir, cache)

        def half_truth(seed, inputs, truth, ratio):
            _check_live(token)
            return orig_half(seed, inputs, truth, snap.check_pair(truth, ratio))

        fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth = truth_model, experiment, half_truth
        yield Session(token, snap)
        ok = True
    finally:
        fd_1b_toys.truth_model = saved[0]
        fd_1b_toys.experiment = saved[1]
        fd_1b_toys.half_truth = saved[2]
        s5n_pseudo.truth_weight = saved[3]
        s5n_pseudo.TRUTHS = saved[4]
        _OWNER[0], _ACTIVE[0] = None, None
        _LOCK.release()
    if ok and not readset.clean(REPO):
        raise Refusal("C-CLEAN: the tree changed during the scope (scope exit)")
