#!/usr/bin/env python3
"""FDBIAS Amendment A, A1: the toy driver (DRAFT, IN PROGRESS; NOT BOUND). Design: A1-DESIGN-DRAFT-20261206.md (accepted by
the director 2026-12-06).

Package v3 (after read a1-2). This file holds A1's truth list, its seed ledger (rev 2 §9), the r-stage (its own process,
which writes r_k and its record) and the toy-stage (LL5D's unchanged path: the toy item, the central and seed-45
products, the capture), with the controls; README.md lists each control with its tests.
- TRUTHS: the 11 build truths in §2's listing (the director's answer 1), k = 1..11.
- REPLAY: LL5D's g18 and ar23, used only by C-REPLAY, with LL5D's own seeds and ll5d.truths_r.
- seed(truth, t, n) = 4,800,000 + 1,000·k + t (§9), the same seed in both readings. ledger_check() refuses a duplicate
  and any overlap with another §9 range.
- r_k: inside fdbias_core.adapted(), as Session.truth_weight(truth, inputs). The adapters are (i) W1 and
  stage0c_gibuu, (ii) the five A7 truths, and (iii) closure_nuwro, bound 2026-12-05 (adapter_iii.py 76d9e8c1 at M
  d96ebd6a). nominal, W2 and W3 are native. Nothing the core imports is edited.
"""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
A1_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a1"
# A mutant copy outside the repository names the repository explicitly (the runner sets A1_TOYS_REPO); otherwise the
# repository is found from this file's own place in it.
REPO = Path(os.environ["A1_TOYS_REPO"]) if os.environ.get("A1_TOYS_REPO") else HERE.parents[len(Path(A1_REL).parts) - 1]
ADAPTERS_DIR = (REPO / A1_REL).parent / "adapters"

TRUTHS = ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv",      # GENIE
          "W1", "W3", "A7_nuwro", "closure_nuwro",                         # NuWro
          "stage0c_gibuu", "A7_gibuu")                                     # GiBUU
REPLAY = ("g18", "ar23")
ADAPTER_OF = {"W1": "I", "stage0c_gibuu": "I", "A7_mnvtune": "II", "A7_genie_cv": "II", "A7_genie_mec": "II",
              "A7_nuwro": "II", "A7_gibuu": "II", "closure_nuwro": "III"}
NATIVE = ("nominal", "W2", "W3")
FINE = ("A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu")     # fine ratios: their rho npz are on pscratch

SEED_BASE = 4_800_000
BLOCK = 1_000
# every other bound range of rev 2 §9 (inclusive). V3-CAL's 4,815,000 + i has no bound upper end, so A1 treats
# everything from 4,815,000 below the V3 reserve as V3-CAL's.
OTHER_RANGES = (
    ("LL5D G18", 4_751_000, 4_759_999),
    ("LL5D AR23", 4_761_000, 4_769_999),
    ("LL5D 4,770,100-4,770,600", 4_770_100, 4_770_600),
    ("pilot", 4_812_000, 4_812_099),
    ("A2", 4_813_000, 4_813_999),
    ("A0-N paired draw", 4_814_000, 4_814_099),
    ("V3-CAL (4,815,000 + i)", 4_815_000, 4_899_999),
    ("V3 reserve", 4_900_000, 4_999_999),
)


class Refusal(Exception):
    pass


def k_of(truth: str) -> int:
    if truth not in TRUTHS:
        raise Refusal(f"{truth!r} is not one of the 11 build truths")
    return TRUTHS.index(truth) + 1


def seed(truth: str, t: int, n: int) -> int:
    """§9: 4,800,000 + 1,000·k + t, for t = 0..n-1, with n <= 1,000 (one block per truth)."""
    if not (isinstance(n, int) and 1 <= n <= BLOCK and isinstance(t, int) and 0 <= t < n):
        raise Refusal(f"t={t!r}, n={n!r}: need 0 <= t < n <= {BLOCK}")
    return SEED_BASE + BLOCK * k_of(truth) + t


def ledger(n: int, truths=TRUTHS) -> list[tuple[str, int, int, int]]:
    """Rows (truth, k, t, seed) for t = 0..n-1, in §2's order."""
    return [(tr, k_of(tr), t, seed(tr, t, n)) for tr in truths for t in range(n)]


def ledger_check(rows, extra_occupied=()) -> dict:
    """Refuses a duplicate seed, a seed in any other §9 range, a seed in `extra_occupied` (for example, the seeds in
    LL5D's committed calibration receipts, which A3's package supplies), or a row whose seed is not its formula's."""
    seen = {}
    for tr, k, t, s in rows:
        if not (isinstance(t, int) and 0 <= t < BLOCK) or k != k_of(tr) or s != SEED_BASE + BLOCK * k + t:
            raise Refusal(f"row {(tr, k, t, s)} is not §9's formula with 0 <= t < {BLOCK}")
        if s in seen:
            raise Refusal(f"seed {s} is used twice: {seen[s]} and {(tr, t)}")
        seen[s] = (tr, t)
        for name, lo, hi in OTHER_RANGES:
            if lo <= s <= hi:
                raise Refusal(f"seed {s} ({tr}, t={t}) lies in {name} {lo}-{hi}")
    clash = sorted(set(seen) & set(int(x) for x in extra_occupied))
    if clash:
        raise Refusal(f"seeds already occupied: {clash[:5]}")
    return {"rows": len(seen), "min": min(seen), "max": max(seen), "ranges_checked": len(OTHER_RANGES),
            "extra_checked": len(set(extra_occupied))}


def _core():
    """The bound adapter core and its three adapters, imported as modules from the core's own directory (the core
    refuses any other module object)."""
    if str(ADAPTERS_DIR) not in sys.path:
        sys.path.insert(0, str(ADAPTERS_DIR))
    import adapter_i
    import adapter_ii
    import adapter_iii
    import fdbias_core
    return fdbias_core, {"I": adapter_i, "II": adapter_ii, "III": adapter_iii}


def adapters_for(truth: str) -> tuple:
    """The adapter modules a truth needs: () for a native truth, else exactly its own."""
    k_of(truth)
    core, mods = _core()
    return () if truth in NATIVE else (mods[ADAPTER_OF[truth]],)


@contextmanager
def truth_session(truth: str, external_npz: str | None = None):
    """One truth's checked scope: open_bound reads its pinned ratio at HEAD, and adapted() yields a Session whose
    truth_weight(truth, inputs) is r_k. A real fine ratio needs external_npz="A0-N" (its rho npz is read on pscratch,
    outside readset). One truth per process: the scope is single-threaded and process-global."""
    core, _ = _core()
    ads = adapters_for(truth)
    if truth in FINE and external_npz != "A0-N":
        raise Refusal(f"{truth} is a fine ratio: its rho npz is on pscratch; pass external_npz='A0-N' on NERSC")
    bound = core.open_bound([truth], ads)
    with core.adapted(bound, ads, external_npz=external_npz) as session:
        yield session, bound


