"""FDBIAS Amendment A adapter package v2: the common core (adapter_i.py and adapter_ii.py plug into it; it imports
neither, and never s5p_truths). Nothing it imports is edited.

- Reads: every input through amendA/manifest/readset.py (one fixed commit, allowlist + denylist, a read log). The
  ratio files are the manifest's; each is loaded by fd_f0_regrade's own pin and parsed from the bytes that were hashed.
- Binding: ``open_bound(truths, adapters)`` returns a BoundSet, mapping each truth to its Ratio (data, sha256, path).
- Checked call path: ``adapted(bound, adapters)`` is a context manager. Inside it, fd_1b_toys.experiment and
  fd_1b_toys.half_truth refuse any (truth, ratio) pair that is not the bound one: nominal must come with None, and every
  other truth with exactly its bound ratio (compared by canonical sha256). A truth not bound in the scope is refused.
- SINGLE-THREADED USE ONLY. The patches are process-global. adapted() refuses re-entry and nesting (from any thread),
  and the wrappers refuse calls from a thread other than the one that entered. A ``from fd_1b_toys import experiment``
  (or truth_model) taken while a scope is open keeps the patched object after the scope ends: import modules, never
  their attributes. For parallel work, use separate processes, each opening its own scope.

Patches made by adapted(), in this process only, and restored on exit, whether normal or not (PATCHES):
  fd_1b_toys.truth_model   a lookup that answers the adapted truths and delegates every other truth to the original;
  fd_1b_toys.experiment    the (truth, ratio) binding check, then the original, unchanged;
  fd_1b_toys.half_truth    the same check, then the original, unchanged;
  s5n_pseudo.truth_weight  wrapped by s5p_truths.install, only if adapter_ii is enabled;
  s5n_pseudo.TRUTHS        extended by s5p_truths.install, only if adapter_ii is enabled.
fd_1b_toys.run's native install (s5e_candidate.install, which adds ratio_nd) is not this package's.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import subprocess
import sys
import threading
from dataclasses import dataclass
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
import fd_f0_regrade  # noqa: E402
import readset  # noqa: E402
import s5n_pseudo  # noqa: E402

Refusal = readset.Refusal
NATIVE = ("nominal", "W2", "W3")
NATIVE_SCHEMAS = ("s5e-shape-ratio/1",)
MANIFEST_SHA256 = "c44a1d7544c0368dedbce48e031b10c3f201c0d3e88462680aaed5a6ef0b4f29"
CODE_PINS = {
    "nd-unfolding/fd_1b_toys.py": "869a65c3bcce1a3b56ecd197ecdf3b6cf2741e0611f91b582c3064f67967bc08",
    "nd-unfolding/s5n_pseudo.py": "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c",
    "nd-unfolding/fd_f0_regrade.py": "0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2",
    "nd-unfolding/s5e_candidate.py": "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7",
    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",
    f"{AMENDA}/manifest/readset.py": "7312bf5e5465e70262583eeda9d300c00937fb2e4c4c102669ccf8b5a6458a59",
}
PATCHES = ("fd_1b_toys.truth_model", "fd_1b_toys.experiment", "fd_1b_toys.half_truth", "s5n_pseudo.truth_weight",
           "s5n_pseudo.TRUTHS")


def canon(ratio: dict | None) -> str | None:
    """The canonical sha256 of a ratio's content (key order and whitespace do not matter)."""
    return None if ratio is None else hashlib.sha256(json.dumps(ratio, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class Ratio:
    truth: str
    data: dict
    sha256: str          # the file's sha256 (fd_f0_regrade's pin), or "synthetic"
    path: str | None     # the manifest path, or None for a synthetic ratio
    canon: str

    @property
    def synthetic(self) -> bool:
        return self.path is None


def synthetic(truth: str, data: dict) -> Ratio:
    """A labelled synthetic ratio (harness only); adapted() refuses it unless allow_synthetic=True."""
    return Ratio(truth, data, "synthetic", None, canon(data))


def pin_of(truth: str) -> str | None:
    """The truth's ratio pin, from fd_f0_regrade's own record (None for nominal)."""
    entry = {t["name"]: t for t in fd_f0_regrade.TRUTHS}[truth]
    if "ident" in entry:
        return entry["ident"]["eavail_ratio_sha256"]
    if "d16" in entry:
        return fd_f0_regrade.HYP[entry["d16"]]
    raise Refusal(f"{truth}: no committed ratio pin (closure_nuwro's ratio is read by A0-N)")


class BoundSet(dict):
    """truth -> Ratio (None for nominal), with the read log of the ReadSet that loaded them."""
    read_set: list


def open_bound(truths, adapters=()) -> BoundSet:
    """Load the named truths' ratios by pin from the manifest at HEAD, after checking every pinned code file."""
    if not readset.clean(REPO):
        raise Refusal("C-CLEAN: the tree has uncommitted changes to tracked files")
    pins = dict(CODE_PINS)
    for a in adapters:
        pins.update(a.CODE_PINS)
    rs = readset.ReadSet(REPO, readset.head(REPO), {readset.MANIFEST_REL, *pins})
    for rel, want in pins.items():
        rs.read_pinned(rel, want)
    manifest = rs.load_manifest(MANIFEST_SHA256)
    schemas = {t: NATIVE_SCHEMAS for t in NATIVE}
    for a in adapters:
        schemas.update({t: a.SCHEMAS for t in a.TRUTHS})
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
        pin = pin_of(t)
        if msha != pin:
            raise Refusal(f"{t}: the manifest's sha256 {msha} is not fd_f0_regrade's pin {pin}")
        data = json.loads(rs.read_pinned(rel, pin))
        if data.get("schema") not in schemas[t]:
            raise Refusal(f"{t}: schema {data.get('schema')} is not {schemas[t]}")
        out[t] = Ratio(t, data, pin, rel, canon(data))
    out.read_set = list(rs.log)
    return out


_LOCK = threading.Lock()
_OWNER: list = [None]


class Session:
    """The checked call path for one adapted() scope: the bound ratio is supplied, never passed in by the caller."""

    def __init__(self, bound: dict, table: dict) -> None:
        self.bound, self.table = dict(bound), dict(table)

    def ratio(self, truth: str) -> dict | None:
        _check_thread()
        if truth == "nominal":
            return None
        if truth not in self.bound:
            raise Refusal(f"{truth} is not bound in this scope")
        return self.bound[truth].data

    def experiment(self, mode, d, seed, inputs, bkg, truth, bank, det_dir, cache):
        return fd_1b_toys.experiment(mode, d, seed, inputs, bkg, truth, self.ratio(truth), bank, det_dir, cache)

    def half_truth(self, seed, inputs, truth):
        return fd_1b_toys.half_truth(seed, inputs, truth, self.ratio(truth))

    def truth_weight(self, truth, inputs):
        name, amplitude = fd_1b_toys.truth_model(truth)
        return s5n_pseudo.truth_weight(name, inputs, amplitude, self.ratio(truth))


def _check_thread() -> None:
    if _OWNER[0] is not None and threading.get_ident() != _OWNER[0]:
        raise Refusal("adapted(): called from a thread other than the one that opened the scope (single-threaded use only)")


def _check_pair(bound: dict, truth: str, ratio: dict | None) -> None:
    _check_thread()
    if truth == "nominal":
        if ratio is not None:
            raise Refusal("nominal takes no ratio")
        return
    if truth not in bound:
        raise Refusal(f"{truth} is not bound in this scope")
    if canon(ratio) != bound[truth].canon:
        raise Refusal(f"{truth}: the ratio passed is not its bound ratio ({bound[truth].sha256})")


@contextlib.contextmanager
def adapted(bound: dict, adapters=(), allow_synthetic: bool = False):
    """Install the enabled adapters for the bound truths and yield a Session; restore every patched attribute on exit,
    normal or not. SINGLE-THREADED USE ONLY: re-entry and nesting are refused, as are calls from another thread."""
    names = [a.NAME for a in adapters]
    if len(set(names)) != len(names):
        raise Refusal(f"an adapter is enabled twice: {names}")
    route = {t: None for t in NATIVE}
    for a in adapters:
        route.update({t: a for t in a.TRUTHS})
    for t, r in bound.items():
        if t not in route:
            raise Refusal(f"{t} needs an adapter that is not enabled ({names})")
        if t == "nominal":
            if r is not None:
                raise Refusal("nominal takes no ratio")
            continue
        if not isinstance(r, Ratio) or r.truth != t:
            raise Refusal(f"{t}: not a Ratio bound to {t}")
        if r.synthetic and not allow_synthetic:
            raise Refusal(f"{t}: a synthetic ratio outside the harness")
        if not r.synthetic and r.sha256 != pin_of(t):
            raise Refusal(f"{t}: the bound ratio's sha256 is not fd_f0_regrade's pin")
        if canon(r.data) != r.canon:
            raise Refusal(f"{t}: the bound ratio's content changed after loading")
    table = {t: route[t].model_for(r.data) for t, r in bound.items() if route.get(t) is not None}
    if not _LOCK.acquire(blocking=False):
        raise Refusal("adapted(): a scope is already open (re-entry and nesting are refused; single-threaded use only)")
    saved = (fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth, s5n_pseudo.truth_weight,
             s5n_pseudo.TRUTHS)
    orig_model, orig_exp, orig_half = saved[0], saved[1], saved[2]
    _OWNER[0] = threading.get_ident()
    try:
        for a in adapters:
            a.install()

        def truth_model(truth: str) -> tuple[str, float]:
            return table[truth] if truth in table else orig_model(truth)

        def experiment(mode, d, seed, inputs, bkg, truth, ratio, bank, det_dir, cache):
            _check_pair(bound, truth, ratio)
            return orig_exp(mode, d, seed, inputs, bkg, truth, ratio, bank, det_dir, cache)

        def half_truth(seed, inputs, truth, ratio):
            _check_pair(bound, truth, ratio)
            return orig_half(seed, inputs, truth, ratio)

        fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth = truth_model, experiment, half_truth
        yield Session(bound, table)
    finally:
        (fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth, s5n_pseudo.truth_weight,
         s5n_pseudo.TRUTHS) = saved
        _OWNER[0] = None
        _LOCK.release()