def r_for(session, truth: str, inputs: dict):
    """r_k = Session.truth_weight(truth, inputs): s5n_pseudo.truth_weight(*fd_1b_toys.truth_model(truth), inputs, ratio)
    with the ratio taken from the sealed snapshot, never from the caller."""
    import numpy as np
    r = np.asarray(session.truth_weight(truth, inputs), float)
    n = inputs["MCgen"].shape[0]
    if r.shape != (n,) or not np.all(np.isfinite(r)):
        raise Refusal(f"{truth}: r has shape {r.shape} or is not finite")
    return r


# --------------------------------------------------------------------------------------------- the r-stage
# LL5D's path imports fd_1b_c2, which imports the denylisted 2d-unfolding/cov2d/cov2d.py, and the bound core refuses any
# scope in a process that has loaded it. So r_k is made in its own process (the r-stage: the core, the adapters,
# fd_1b_toys and s5e_candidate only; never ll5d) and handed to the toy-stage as a pin-verified file.

R_SCHEMA = "fdbias-a1-r/1"
_PREPARED_R = []


def prepare_r() -> None:
    """The r-stage's setup: s5e_candidate.install(fd_1b_toys.CONFIG), which installs ratio_nd (W2, W3), exactly as LL5D's
    path does, without importing ll5d. Once per process."""
    if _PREPARED_R:
        raise Refusal("prepare_r() has already run in this process")
    nd = str(REPO / "nd-unfolding")
    if nd not in sys.path:
        sys.path.insert(0, nd)
    import fd_1b_toys
    import s5e_candidate
    s5e_candidate.install(fd_1b_toys.CONFIG)
    _PREPARED_R.append(fd_1b_toys.CONFIG)


def load_inputs_pinned(npz: Path, pin: str):
    """The r-stage's inputs, read ONCE (read a1-2): the npz streams into a private copy while its sha256 is taken, the
    digest must equal the pin BEFORE any decode (read a1-1: derived here, never taken from the caller), and
    s5c_unfold.load_inputs, the producers' own loader, decodes the private copy, so the bytes hashed are the bytes
    decoded."""
    import hashlib
    import tempfile
    import s5c_unfold
    h = hashlib.sha256()
    with tempfile.TemporaryDirectory(prefix="a1-inputs-") as d:
        copy = Path(d) / Path(npz).name
        with open(npz, "rb") as f, open(copy, "xb") as g:
            for b in iter(lambda: f.read(1 << 22), b""):
                h.update(b)
                g.write(b)
        if h.hexdigest() != pin:
            raise Refusal(f"{npz}: sha256 {h.hexdigest()} is not the pin {pin}")
        return s5c_unfold.load_inputs(copy)


AMENDA_REL = str(Path(A1_REL).parent)
CODE_FILES = {   # every module the r path may run, by its repository path (read a1-1; read a1-2: required at load_r)
    "fdbias_core": f"{AMENDA_REL}/adapters/fdbias_core.py", "adapter_i": f"{AMENDA_REL}/adapters/adapter_i.py",
    "adapter_ii": f"{AMENDA_REL}/adapters/adapter_ii.py", "adapter_iii": f"{AMENDA_REL}/adapters/adapter_iii.py",
    "readset": f"{AMENDA_REL}/manifest/readset.py", "fd_1b_toys": "nd-unfolding/fd_1b_toys.py",
    "s5e_candidate": "nd-unfolding/s5e_candidate.py", "s5n_pseudo": "nd-unfolding/s5n_pseudo.py",
    "s5p_truths": "nd-unfolding/s5p_truths.py", "s5c_unfold": "nd-unfolding/s5c_unfold.py"}
CODE_REQUIRED = ("fdbias_core", "readset", "fd_1b_toys", "s5e_candidate", "s5n_pseudo", "s5c_unfold", "a1_toys")


def code_required(truth: str) -> tuple:
    """The modules every r record of ``truth`` must pin: the r path's core, plus the truth's own adapter."""
    return CODE_REQUIRED + (() if truth in NATIVE else (f"adapter_{ADAPTER_OF[truth].lower()}",))


def code_sha_now(name: str) -> str:
    """A module's sha256 as it is now: a1_toys is this file; the others are their repository files."""
    import hashlib
    path = Path(__file__) if name == "a1_toys" else REPO / CODE_FILES[name]
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _code_shas(truth: str) -> dict:
    """The sha256 of every module the r path ran (read a1-1). Each loaded module must be its repository file, and every
    module code_required(truth) names must be loaded (read a1-2)."""
    out = {}
    for name, rel in CODE_FILES.items():
        mod = sys.modules.get(name)
        if mod is None:
            continue
        if Path(mod.__file__).resolve() != (REPO / rel).resolve():
            raise Refusal(f"{name} is loaded from {mod.__file__}, not {rel}")
        out[name] = code_sha_now(name)
    out["a1_toys"] = code_sha_now("a1_toys")
    missing = [n for n in code_required(truth) if n not in out]
    if missing:
        raise Refusal(f"{truth}: the r path did not load {missing}")
    return out


def _git_show(commit: str, rel: str) -> bytes:
    import subprocess
    p = subprocess.run(["git", "--no-replace-objects", "-C", str(REPO), "show", f"{commit}:{rel}"], capture_output=True)
    if p.returncode != 0:
        raise Refusal(f"git show {commit[:12]}:{rel} failed: {p.stderr.decode()[:200]}")
    return p.stdout


def bound_ratio(truth: str, commit: str) -> tuple:
    """(ratio pin, rho npz sha256) for ``truth`` as the bound manifest at ``commit`` names them, read with git show,
    independently of any r record (read a1-2: the actual pin, and a fine truth's rho). The manifest's sha256 must be
    fdbias_core.MANIFEST_SHA256; a fine ratio's file must hash to its pin, and its rho npz must be one of REAL_RHO."""
    import hashlib
    import json
    if truth == "nominal":
        return None, None
    if str(ADAPTERS_DIR) not in sys.path:
        sys.path.insert(0, str(ADAPTERS_DIR))
    import fdbias_core as core
    raw = _git_show(commit, core.readset.MANIFEST_REL)
    if hashlib.sha256(raw).hexdigest() != core.MANIFEST_SHA256:
        raise Refusal(f"the ratio manifest at {commit[:12]} is not the core's pinned manifest")
    rows = core.readset.parse_manifest(raw)
    if truth not in rows:
        raise Refusal(f"{truth}: not in the ratio manifest")
    rel, pin = rows[truth]
    rho = None
    if truth in FINE:
        blob = _git_show(commit, rel)
        if hashlib.sha256(blob).hexdigest() != pin:
            raise Refusal(f"{truth}: {rel} at {commit[:12]} is not its pin")
        rho = (json.loads(blob).get("rho_npz") or {}).get("sha256")
        if rho not in core.REAL_RHO.values():
            raise Refusal(f"{truth}: the ratio's rho npz {rho} is not one of the core's REAL_RHO")
    return pin, rho


def rows_digest(inputs: dict) -> str:
    """The ordered-row digest (read a1-2): sha256 over MCgen as float64 little-endian, C order, so r's row order is bound
    to the rows the inputs list, not only to the npz's bytes."""
    import hashlib
    import numpy as np
    return hashlib.sha256(np.ascontiguousarray(np.asarray(inputs["MCgen"]), dtype="<f8").tobytes()).hexdigest()


def r_stage(truth: str, npz: Path, pin: str, out_dir: Path, external_npz: str | None = None) -> dict:
    """Writes out_dir/r_<truth>.npy (float64 LE, one per MC row) and out_dir/r_<truth>.json (the record). It reads the
    inputs itself (pin before decode), refuses to overwrite either file, and refuses if ll5d is imported here."""
    import hashlib
    import json
    import numpy as np
    if "ll5d" in sys.modules or "fd_1b_c2" in sys.modules:
        raise Refusal("the r-stage must not import LL5D's path (it loads the denylisted cov2d module)")
    if not _PREPARED_R:
        raise Refusal("run prepare_r() first")
    out = Path(out_dir) / f"r_{truth}.npy", Path(out_dir) / f"r_{truth}.json"
    if out[0].exists() or out[1].exists():
        raise Refusal(f"refusing to overwrite {out[0].name} or {out[1].name}")
    inputs = load_inputs_pinned(npz, pin)
    with truth_session(truth, external_npz) as (sess, bound):
        r = r_for(sess, truth, inputs)
        ratio = bound[truth]
        rpin = None if ratio is None else ratio.sha256       # fd_f0_regrade's file pin (Ratio.sha256)
        rho = None
        if truth in FINE:
            rho = (json.loads(ratio.blob).get("rho_npz") or {}).get("sha256")
    buf = __import__("io").BytesIO()
    np.save(buf, np.ascontiguousarray(r, dtype="<f8"), allow_pickle=False)
    raw = buf.getvalue()
    rec = {"schema": R_SCHEMA, "truth": truth, "k": k_of(truth), "bound_commit": bound.commit, "ratio_pin": rpin,
           "inputs_sha256": pin, "rows": int(r.shape[0]), "r_sha256": hashlib.sha256(raw).hexdigest(),
           # (b1) §3's partition operand: the applied vector's sha256 over canonical float64 little-endian bytes in
           # row order; a same-law pair has equal values (AMENDMENT-A-BUILDSET-DRAFT-20261202.md:93-96)
           "applied_vector_sha256": hashlib.sha256(np.ascontiguousarray(r, dtype="<f8").tobytes()).hexdigest(),
           "zeros": int(np.sum(r == 0)), "external_npz": external_npz, "rho_npz_sha256": rho,
           "rows_sha256": rows_digest(inputs), "code_sha256": _code_shas(truth), "read_set": list(bound.read_set)}
    with open(out[0], "xb") as f:
        f.write(raw)
    with open(out[1], "x") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
    return rec


def load_r(npy: Path, rec_path: Path, truth: str, world: dict, expected_record_sha256: str | None = None):
    """The toy-stage's only way to get r_k (read a1-1's fixes). Refuses unless:
    - the record is this schema, truth and k; its bound_commit is this repository's HEAD; its ratio_pin is the pin the
      bound manifest at that commit names (bound_ratio; None only for nominal); its read_set is non-empty; and, when the
      binding pins it, the record FILE's sha256 is that pin;
    - its code_sha256 names every module code_required(truth) lists, and each named module's sha256 is the file's now;
    - a fine truth's external_npz is "A0-N" and its rho_npz_sha256 is the bound ratio's; any other truth has neither;
    - its inputs_sha256 is the world's npz pin, its rows equal the world's MC rows, and its rows_sha256 is the world's
      ordered-row digest;
    - the r file's sha256 is the record's r_sha256 (checked before decoding), and its canonical applied-vector sha256
      recomputes;
    - r is float64, finite and >= 0, and > 0 on every REQUIRED row (pass_reco OR pass_truth): rev 2 §7 A0's coverage and
      LL5D run_item's r_T > 0, as the director ruled 2026-12-06. Zeros elsewhere are allowed. Nothing is repaired.
    Returns (r, record, record file sha256)."""
    import hashlib
    import io
    import json
    import re
    import subprocess
    import numpy as np
    raw_rec = Path(rec_path).read_bytes()
    rec_sha = hashlib.sha256(raw_rec).hexdigest()
    if expected_record_sha256 is not None and rec_sha != expected_record_sha256:
        raise Refusal(f"{truth}: the record file is not the binding's {expected_record_sha256}")
    rec = json.loads(raw_rec)
    if rec.get("schema") != R_SCHEMA or rec.get("truth") != truth or rec.get("k") != k_of(truth):
        raise Refusal(f"{rec_path}: not an A1 r record for {truth}")
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if rec.get("bound_commit") != head:
        raise Refusal(f"{truth}: the record's bound_commit {rec.get('bound_commit')} is not HEAD {head}")
    pin = rec.get("ratio_pin")
    if not ((truth == "nominal" and pin is None) or (isinstance(pin, str) and re.fullmatch(r"[0-9a-f]{64}", pin))):
        raise Refusal(f"{truth}: ratio_pin {pin!r} is not a 64-hex pin")
    want_pin, want_rho = bound_ratio(truth, head)
    if pin != want_pin:
        raise Refusal(f"{truth}: ratio_pin {pin} is not the bound manifest's {want_pin}")
    if not (isinstance(rec.get("read_set"), list) and rec["read_set"]):
        raise Refusal(f"{truth}: the record's read_set is empty")
    code = rec.get("code_sha256")
    if not isinstance(code, dict) or any(n not in code for n in code_required(truth)):
        raise Refusal(f"{truth}: the record's code_sha256 lacks a required module ({list(code_required(truth))})")
    stale = sorted(n for n, v in code.items() if (n not in CODE_FILES and n != "a1_toys") or v != code_sha_now(n))
    if stale:
        raise Refusal(f"{truth}: the record's code_sha256 is not the code now for {stale}")
    if truth in FINE:
        if rec.get("external_npz") != "A0-N" or rec.get("rho_npz_sha256") != want_rho:
            raise Refusal(f"{truth}: a fine truth's record needs external_npz 'A0-N' and the bound rho {want_rho}")
    elif rec.get("external_npz") is not None or rec.get("rho_npz_sha256") is not None:
        raise Refusal(f"{truth}: only a fine truth's record names an external npz or a rho")
    if rec.get("inputs_sha256") != world.get("npz_sha"):
        raise Refusal(f"{truth}: r was made from inputs {rec.get('inputs_sha256')}, not the world's {world.get('npz_sha')}")
    n = int(np.asarray(world["inputs"]["MCgen"]).shape[0])
    if rec.get("rows") != n:
        raise Refusal(f"{truth}: the record has {rec.get('rows')} rows, the world {n}")
    if rec.get("rows_sha256") != rows_digest(world["inputs"]):
        raise Refusal(f"{truth}: the record's ordered-row digest is not the world's")
    raw = Path(npy).read_bytes()
    if hashlib.sha256(raw).hexdigest() != rec.get("r_sha256"):
        raise Refusal(f"{truth}: {npy} is not the record's r_sha256")
    r = np.load(io.BytesIO(raw), allow_pickle=False)
    if r.dtype != np.dtype("<f8") or r.shape != (n,) or not np.all(np.isfinite(r)) or np.any(r < 0):
        raise Refusal(f"{truth}: r is {r.dtype} {r.shape}, or not finite and non-negative")
    if hashlib.sha256(np.ascontiguousarray(r, dtype="<f8").tobytes()).hexdigest() != rec.get("applied_vector_sha256"):
        raise Refusal(f"{truth}: the applied-vector sha256 does not recompute")
    inputs = world["inputs"]
    required = np.asarray(inputs["pass_reco"], bool) | np.asarray(inputs["pass_truth"], bool)
    bad = int(np.sum(required & ~(r > 0)))
    if bad:
        raise Refusal(f"{truth}: A0 coverage: {bad} required rows have r <= 0")
    return r, rec, rec_sha


# ------------------------------------------------------------------------------------------------- the toy item


def _nd():
    nd = REPO / "nd-unfolding"
    if str(nd) not in sys.path:
        sys.path.insert(0, str(nd))
    import fd_1b_mc as mc
    import fd_1b_toys as toys
    import ll5d
    import ll5d_b
    import s1_assemble as sa
    return mc, toys, ll5d, ll5d_b, sa


_PREPARED = []


def prepare() -> None:
    """The LL5D toy path's one-time setup, exactly as ll5d_b.run_unfold does it before any item (ll5d_b.py:296-298):
    clear fd_1b_inv's open log, then s5e_candidate.install(fd_1b_toys.CONFIG), which installs ratio_nd into s5n_pseudo
    (W2 and W3's truth model). Once per process: install wraps s5n_pseudo's functions, so a second call is refused."""
    if _PREPARED:
        raise Refusal("prepare() has already run in this process")
    mc, toys, ll5d, ll5d_b, sa = _nd()
    import fd_1b_inv as inv
    import s5e_candidate
    inv.OPENED.clear()
    s5e_candidate.install(toys.CONFIG)
    _PREPARED.append(toys.CONFIG)


def check_seed(truth: str, s: int) -> None:
    """A replay truth takes only LL5D's declared seeds; a build truth only seeds in its own §9 block."""
    _, _, ll5d, _, _ = _nd()
    if truth in REPLAY:
        if s not in ll5d.TOY_SEEDS[truth]:
            raise Refusal(f"replay {truth}: {s} is not one of LL5D's declared seeds")
        return
    lo = SEED_BASE + BLOCK * k_of(truth)
    if not (isinstance(s, int) and lo <= s < lo + BLOCK):
        raise Refusal(f"{truth}: seed {s} is outside its §9 block {lo}-{lo + BLOCK - 1}")


def ut_stop(U, x_true, truth: str, reading: str, s: int):
    """LL5D's U·T <= 0 STOP (LL5D §3.4, §5.1), per toy and reading: every reporting cell of U T_{t,g} must be finite and
    positive. A STOP is a refusal; nothing is repaired."""
    import numpy as np
    if np.asarray(U).shape[0] != 16:
        raise Refusal(f"U has {np.asarray(U).shape[0]} rows, not the 16 reporting cells")
    ut = np.asarray(U, float) @ np.asarray(x_true, float).ravel(order="C")
    if not (np.all(np.isfinite(ut)) and np.all(ut > 0)):
        bad = [int(c) for c in np.flatnonzero(~(np.isfinite(ut) & (ut > 0)))]
        raise Refusal(f"STOP U·T <= 0: {truth} {reading} seed {s}, cells {bad}")
    return ut


def toy_item(a, world: dict, truth: str, reading: str, s: int, r, U, unfold_fn=None):
    """One toy product (truth, reading, seed): ll5d_b.run_item's toy branch (ll5d_b.py:261-274) with r given (r_k from
    the truth's Session, or ll5d.truths_r for a replay truth), the seed checked by the ledger, and the U·T STOP."""
    import numpy as np
    mc, toys, ll5d, ll5d_b, sa = _nd()
    if reading not in ll5d.READINGS:
        raise Refusal(f"reading {reading!r} is not one of {ll5d.READINGS}")
    check_seed(truth, s)
    inputs, bkg = world["inputs"], world["bkg"]
    load = lambda tag: ll5d.verified_weights(world, a, tag)  # noqa: E731
    d = toys.draw_for_seed(s, mc.via_noatime(toys.flux_probabilities, a.flux_constraint), world["groups"])
    tags = ll5d.reading_draws([mc.draw_universes(d)], reading)[0]
    if sum(x.rpartition("_")[0] == sa.FLUX for x in tags) != 1:
        raise Refusal(f"toy {reading}_{s}: its draw does not hold exactly one Flux universe")
    ui, ub, _, nrec = ll5d_b.nature_inputs(world, load, tags, r)
    exp, x_true = mc.toy_experiment(inputs, bkg, ui, ub, r, s)
    x_true = np.asarray(x_true, float)
    if not np.all(np.isfinite(x_true)):
        raise Refusal("a non-finite truth")
    ut_stop(U, x_true, truth, reading, s)
    xs, ev = (unfold_fn or mc._unfold)(exp, a.threads)
    arrays = {"xsec_flat": xs.ravel(order="C"), "xtrue_flat": x_true.ravel(order="C"), **nrec["arrays"]}
    meta = dict(ev, draw=d, reading=reading, universes=tags, nature=nrec["record"])
    return ll5d_b.check_finite(arrays), meta


def central_item(a, world: dict, truth: str, role: str, r, unfold_fn=None):
    """§2's per-truth unfolds: the central unfold at estimator seed 42 (role "central"; its x̂_T feeds the lateral
    surrogate) and the seed-45 check (role "seed"). ll5d_b.run_item's central/seed branch (ll5d_b.py:239-252) with r
    given; LL5D's 175 rebuilt blocks are omitted (§2)."""
    import numpy as np
    mc, toys, ll5d, ll5d_b, sa = _nd()
    if role not in ("central", "seed"):
        raise Refusal(f"central_item takes role central or seed, not {role!r}")
    if truth not in REPLAY:
        k_of(truth)
    inputs, bkg = world["inputs"], world["bkg"]
    exp, x_true = mc.mean_experiment(inputs, bkg, r)
    est = ll5d_b.SEED_CHECK if role == "seed" else toys.ESTIMATOR_SEED
    xs, ev = (unfold_fn or mc._unfold_s1)(exp, a.threads, est)
    arrays = {"xsec_flat": xs.ravel(order="C"), "xtrue_flat": np.asarray(x_true, float).ravel(order="C")}
    return ll5d_b.check_finite(arrays), dict(ev)


def seed_check(central_xsec, seed_xsec, U) -> dict:
    """§2's seed-45 check, as ll5d_b.remade applies it: U x̂ at seed 45 must equal U x̂ at seed 42 exactly; a
    difference is a refusal."""
    import numpy as np
    a = np.asarray(U, float) @ np.asarray(central_xsec, float)
    b_ = np.asarray(U, float) @ np.asarray(seed_xsec, float)
    if not np.array_equal(a, b_):
        raise Refusal("the seed check failed: estimator seed 45 differs from 42 at T")
    return {"X_T": a}


class MeanStream:
    """A stand-in for numpy's Generator in which every Poisson is its mean: poisson(lam) returns lam (as float), and
    poisson(1.0, n) returns n ones. It logs every Poisson(1) stream it returns, so C-NODRAW can check them."""

    def __init__(self, log: list):
        self.log = log

    def poisson(self, lam, size=None):
        import numpy as np
        out = np.asarray(lam, float).copy() if size is None else np.full(size, float(lam))
        if size is not None and float(lam) == 1.0:
            self.log.append(out)
        return out


def no_draw_check(inputs: dict, bkg: dict, r, s: int, U=None) -> dict:
    """C-NODRAW (rev 2 §7 A0's no-draw path, applied to A1; 5b as the director ruled 2026-12-07). The toy path
    (fd_1b_mc.toy_experiment: build_full's pseudo-data, with_mc, and set A's MC and template Poisson(1) streams) runs with
    no universe drawn (the nominal MC as the nature) and EVERY Poisson at its mean (the pseudo-data's and the bootstrap's
    Poisson(1) streams). It must give
    - the truth: mean_experiment's under the comparison rule, |a_i - ref_i| <= 1e-9 |ref_i| + 1e-15 max|ref|, equal
      support masks, |sum a - sum ref| <= 1e-9 sum ref (and, with U, the same on the 16 integrals, X_T finite, > 0);
    - the pseudo-data: mean_experiment's observed events and counts, exactly;
    - the bootstrap weights: every Poisson(1) stream all ones, so the MC and template weights are unchanged, exactly.
    Unfolds are not compared, because §7 names the central truth and the two paths use different estimator seeds."""
    import numpy as np
    from unittest import mock
    mc, _, _, _, _ = _nd()
    exp_m, ref = mc.mean_experiment(inputs, bkg, r)
    ref = np.asarray(ref, float).ravel(order="C")
    streams: list = []
    with mock.patch.object(np.random, "default_rng", lambda *a, **k: MeanStream(streams)):
        exp_t, a = mc.toy_experiment(inputs, bkg, inputs, bkg, r, s)
    a = np.asarray(a, float).ravel(order="C")
    mx = float(np.max(np.abs(ref)))
    bins = int(np.sum(np.abs(a - ref) > 1e-9 * np.abs(ref) + 1e-15 * mx))
    masks = bool(np.array_equal(ref > 1e-15 * mx, a > 1e-15 * mx))
    norm = bool(abs(a.sum() - ref.sum()) <= 1e-9 * ref.sum())
    pseudo = bool(np.array_equal(np.asarray(exp_t["obs"]), np.asarray(exp_m["obs"]))
                  and np.array_equal(np.asarray(exp_t["obs_counts"]), np.asarray(exp_m["obs_counts"])))
    base = mc.with_mc(exp_m, inputs, bkg)
    ones = bool(len(streams) == 2 and all(np.all(x == 1.0) for x in streams)
                and all(np.array_equal(np.asarray(exp_t[k]), np.asarray(base[k])) for k in ("w_truth", "w_reco", "tmpl_w")))
    out = {"bins_out": bins, "masks_equal": masks, "norm_ok": norm, "pseudo_data_equal": pseudo,
           "bootstrap_weights_one": ones, "poisson1_streams": len(streams),
           "pass": bins == 0 and masks and norm and pseudo and ones}
    if U is not None:                       # §7 A0: the same rule on the 16 integrals, and X_T finite and positive
        Xr, Xa = np.asarray(U, float) @ ref, np.asarray(U, float) @ a
        xmx = float(np.max(np.abs(Xr)))
        out["integrals_out"] = int(np.sum(np.abs(Xa - Xr) > 1e-9 * np.abs(Xr) + 1e-15 * xmx))
        out["x_t_finite_positive"] = bool(np.all(np.isfinite(Xr)) and np.all(Xr > 0))
        out["pass"] = out["pass"] and out["integrals_out"] == 0 and out["x_t_finite_positive"]
    return out


# ------------------------------------------------------------------------------- the toy-stage, inventory, capture

TOY_SCHEMA = "fdbias-a1-toy/1"


PIN_KEYS = ("schema", "truth", "applied_vector_sha256", "record_file_sha256", "a1_toys_sha256", "config", "iters",
            "threads", "input_npz_sha256", "bkg_dump_sha256", "pins_sha256", "flux_table_sha256", "tdw_ref_sha256",
            "code_sha256")


def writer_pins(a, world: dict, truth: str, r, rec_sha) -> dict:
    """Everything a toy or central product's numbers depend on, beyond its own (reading, seed) or role: the applied
    vector and its record, this module, LL5D's config, iterations and threads, the input digests and LL5D's code digests
    (read a1-2: resume and capture staleness pins; the central writer carries them too). JSON round-tripped, so it
    compares equal to a product's stored meta."""
    import hashlib
    import json
    import numpy as np
    _, toys, ll5d, ll5d_b, _ = _nd()
    pins = {"schema": TOY_SCHEMA, "truth": truth,
            "applied_vector_sha256": hashlib.sha256(np.ascontiguousarray(r, dtype="<f8").tobytes()).hexdigest(),
            "record_file_sha256": rec_sha, "a1_toys_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "config": toys.CONFIG, "iters": toys.ITERS, "threads": a.threads, "input_npz_sha256": world.get("npz_sha"),
            "bkg_dump_sha256": world.get("bkg_sha"), "pins_sha256": getattr(a, "expect_pins_sha256", None),
            "flux_table_sha256": getattr(a, "expect_flux_table_sha256", None), "tdw_ref_sha256": ll5d.TDW_REF_SHA256,
            "code_sha256": ll5d_b.code_digests()}
    assert tuple(pins) == PIN_KEYS
    return json.loads(json.dumps(pins))


def stale_keys(meta: dict, want: dict) -> list:
    return sorted(k for k, v in want.items() if meta.get(k) != v)


def product_name(truth: str, reading: str, s: int) -> str:
    """A replay truth keeps LL5D's own name (so C-REPLAY compares names as well as bytes); a build truth is a1_-tagged."""
    _, _, _, ll5d_b, _ = _nd()
    if truth in REPLAY:
        return ll5d_b.product_name(truth, "toy", f"{reading}_{s}")
    k_of(truth)
    return f"a1_{truth}_toy_{reading}_{s}.npz"


N_PRIMARY = 300      # rev 2 §8: N = 300 natures per truth (primary)
N_FALLBACK = 100     # rev 2 §8: N = 100 "only for funding, only on the director's ruling"


def declared_n(n: int, fallback_ruling: str | None = None) -> int:
    """The capture's N is the declared one (read a1-2): N_PRIMARY, or N_FALLBACK only with the director's ruling named."""
    if n == N_PRIMARY or (n == N_FALLBACK and isinstance(fallback_ruling, str) and fallback_ruling.strip()):
        return n
    raise Refusal(f"N = {n!r} is not the declared N ({N_PRIMARY}; {N_FALLBACK} only on the director's named ruling)")


def declared_seeds(truth: str, n: int) -> list[int]:
    _, _, ll5d, _, _ = _nd()
    return list(ll5d.TOY_SEEDS[truth])[:n] if truth in REPLAY else [seed(truth, t, n) for t in range(n)]


def toy_stage(a, world: dict, truth: str, readings, seeds, U, out_dir: Path, r_files=None, replay_r=None,
              expected_record_sha256: str | None = None, unfold_fn=None, preflight=None, s1_path=None) -> list[str]:
    """Writes one product per (reading, seed), in order. A build truth takes ONLY its r-stage files (r_files = (npy,
    record)) and gets r through load_r; a replay truth takes replay_r (ll5d.truths_r's). The meta carries the applied
    vector's sha256 and the record FILE's sha256 that this call computed, and LL5D's writer digests. An existing product
    is kept only if its meta records the same provenance; otherwise it is refused as stale (read a1-1). It writes only
    under a toy_preflight token of this process (read a1-2, fix 3)."""
    import hashlib
    import json
    import numpy as np
    require_preflight(preflight)
    _, toys, ll5d, ll5d_b, _ = _nd()
    if np.asarray(U).shape[0] != 16 or not ll5d.same_functional(np.asarray(U, float), load_s1(s1_path)["U"]):
        raise Refusal(f"U ({np.asarray(U).shape}) is not S1's functional")      # read a1-2, 1c
    import s5n_pseudo
    seeds = list(seeds)
    readings = list(readings)
    if truth in REPLAY:
        if replay_r is None or r_files is not None:
            raise Refusal(f"replay {truth}: takes replay_r only")
        r, rec_sha = np.asarray(replay_r, float), None
    else:
        if r_files is None or replay_r is not None:
            raise Refusal(f"{truth}: a build truth's r must come from its r-stage files (load_r)")
        r, _, rec_sha = load_r(r_files[0], r_files[1], truth, world, expected_record_sha256)
        base = SEED_BASE + BLOCK * k_of(truth)
        ledger_check([(truth, k_of(truth), s - base, s) for s in seeds])
    prov = writer_pins(a, world, truth, r, rec_sha)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for reading in readings:
        for s in seeds:
            target = out_dir / product_name(truth, reading, s)
            if target.exists():
                with np.load(target, allow_pickle=False) as z:
                    m = json.loads(str(z["meta"]))
                bad = stale_keys(m, dict(prov, reading=reading, seed=s))
                if bad:
                    raise Refusal(f"{target.name}: a stale product (its provenance is not this call's: {bad})")
                continue
            arrays, extra = toy_item(a, world, truth, reading, s, r, U, unfold_fn)
            meta = {**extra, "k": None if truth in REPLAY else k_of(truth), "reading": reading, "seed": s,
                    "estimator_seed": toys.ESTIMATOR_SEED, **prov}
            s5n_pseudo.write_product(target, arrays, meta)
            written.append(target.name)
    return written


def inventory(out_dir: Path, truth: str, reading: str, seeds) -> list[str]:
    """Exact inventory: the products of (truth, reading) are exactly the declared seeds; no partial, no extra."""
    out_dir = Path(out_dir)
    stem = product_name(truth, reading, 0).rsplit("_", 1)[0] + "_"
    left = sorted(p.name for p in out_dir.glob(stem + "*.partial-*"))
    if left:
        raise Refusal(f"partial products are present: {left[:3]}")
    have = sorted(p.name for p in out_dir.glob(stem + "*.npz"))
    want = sorted(product_name(truth, reading, s) for s in seeds)
    if have != want:
        raise Refusal(f"{truth}/{reading}: {len(have)} products, not exactly the {len(want)} declared "
                      f"(missing {sorted(set(want) - set(have))[:3]}, extra {sorted(set(have) - set(want))[:3]})")
    return want


def load_s1(s1_path) -> dict:
    """S1 by path and sha (read a1-2): the file's bytes read once through O_NOATIME (fd_1b_mc.via_noatime), and
    fd_1b_score.load_s1 on them, which refuses unless their sha256 is S1_NPZ_SHA256 and the blocks are the declared set."""
    import fd_1b_score as fs
    mc, _, _, _, _ = _nd()
    if s1_path is None:
        raise Refusal("S1 is read only by its path (s1_path), never passed in")
    s1 = mc.via_noatime(fs.load_s1, Path(s1_path))
    return dict(s1, path=str(s1_path), sha256=fs.S1_NPZ_SHA256)


def deltas_from_s1(s1: dict, X_T):
    """The lateral deltas exactly as ll5d_b.remade builds them from S1's lateral blocks (ll5d_b.py:444-449)."""
    import math
    import numpy as np
    _, _, _, _, sa = _nd()
    deltas = {}
    for b in sa.LATERAL_BANDS:
        B = s1["blocks"][f"lat:{b}"]
        k = int(np.argmax(np.diag(B)))
        v = B[:, k] / math.sqrt(B[k, k]) if B[k, k] > 0 else np.zeros_like(X_T)   # B = v v^T, v = Delta_b / 2
        deltas[b] = 2 * v
    return deltas


def central_name(truth: str, role: str) -> str:
    _, _, _, ll5d_b, _ = _nd()
    if truth in REPLAY:
        return ll5d_b.product_name(truth, role, "T")
    k_of(truth)
    return f"a1_{truth}_{role}_T.npz"


def central_stage(a, world: dict, truth: str, out_dir: Path, r_files=None, replay_r=None,
                  expected_record_sha256: str | None = None, unfold_fn=None, preflight=None) -> list[str]:
    """§2's per-truth central unfold (seed 42) and seed-45 check, written with toy_stage's provenance rules: a build
    truth's r only through load_r; the computed applied-vector and record-file shas in the meta; a stale product
    refused. It writes only under a toy_preflight token of this process."""
    import hashlib
    import json
    import numpy as np
    import s5n_pseudo
    require_preflight(preflight)
    if truth in REPLAY:
        if replay_r is None or r_files is not None:
            raise Refusal(f"replay {truth}: takes replay_r only")
        r, rec_sha = np.asarray(replay_r, float), None
    else:
        if r_files is None or replay_r is not None:
            raise Refusal(f"{truth}: a build truth's r must come from its r-stage files (load_r)")
        r, _, rec_sha = load_r(r_files[0], r_files[1], truth, world, expected_record_sha256)
    prov = writer_pins(a, world, truth, r, rec_sha)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for role in ("central", "seed"):
        target = out_dir / central_name(truth, role)
        if target.exists():
            with np.load(target, allow_pickle=False) as z:
                m = json.loads(str(z["meta"]))
            bad = stale_keys(m, dict(prov, role=role))
            if bad:
                raise Refusal(f"{target.name}: a stale product (its provenance is not this call's: {bad})")
            continue
        arrays, extra = central_item(a, world, truth, role, r, unfold_fn)
        s5n_pseudo.write_product(target, arrays, {**extra, "role": role, **prov})
        written.append(target.name)
    return written


def capture(out_dir: Path, truth: str, reading: str, n: int, U, s1_path, applied_vector_sha256: str,
            preflight=None, fallback_ruling: str | None = None) -> dict:
    """The capture, ll5d_b.toy_errors' arithmetic, with read a1-1's constraints. U must be S1's functional (16 rows).
    X_T comes from truth k's central and seed-45 products, through seed_check; the deltas come from S1's lateral blocks,
    as remade builds them; f is S1's. The seeds are the declared ones, in order. Every product's meta must record this
    truth, reading, seed and applied vector. Partials of the truth refuse in either reading. C_T is not rebuilt (§2).
    The covariance rank is reported against 16. It runs only under a toy_preflight token of this process. N must be the
    declared N (declared_n), and BOTH readings must hold exactly the declared products, whichever reading is captured
    (rev 2 §2: N natures per truth, each unfolded in both readings, seeds shared)."""
    import json
    import numpy as np
    import fd_1b_inv as inv
    import fd_1b_score as fs
    require_preflight(preflight)
    _, _, ll5d, ll5d_b, sa = _nd()
    n = declared_n(n, fallback_ruling)
    s1 = load_s1(s1_path)
    U = np.asarray(U, float)
    if U.shape[0] != 16 or not ll5d.same_functional(U, s1["U"]):
        raise Refusal(f"U ({U.shape}) is not S1's functional")
    cen, pins = {}, None
    for role in ("central", "seed"):
        path = Path(out_dir) / central_name(truth, role)
        with inv.open_noatime(path) as fh:                       # read once: the meta and the array from one open
            z = np.load(fh, allow_pickle=False)
            m = json.loads(str(z["meta"]))
            cen[role] = np.asarray(z["xsec_flat"], float)
        if (m.get("truth"), m.get("role"), m.get("applied_vector_sha256")) != (truth, role, applied_vector_sha256):
            raise Refusal(f"{path.name}: not this truth's {role} product for this applied vector")
        if pins is None:
            pins = {k: m.get(k) for k in PIN_KEYS}
            now = json.loads(json.dumps({"code_sha256": ll5d_b.code_digests(), "a1_toys_sha256":
                                         __import__("hashlib").sha256(Path(__file__).read_bytes()).hexdigest()}))
            bad = stale_keys(pins, now)
            if bad:
                raise Refusal(f"{path.name}: made by other code than this capture's ({bad})")
        else:
            bad = stale_keys(m, pins)
            if bad:
                raise Refusal(f"{path.name}: its pins are not the central product's ({bad})")
    X_T = seed_check(cen["central"], cen["seed"], U)["X_T"]
    deltas, f = deltas_from_s1(s1, X_T), np.asarray(s1["f"], float)
    seeds = declared_seeds(truth, n)
    stem = product_name(truth, reading, 0).rsplit("_toy_", 1)[0] + "_toy_"
    left = sorted(p.name for p in Path(out_dir).glob(stem + "*.partial-*"))
    if left:
        raise Refusal(f"partial products of {truth} are present: {left[:3]}")
    if reading not in ll5d.READINGS:
        raise Refusal(f"reading {reading!r} is not one of {ll5d.READINGS}")
    names = {rd: inventory(out_dir, truth, rd, seeds) for rd in ll5d.READINGS}[reading]
    X_raw, X_true, draws = [], [], []
    for s in seeds:
        path = Path(out_dir) / product_name(truth, reading, s)
        with inv.open_noatime(path) as fh:
            z = np.load(fh, allow_pickle=False)
            m = json.loads(str(z["meta"]))
            if (m.get("schema"), m.get("truth"), m.get("reading"), m.get("seed"), m.get("applied_vector_sha256")) != \
                    (TOY_SCHEMA, truth, reading, s, applied_vector_sha256):
                raise Refusal(f"{path.name}: its meta is not this truth, reading, seed and applied vector")
            bad = stale_keys(m, pins)
            if bad:
                raise Refusal(f"{path.name}: its pins are not the central product's ({bad})")
            X_raw.append(U @ np.asarray(z["xsec_flat"], float))
            X_true.append(U @ np.asarray(z["xtrue_flat"], float))
            draws.append(m["draw"])
    X_hat = fs.surrogate(np.array(X_raw), draws, deltas, f, X_T)
    E = np.asarray(X_hat - np.array(X_true), float)
    rank = int(np.linalg.matrix_rank(np.cov(E, rowvar=False, ddof=1))) if E.shape[0] > 1 else 0
    return {"E": E, "X_T": X_T, "f": f, "deltas": deltas, "X_true": np.array(X_true),
            "seeds": np.asarray(seeds, np.int64), "draws": draws, "products": names,
            "s1": {"path": s1["path"], "sha256": s1["sha256"]}, "n": n, "fallback_ruling": fallback_ruling,
            "cov_rank": rank, "cov_full_rank": rank == 16}


# ----------------------------------------------------------------------------------- C-BLIND, C-ALLOW, C-SIGN

FDBIAS_DIR = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130"
BOUND = {   # C-BLIND: the bound texts A1 implements (sha256 from the files; prefixes match the binding records)
    FDBIAS_DIR + "/AMENDMENT-A-DRAFT-20261202.md":          # rev 2, bound 2026-12-02 (105d826a…)
        "105d826accfb0fdd53d9e4d7d89844d1ecc3e4af8b287eef4ce08cac851246ab",
    FDBIAS_DIR + "/AMENDMENT-A-BUILDSET-DRAFT-20261202.md":  # option (b1), DECISION-20261202-fdbias-buildset-amendment-bound
        "00e934e56d8d4613357c98293be69e5ed9e567cd9196d8571d68f4a478f19b5b",
    FDBIAS_DIR + "/AMENDMENT-A-B1-PREPARTITION-DRAFT-20261207.md":  # (b1) amendment 1, form S,
        "f896693f8a71d157d1aeb20ea10922a0955d5e17597db901b553e1f170e3fd73",  # DECISION-20261207-fdbias-b1-prepartition-amendment-bound
}
# C-ALLOW: F0b's and F1's per-experiment tables (rev 2 §6: 7384c651…, 997c7dae…). Every tracked copy carries one of
# these basenames (a test checks that by content).
TABLE_SHA256 = {"7384c6518aa0f59bd4964170fcc9b652f1c31958f422f1e1b597cd3e59219ad9": "F0b per-experiment table",
                "997c7dae34ef9703291baece51eed05f3dd7d38a043630cac9667efaad2775bc": "F1 per-experiment table"}
TABLE_NAMES = ("fd_f0b_experiments.npz", "fd_f0_experiments.npz", "fd_f1_experiments.npz")


def repo_root() -> Path:
    return REPO


def c_blind() -> dict:
    """Refuses unless every bound text's sha256 is the bound one."""
    import hashlib
    got = {rel: hashlib.sha256((repo_root() / rel).read_bytes()).hexdigest() for rel in BOUND}
    bad = {rel: g for rel, g in got.items() if g != BOUND[rel]}
    if bad:
        raise Refusal(f"C-BLIND: not the bound text: {bad}")
    return {"bound_texts": len(got)}


class CAllow:
    """An audit hook: on the primary path, any open of a per-experiment table (by basename) is refused. second_entry()
    opens them only after the freeze commit exists: a 40-hex commit object in this repository that is an ancestor of
    HEAD."""

    def __init__(self):
        self.open_tables = False
        self.refused = []

    def __call__(self, event, args):
        if event == "open" and args and args[0] is not None and not isinstance(args[0], int):
            name = Path(__import__("os").fsdecode(args[0])).name
            if name in TABLE_NAMES and not self.open_tables:
                self.refused.append(name)
                raise PermissionError(f"C-ALLOW: {name} is a build-row table; the primary path cannot open it")

    def second_entry(self, freeze_commit: str, pinned_freeze: str) -> None:
        """pinned_freeze is the freeze commit A4's binding names; freeze_commit must equal it, exist, and be HEAD's
        ancestor. Any other commit (HEAD~1, a root commit, a local commit) is refused."""
        import re
        import subprocess
        for c in (freeze_commit, pinned_freeze):
            if not (isinstance(c, str) and re.fullmatch(r"[0-9a-f]{40}", c)):
                raise Refusal("C-ALLOW: the freeze commit and its pin must be 40 hex")
        if freeze_commit != pinned_freeze:
            raise Refusal(f"C-ALLOW: {freeze_commit} is not the binding's freeze commit {pinned_freeze}")
        git = ["git", "-C", str(repo_root())]
        kind = subprocess.run(git + ["cat-file", "-t", freeze_commit], capture_output=True, text=True).stdout.strip()
        anc = subprocess.run(git + ["merge-base", "--is-ancestor", freeze_commit, "HEAD"]).returncode
        if kind != "commit" or anc != 0:
            raise Refusal(f"C-ALLOW: {freeze_commit} is not a commit that HEAD contains")
        self.open_tables = True


_CALLOW = []


def install_c_allow() -> CAllow:
    """Once per process (an audit hook cannot be removed)."""
    if not _CALLOW:
        g = CAllow()
        sys.addaudithook(g)
        _CALLOW.append(g)
    return _CALLOW[0]


C_SIGN_REL = 1e-12          # rev 2 §3's "1e-12 relative"
C_SIGN_FLOOR = 1e-15        # A0's floor, of max |r| (the director's ruling 2026-12-06, a prospective choice)


def c_sign(X_k, X_0, UT, X_Tk, r_stored) -> dict:
    """C-SIGN (rev 2 §3), with F3's disposition: per toy and cell, sigma = X_k/X_0 - 1, rho = X_k/UT - 1, and
    lhs = (UT/X_Tk)[(1 + rho)/(1 + sigma) - 1] must equal the stored r: |lhs - r| <= 1e-12 |r| + 1e-15 max|r|, anchored
    to the stored r as §3 compares against it. INVALID (reported) if the shapes disagree, any operand is non-finite,
    UT or X_Tk is not positive, any 1 + sigma <= 0, lhs is not finite, or the identity misses its tolerance."""
    import numpy as np
    X_k, X_0, UT, X_Tk, r = (np.asarray(x, float) for x in (X_k, X_0, UT, X_Tk, r_stored))
    if not (X_k.shape == X_0.shape == UT.shape == r.shape and X_Tk.shape == r.shape[-1:]):
        return {"verdict": "INVALID", "reason": "the operands' shapes disagree"}
    if not all(np.all(np.isfinite(x)) for x in (X_k, X_0, UT, X_Tk, r)):
        return {"verdict": "INVALID", "reason": "a non-finite operand"}
    if np.any(UT <= 0) or np.any(X_Tk <= 0):
        return {"verdict": "INVALID", "reason": "UT or X_Tk is not positive"}
    with np.errstate(divide="ignore", invalid="ignore"):
        sigma = X_k / X_0 - 1.0
        rho = X_k / UT - 1.0
        if not (np.all(np.isfinite(sigma)) and np.all(np.isfinite(rho))):
            return {"verdict": "INVALID", "reason": "a non-finite sigma or rho"}
        if np.any(1.0 + sigma <= 0):
            return {"verdict": "INVALID", "reason": "1 + sigma <= 0", "cells": int(np.sum(1.0 + sigma <= 0))}
        lhs = (UT / X_Tk) * ((1.0 + rho) / (1.0 + sigma) - 1.0)
    if not np.all(np.isfinite(lhs)):
        return {"verdict": "INVALID", "reason": "a non-finite lhs"}
    miss = ~(np.abs(lhs - r) <= C_SIGN_REL * np.abs(r) + C_SIGN_FLOOR * float(np.max(np.abs(r))))
    if np.any(miss):
        return {"verdict": "INVALID", "reason": "the identity misses 1e-12 relative", "cells": int(np.sum(miss))}
    return {"verdict": "PASS", "cells": int(lhs.size)}


def denominator_identities(a, world: dict) -> dict:
    """LL5D's denominator identities (D1)-(D3) (LL5D §5.1), through ll5d.denominator_controls unchanged, on the world's
    tdw_ref. D1 is recomputed here by ll5d.load_tdw_ref (the sf1 manifest's digest, the six GEANT tdw read pinned and
    compared bitwise), never taken from the caller (read a1-2, 5f), and the world's tdw_ref must be the array D1 read.
    A failure is a STOP (a refusal), never repaired."""
    import numpy as np
    _, _, ll5d, _, _ = _nd()
    ref, d1 = ll5d.load_tdw_ref(a)
    if not np.array_equal(np.asarray(ref), np.asarray(world["tdw_ref"])):
        raise Refusal("STOP: the world's tdw_ref is not the array D1 reads (ll5d.load_tdw_ref)")
    load = lambda tag: ll5d.verified_weights(world, a, tag)  # noqa: E731
    res = ll5d.denominator_controls(world, world["tdw_ref"], d1, load)
    if not res["passes"]:
        raise Refusal(f"STOP: the denominator identities fail: D1 {res['D1'].get('passes')}, D2 {res['D2']['passes']}, "
                      f"D3 {res['D3']['passes']} (differ {res['D3']['differ']}, not denom_nd {res['D3']['not_denom_nd']})")
    return res



def _git(*args) -> str:
    import subprocess
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, check=True).stdout


class Preflight:
    """A token that only toy_preflight issues, after every control passed. The writers (toy_stage, central_stage) and
    capture refuse without one issued in this process (read a1-2, fix 3)."""
    __slots__ = ("head",)

    def __init__(self, head: str):
        self.head = head


_ISSUED: list = []


def _tree_state() -> tuple[str, str]:
    dirty = _git("status", "--porcelain", "--untracked-files=no", "--", "nd-unfolding", A1_REL).strip()
    if dirty:
        raise Refusal(f"the tracked tree is not clean: {dirty[:200]}")
    return dirty, _git("rev-parse", "HEAD").strip()


def require_preflight(token) -> None:
    """Refuses unless ``token`` is a Preflight that toy_preflight issued in this process, the C-ALLOW hook is installed
    and HEAD is still the token's (the modules are imported once, so the clean-tree check at the preflight stands)."""
    if not isinstance(token, Preflight) or not any(t is token for t in _ISSUED):
        raise Refusal("no toy_preflight token of this process: the writers and capture run only after the controls")
    if not _CALLOW:
        raise Refusal("the C-ALLOW hook is not installed")
    head = _git("rev-parse", "HEAD").strip()
    if head != token.head:
        raise Refusal(f"HEAD {head} moved since toy_preflight ({token.head})")


def toy_preflight(a, world: dict, bound_commit: str | None = None) -> dict:
    """The toy-stage's controls, wired (read a1-1): C-BLIND; the C-ALLOW hook installed; nd-unfolding and A1's directory
    clean in tracked files, and HEAD equal to the r records' bound commit, so the bound LL5D / FD-1B modules are pinned
    by commit; and LL5D's denominator identities (D1 recomputed) as a STOP. Returns the token the writers require."""
    blind = c_blind()
    install_c_allow()
    _, head = _tree_state()
    if bound_commit is not None and head != bound_commit:
        raise Refusal(f"HEAD {head} is not the r records' bound commit {bound_commit}")
    den = denominator_identities(a, world)
    token = Preflight(head)
    _ISSUED.append(token)
    return {"c_blind": blind, "c_allow": True, "head": head, "denominator": den["passes"], "token": token}
