#!/usr/bin/env python3
"""Run the fd chains and the V_F phase 2 with their upstream pins read from a profile file.

The tools stay byte-unchanged: their records carry their own sha256 (code_sha256), so an edit would change v1's records.
A profile names every upstream path and sha256 the tools hold as module constants, the inputs of fd_cpl_addition.Paths
and the inputs its argv builders write inline. This driver sets those values in each module as it is imported, in this
process and in every step the chains start, and then runs the tool's own main(). Inputs a function writes inline are in
the profile too (INLINE): the driver sets them in the function's code object, not in the file.

A profile can leave steps out ("omit": {step: why}, fd_chain_omit.py). Each needs its reason, PROFILE.json records them, and
a phase 2 run that would not make exactly the readouts left in stops. So does one of a new profile whose phase 2 records or
matrices are still the base's: phase 2 changes only the matrix in a record, not its data or generator values.

With "period_labels_in_vf": true the V_F data product and deposit also carry the run-period block's labels (period_labels).
"product_notes" names a committed file with dated notes that the data products carry beside two texts of the code (product_notes).

Two rules hold on every file a run opens for reading, whoever opens it. A file the base names and the profile replaces
stops the run. A file in this repository that the profile pairs with a digest must be those bytes.

    fd_chain_profile.py extract                          print the profile the unchanged code holds (profiles/v1.json)
    fd_chain_profile.py template --name NAME             print a new profile with every value "$todo"
    fd_chain_profile.py check --profile P [--files]      load P; with --files, check each committed (path, sha256) pair
    fd_chain_profile.py machine                          print this machine's record, for a profile's "machine"
    fd_chain_profile.py fill --profile P                 print P with each "$later" digest taken from the committed file
    fd_chain_profile.py predictions --profile P --reference R --figure F
                                                        the deposit's predictions-reference.json and the note's generator figure
                                                        hold the profile's five prediction files, by sha256
    fd_chain_profile.py run --profile P --profile-sha256 H {cpl-block,cpl-chain,vf-chain,vf-block,p2} -- ARGS...

A profile other than the base must state every value: a new one, "$carry" for the base's, or "$later" for the digest of a file
a later step makes. A "$later" digest is set to one no file has, so a run that needs it stops, and one that writes it fails. A missing, "$todo", unknown
or differently shaped value stops the run before any tool is imported. Two values that are the same file or digest in the
base must stay the same as each other, unless the profile's "split" names the base value and says why. A profile other
than the base must name the machine each command runs on and the machine that made the readouts it reproduces; the run
stops unless both are this one."""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import importlib
import importlib.abc
import importlib.machinery
import json
import os
import platform
import re
import subprocess
import sys
import types
from pathlib import Path

ND = Path(__file__).resolve().parent
sys.path[:0] = [] if str(ND) in sys.path else [str(ND)]
import fd_chain_omit as omitted  # noqa: E402

REPO = ND.parent
BASE = ND / "profiles" / "v1.json"
BASE_SHA256 = "67e04a69737c13bacc17db5f1b7d5b56ddd5157bf756acd8ced50f64760066fe"
SCHEMA = "fd-chain-profile/1"
P2_DIRS = (ND / "prior_retention", ND / "rsn", REPO / "docs/orchestration/state/2d-closeout/valid-region-20261107")
CHAIN_MODULES = ("s1_assemble", "fd_data_product", "fd_deposit_candidate", "fd_cpl_addition", "fd_gencmp_e", "fd_g_compare",
                 "fd_g_diag", "fd_g_followup", "fd_flux_boot", "fd_f0_regrade", "fd_g_figures", "fd_g_figures_check",
                 "fd_vf_addition")
P2_MODULES = ("fd_vf_p2", "valid_region", "prr_read", "prr_ibu", "rsn_regrade", "rsn_read", "fd_gencmp", "fd_gencmp_e2",
              "fd_xcov_steps")
MODULES = CHAIN_MODULES + P2_MODULES
COMMANDS = {"cpl-chain": ("fd_cpl_addition", ["chain"]), "vf-chain": ("fd_vf_addition", ["chain"]),
            "vf-block": ("fd_vf_addition", ["block"]), "p2": ("fd_vf_p2", ["p2"]),
            "cpl-block": ("fd_cpl_addition", ["block"]),
            "first-without": ("fd_chain_first", ["without"]), "first-ch": ("fd_chain_first", ["ch"])}
FIRST = ("first-without", "first-ch")                       # these make the readouts a chain reproduces, so they reproduce none
FRESH = (*FIRST, "cpl-block")                               # nor does the run-period block alone: the generator comparisons need it before any Stage G
# constants that hold a path or a digest and are not upstream inputs: where the code is, and names of formats and fields
CODE_LOCATIONS = {"_ND", "ND", "_REPO", "REPO", "_ROOT", "ROOT", "_HERE", "HERE", "_p", "DEPLOY"}
# values that are neither a path nor a digest: counts of the fetch list, the deposit's labels, whose wording a release may change, and
# the two blocks' labels: the run-period block's quote its audit's numbers (its control L compares them), and V_F's say where its factors are from
EXTRA = {"fd_vf_p2": ("N_ROWS", "N_BYTES"), "fd_deposit_candidate": ("REFERENCE_LABEL", "STATUS", "LABELS"),
         "fd_cpl_addition": ("LABELS",), "fd_vf_addition": ("LABELS",)}
FORMATS = {"SCHEMA", "SCHEMAS", "FINE_SCHEMA", "PRED_SCHEMA", "UNITS", "FIG_EXCLUDE", "DP_EXCLUDE", "R_EXCLUDE", "R0_EXCLUDE",
           "XK_ENV_FIELDS"}
# fd_cpl_addition.Paths' inputs written inside f0() and f1(), by flag; every other input is an attribute
INLINE_FLAGS = ("--d16-dir", "--f4-root", "--stage0-inventory", "--s5e-assess", "--stage0c-sums", "--stage0c-root",
                "--pvl-products", "--f1-prep-sums", "--f1-prep-sums-sha256", "--f1-products-sums",
                "--f1-products-sums-sha256", "--f1-root")
NOT_INPUTS = {"D", "P", "BA", "T", "nd", "committed"}       # roots, and COMMITTED's paths (a module constant)
# the deposit variants' covariance label, from "chi2 for" on; its words are a setting, like LABELS
CHI2_LABEL = ("chi2 for a prediction g on its cells c is d^T (C + V_g)^-1 d with d = f - g, C this covariance on c, and V_g = diag of "
              "g's own finite-MC variance, ndf n; its shape-only chi2 adds 100 f f^T (f on c, absolute units) to C + V_g, ndf n - 1; "
              "g and V_g are the prediction's, not part of the measurement")
# inputs written inside a function and read there (or named there in a record): {module.function: literals}
INLINE = {
    "fd_cpl_addition.deposit_variant": ("fd/with-cpl/data-product/", "fd/with-cpl/readout/fd_g_readout.json",
                                        "C_total + C_resp + C_PL5D = C_e + C_model_abs + C_resp + C_PL5D, the revised reported "
                                        "covariance (the with-block data product's C_total_plus_C_resp_plus_C_PL5D). The paper's "
                                        f"{CHI2_LABEL}"),
    "fd_vf_addition.deposit_variant": ("fd/with-vf/data-product/", "fd/with-vf/readout/S/vf-with/fd_g_readout.json",
                                       f"). The paper's {CHI2_LABEL}"),
    "fd_vf_p2.fetch_rows": ("run/node/NODE-SHA256.txt", "xcov/run/hpss/files.sha256", "INPUTS-g2r.sha256",
                            "gencmp-e/INPUTS.sha256", "xcov/INPUTS.sha256",
                            "receipts-prr/ibu/attempt3/cluster/log-ibu/SHA256SUMS", "fd-prr-20261108/"),
    "fd_vf_p2.p2_xk": ("run/node/NODE-SHA256.txt",),
    "fd_vf_p2.xk_run_dir": ("cov2d-xk-g2r-20261116/run",),
    "prr_read.grade_matrices": ("/with-cpl/data-product/fd_data_product_cpl.json", "/with-cpl/block/cpl_block.npz",
                                "nd-unfolding/pv-ladder/readouts/cmodel_5d.json", "/with-cpl/readout/fd_f0b_readout.json"),
}
# what the chains read at a fixed place under their module's FD: a new FD holds these at the same relative paths
UNDER_FD = {
    "fd_vf_addition": ("fd/with-cpl/block/cpl_block.npz", "fd/with-cpl/block/cpl_block.json", "fd/with-cpl/data-product",
                       "fd/with-vf/block/vf_block.npz", "fd/with-vf/block/vf_block.json",
                       "fd/receipts-ct/5b/addition/run/chain.json"),
    "fd_gencmp_e": ("fd/with-cpl/block/cpl_block.npz",),
    "fd_cpl_addition": ("fd/deposit-candidate", "fd/figures", "s1/readout/s1_assembly"),
}
# functions no command here runs, that name inputs the profile does not set: calling one under a profile stops
NOT_RUN = {
    "s1_assemble": ("main",),
    "fd_gencmp_e": ("cmd_stage", "cmd_materialize", "cmd_chain"),
    "fd_vf_p2": ("cmd_fetch_list", "cmd_fetch_script", "cmd_fetch_verify"),
    "valid_region": ("do_read",),
    "prr_read": ("c_pair", "route2", "read", "main"),
    "prr_ibu": ("run",),
    "rsn_regrade": ("run",),
    "fd_gencmp": ("cmd_a1", "cmd_ch", "cmd_defs", "cmd_overlap", "cmd_native"),
    "fd_gencmp_e2": ("cmd_vertices", "cmd_ratios", "provenance", "cmd_unfold", "e1_readout", "cmd_chi2"),
    "fd_xcov_steps": ("cmd_v0", "cmd_v1", "v1_dry", "cmd_boot", "k_own_only"),
}
SCRATCH = "/pscratch/sd/j/josephrb/"                         # the root v1's "$P/" inputs were under
HEX = re.compile(r"[0-9a-f]{8}|[0-9a-f]{16}|[0-9a-f]{64}")
CODE = "$code"                                              # a function inside a constant: the code's own, always
LATER = "$later"                                            # a digest not known yet
UNMADE = "deadbeef" * 8                                     # what it is set to
PARTS = ("modules", "paths", "flags", "inline")
PRODUCT_NOTES = ("cells_note", "limitation_note")
PERIOD_LABELS = ("block", "decision", "context_dr_pair", "context_5a_5b", "not_citable_for")
MACHINE_KEYS = ("system", "machine", "cpu", "python", "numpy", "scipy", "blas", "core")


class Stop(SystemExit):
    def __init__(self, why):
        super().__init__(f"STOP fd_chain_profile: {why}")


# ---------------------------------------------------------------- values

def is_pin(x) -> bool:
    return isinstance(x, Path) or isinstance(x, str) and bool(HEX.fullmatch(x) or "/" in x and not re.search(r"\s", x))


def leaves(v, at=""):
    if isinstance(v, dict):
        for k, x in v.items():
            if not isinstance(k, str) or is_pin(k):
                yield f"{at}<key>", k
            yield from leaves(x, f"{at}/{k}")
    elif isinstance(v, (list, tuple)):
        for i, x in enumerate(v):
            yield from leaves(x, f"{at}[{i}]")
    elif dataclasses.is_dataclass(v) and not isinstance(v, type):
        for f in dataclasses.fields(v):
            yield from leaves(getattr(v, f.name), f"{at}.{f.name}")
    else:
        yield at, v


def encode(v):
    """A constant as JSON that decode() returns with the same types and order. A function in it stays the code's own
    ("$code"); a dataclass gives its fields that hold a pin ("$fields"). Raises TypeError on anything else."""
    if callable(v):
        return CODE
    if dataclasses.is_dataclass(v):
        return {"$fields": {f.name: encode(getattr(v, f.name)) for f in dataclasses.fields(v)
                            if any(is_pin(x) for _, x in leaves(getattr(v, f.name)))}}
    if isinstance(v, Path):
        return {"$repo": v.relative_to(REPO).as_posix()} if v.is_relative_to(REPO) else {"$path": str(v)}
    if isinstance(v, tuple):
        return {"$tuple": [encode(x) for x in v]}
    if isinstance(v, list):
        return [encode(x) for x in v]
    if isinstance(v, dict):
        if all(isinstance(k, str) and not k.startswith("$") and not is_pin(k) for k in v):
            return {k: encode(x) for k, x in v.items()}
        return {"$dict": [[encode(k), encode(x)] for k, x in v.items()]}
    if v is None or isinstance(v, (str, bool, int, float)):
        if isinstance(v, str) and v.startswith("$"):
            raise TypeError(v)
        return v
    raise TypeError(type(v).__name__)


def decode(j, cur=None):
    """encode()'s inverse. ``cur`` is the constant the code holds, for its functions and a dataclass's other fields."""
    if j == CODE:
        if not callable(cur):
            raise Stop(f"{CODE} where the code holds {cur!r}")
        return cur
    if isinstance(j, dict):
        if len(j) == 1:
            (k, x), = j.items()
            if k == "$repo":
                return REPO / x
            if k == "$path":
                return Path(x)
            if k == "$tuple":
                return tuple(decode(y, c) for y, c in zip(x, cur if cur is not None else [None] * len(x), strict=True))
            if k == "$dict":
                return {decode(a): decode(b) for a, b in x}
            if k == "$fields":
                return dataclasses.replace(cur, **{f: decode(y, getattr(cur, f)) for f, y in x.items()})
        return {k: decode(x, cur[k] if isinstance(cur, dict) else None) for k, x in j.items()}
    return [decode(x) for x in j] if isinstance(j, list) else j


def pins_of(M) -> dict:
    """A module's constants that hold a path or a digest, outside CODE_LOCATIONS and FORMATS, and its EXTRA ones."""
    out = {k: getattr(M, k) for k in EXTRA.get(M.__name__, ())}
    for k, v in vars(M).items():
        if k.startswith("__") or k in CODE_LOCATIONS or k in FORMATS or isinstance(v, (types.ModuleType, type)) or callable(v):
            continue
        if any(is_pin(x) for _, x in leaves(v)):
            out[k] = v
    return out


# ---------------------------------------------------------------- the base profile, from the code

def path_inputs(A) -> tuple[dict, dict]:
    """fd_cpl_addition.Paths' attributes and inline flags, with $D for the deploy and $P for the scratch root."""
    p = A.Paths(Path("$D"), Path("$P"), Path("$BA"))
    attrs = {k: str(v) for k, v in vars(p).items() if k not in NOT_INPUTS}
    argv = [*p.f0(), *p.f1(Path("$F0B"), "$F0B_SHA")]
    flags = {f: argv[argv.index(f) + 1] for f in INLINE_FLAGS}
    known = set(attrs.values()) | {"$F0B", "$F0B_SHA"}
    loose = [v for f, v in zip(argv[::2], argv[1::2]) if f not in flags and v not in known]
    if loose:
        raise Stop(f"fd_cpl_addition.Paths writes inputs this driver does not name: {loose}")
    return attrs, flags


def extract() -> dict:
    """The profile the unchanged code holds."""
    for d in (ND, *P2_DIRS):
        sys.path.insert(0, str(d))
    mods = {}
    for m in MODULES:
        mods[m] = {}
        for k, v in pins_of(importlib.import_module(m)).items():
            try:
                mods[m][k] = encode(v)
            except TypeError as e:
                raise Stop(f"{m}.{k} holds a {e}: encode() cannot write it") from None
    attrs, flags = path_inputs(importlib.import_module("fd_cpl_addition"))
    return {"schema": SCHEMA, "name": "v1", "modules": mods, "paths": attrs, "flags": flags,
            "inline": {f: {x: x for x in lits} for f, lits in INLINE.items()}}


# ---------------------------------------------------------------- loading a profile

def sha256(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fill(new, base, at: str, todo: list, bad: list):
    """``new`` with each "$carry" replaced by the base's value; the same shape as the base, or a line in ``bad``."""
    if new == "$carry" or new == base == CODE:
        return base
    if new == "$todo":
        todo.append(at)
        return base
    if new == LATER and isinstance(base, str) and HEX.fullmatch(base):
        return UNMADE[:len(base)]
    if isinstance(base, dict) and isinstance(new, dict):
        if list(new) != list(base):
            bad.append(f"{at}: keys {sorted(set(new) ^ set(base)) or 'in another order'}")
            return base
        return {k: fill(new[k], base[k], f"{at}/{k}", todo, bad) for k in base}
    if isinstance(base, list) and isinstance(new, list):
        if len(new) != len(base):
            bad.append(f"{at}: {len(new)} items, the base has {len(base)}")
            return base
        return [fill(n, b, f"{at}[{i}]", todo, bad) for i, (n, b) in enumerate(zip(new, base))]
    if type(new) is not type(base) and base is not None:
        bad.append(f"{at}: {type(new).__name__}, the base has {type(base).__name__}")
    elif isinstance(new, str):
        if new.startswith("$") and new[:3] not in ("$D/", "$P/"):
            bad.append(f"{at}: {new!r}")
        elif base is not None and HEX.fullmatch(base) and not (HEX.fullmatch(new) and len(new) == len(base)):
            bad.append(f"{at}: not a {len(base)}-digit digest")
    return new


def unmade(x) -> bool:
    return isinstance(x, str) and bool(HEX.fullmatch(x)) and x == UNMADE[:len(x)]


def place(x: str) -> str:
    """A path as one spelling: a repository path relative to it, a scratch path absolute."""
    return x[3:] if x.startswith("$D/") else SCRATCH + x[3:] if x.startswith("$P/") else x


def together(new: dict, base: dict, split: dict) -> list:
    """Values that are one file or one digest in the base and are no longer the same as each other."""
    groups: dict = {}
    for (at, b), (_, n) in zip(leaves(base), leaves(new)):
        if is_pin(b) and "<key>" not in at:
            k, n = (b[:8], n[:8]) if HEX.fullmatch(b) else (place(b), place(n))
            groups.setdefault(k, {}).setdefault(n, []).append(at)
    unused = sorted(set(split) - {k for k, v in groups.items() if len(v) > 1})
    return ([f"{k}: {({n: a[:3] for n, a in v.items()})}" for k, v in groups.items() if len(v) > 1 and k not in split]
            + [f"split names {k}, which is not split" for k in unused])


def on_disk(x: str) -> str | None:
    """The absolute path of a profile's path value, or None when it names no file by itself (a suffix, a digest)."""
    x = place(x)
    return x if x.startswith("/pscratch/") else str(REPO / x) if x.startswith(("docs/", "nd-unfolding/")) else None


def named(prof: dict) -> set:
    """Every file the profile names, as absolute paths."""
    parts = {k: prof[k] for k in PARTS if k != "inline"} | {"inline": [list(d.values()) for d in prof["inline"].values()]}
    out = {on_disk(x) for _, x in leaves(parts) if isinstance(x, str) and "/" in x}
    fd = {m: prof["modules"][m]["FD"] for m in (*UNDER_FD, "prr_read")}
    out |= {on_disk(f"{fd[m]}/{rel}") for m, rels in UNDER_FD.items() for rel in rels}
    out |= {on_disk(fd["prr_read"] + x) for x in prof["inline"]["prr_read.grade_matrices"].values() if x.startswith("/")}
    return out - {None}


def digests(j) -> dict:
    """{path: digest} for each (path, digest) pair in the profile: a two-item tuple, or a dict from path to digest."""
    out = {}
    if isinstance(j, dict):
        pairs = [j["$tuple"]] if "$tuple" in j else j.get("$dict", [])
        for p in pairs:
            if len(p) == 2:
                a, b = (x.get("$repo") if isinstance(x, dict) else x for x in p)
                if isinstance(b, dict) and "$tuple" in b:
                    b = b["$tuple"][-1]
                if isinstance(a, str) and "/" in a and isinstance(b, str) and HEX.fullmatch(b):
                    out[a] = b
    for x in (j.values() if isinstance(j, dict) else j if isinstance(j, list) else ()):
        out.update(digests(x))
    return out


def load(path: Path, want_sha: str | None = None) -> dict:
    raw = Path(path).read_bytes()
    h = hashlib.sha256(raw).hexdigest()
    if want_sha is not None and h != want_sha:
        raise Stop(f"{path} is {h}, not {want_sha}")
    braw = BASE.read_bytes()
    if hashlib.sha256(braw).hexdigest() != BASE_SHA256:
        raise Stop(f"{BASE} is not the base profile this driver was written with")
    base, prof = json.loads(braw), json.loads(raw)
    if prof.get("schema") != SCHEMA:
        raise Stop(f"schema {prof.get('schema')!r}")
    if raw != braw:
        extra = sorted(set(prof) - {"schema", "name", "base_sha256", "machine", "split", "omit", "period_labels_in_vf", "product_notes", *PARTS})
        if extra or prof.get("name") in (None, "v1") or prof.get("base_sha256") != BASE_SHA256:
            raise Stop(f"a new profile needs its own name and base_sha256 {BASE_SHA256}; unknown fields {extra}")
        todo, bad = [], []
        part = {k: prof.get(k) for k in PARTS}
        bpart = {k: base[k] for k in part}
        part = fill(part, bpart, "", todo, bad)
        split = prof.get("split") or {}
        if not all(isinstance(v, str) and v.strip() for v in split.values()):
            bad.append("split: each entry says why")
        bad += omitted.problems(prof.setdefault("omit", {}))
        if type(prof.get("period_labels_in_vf", False)) is not bool:
            bad.append("period_labels_in_vf is not true or false")
        if "product_notes" in prof:
            prof["_notes"] = read_notes(prof["product_notes"], bad)
        if bad or todo:
            raise Stop(f"{len(todo)} values still $todo {todo[:10]}; {len(bad)} refused {bad[:10]}")
        bad = together(part, bpart, split)
        dc = part["modules"]["fd_deposit_candidate"]
        if dc["LABELS"]["status"] != dc["STATUS"]:          # one constant in the code, written to two of the deposit's files
            bad.append("fd_deposit_candidate: LABELS' status is not STATUS")
        if bad:
            raise Stop(f"{len(bad)} values that are one file in the base differ from each other: {bad[:10]}")
        prof.update(part)
    prof.setdefault("omit", {})
    prof["_later"] = [at for at, x in leaves({k: prof[k] for k in PARTS}) if unmade(x)]
    prof["_replaced"] = named(base) - named(prof)
    prof["_base"], prof["_sha256"], prof["_path"] = raw == braw, h, str(Path(path).resolve())
    return prof


# ---------------------------------------------------------------- the machine

def this_machine() -> dict:
    import numpy as np
    import scipy
    cpu = platform.processor()
    info = Path("/proc/cpuinfo")
    if info.exists():
        d = dict(re.findall(r"^(vendor_id|cpu family|model)\s*:\s*(.*)$", info.read_text().split("\n\n")[0], re.M))
        cpu = " ".join(d.get(k, "?") for k in ("vendor_id", "cpu family", "model"))
    b = np.show_config(mode="dicts")["Build Dependencies"]["blas"]
    return {"system": platform.system(), "machine": platform.machine(), "cpu": cpu, "python": platform.python_version(),
            "numpy": np.__version__, "scipy": scipy.__version__, "blas": f"{b.get('name')} {b.get('version')}", "core": core()}


def core() -> str:
    """The OpenBLAS core numpy's own copy says it uses: OpenBLAS picks one by processor, or as OPENBLAS_CORETYPE asks."""
    try:
        from threadpoolctl import threadpool_info
    except ImportError:
        return "not known: no threadpoolctl"
    return " ".join(sorted({d.get("architecture") or "?" for d in threadpool_info() if d.get("internal_api") == "openblas"
                            and Path(d["filepath"]).parent.name != "scipy.libs"})) or "no OpenBLAS"


def check_machine(prof: dict, command: str) -> None:
    """The machine that runs ``command`` and the one that made the readouts it reproduces are the profile's, and are
    this one. The base records none: v1's readouts were made on two kinds of machine."""
    if prof["_base"]:
        print("[profile] base profile: no machine recorded, none checked", flush=True)
        return
    m = (prof.get("machine") or {}).get(command) or {}
    here = this_machine()
    for role in ("runs_on",) if command in FRESH else ("runs_on", "upstream_made_on"):
        rec = m.get(role) or {}
        if sorted(rec) != sorted(MACHINE_KEYS):
            raise Stop(f"machine.{command}.{role} must give {MACHINE_KEYS}")
        diff = {k: [rec[k], here[k]] for k in MACHINE_KEYS if rec[k] != here[k]}
        if diff:
            raise Stop(f"machine.{command}.{role} is not this machine (profile, here): {diff}")
    prof["_zen"] = m["runs_on"]["core"] == "Zen"
    if prof["_zen"]:
        on_zen("before")


def on_zen(when: str) -> None:
    """v2_run_zen.py's own check, for the work done in this process: every OpenBLAS on its core, with one thread, or exit 9."""
    import v2_run_zen
    v2_run_zen.check(f"the driver, {when}")


# ---------------------------------------------------------------- setting the values

class Setter(importlib.abc.MetaPathFinder):
    """Sets a registered module's constants right after its own code has run, whoever imports it and whenever."""

    def __init__(self, prof: dict):
        self.prof, self.done = prof, []

    def find_spec(self, name, path=None, target=None):
        if name not in self.prof["modules"]:
            return None
        spec = importlib.machinery.PathFinder.find_spec(name, path, target)
        if spec is None or spec.loader is None:
            return None
        run = spec.loader.exec_module

        def exec_module(module):
            run(module)
            self.set(name, module)
        spec.loader.exec_module = exec_module
        return spec

    def set(self, name: str, M) -> None:
        want = self.prof["modules"][name]
        have = pins_of(M)
        if set(have) != set(want):
            raise Stop(f"{name}: the code's pins and the profile's differ: {sorted(set(have) ^ set(want))}")
        new = {}
        for k, v in have.items():
            new[id(v)] = decode(want[k], v)
            if dataclasses.is_dataclass(v):                 # a field the profile leaves to one of these constants (Variant.labels)
                same = {f.name: new[id(getattr(v, f.name))] for f in dataclasses.fields(v) if f.name not in want[k]["$fields"]
                        and isinstance(getattr(v, f.name), dict) and id(getattr(v, f.name)) in new}
                new[id(v)] = dataclasses.replace(new[id(v)], **same)
            setattr(M, k, new[id(v)])
        for fn in vars(M).values():                         # a function's default bound to one of these constants
            if isinstance(fn, types.FunctionType) and fn.__module__ == name:
                fn.__defaults__ = fn.__defaults__ and tuple(new.get(id(d), d) for d in fn.__defaults__)
                fn.__kwdefaults__ = fn.__kwdefaults__ and {k: new.get(id(d), d) for k, d in fn.__kwdefaults__.items()}
        omitted.apply(name, M, self.prof["omit"])
        if name == "fd_cpl_addition":
            set_paths(M, self.prof)
        if name in ("fd_cpl_addition", "fd_vf_addition"):
            M.subprocess = steps(self.prof)
        for f, values in self.prof["inline"].items():
            if f.split(".")[0] == name:
                fn = getattr(M, f.split(".")[1])
                fn.__code__ = recoded(fn.__code__, values, f)
        for f in NOT_RUN.get(name, ()):
            getattr(M, f)                                    # a renamed function is an error here, not a silent gap
            setattr(M, f, stopped(f"{name}.{f}"))
        if name == "fd_vf_addition" and self.prof.get("period_labels_in_vf"):
            period_labels(M)
        if name in NOTED and self.prof.get("_notes"):
            product_notes(name, M, self.prof["_notes"])
        self.done.append(name)


def period_labels(V) -> None:
    """The V_F data product and deposit also carry the run-period block's labels, as "run_period_block". Their covariance holds that
    block, but the code gives them V_F's labels only, so they don't say that it was added after the data were seen."""
    block = {k: V.A.LABELS[k] for k in PERIOD_LABELS}
    product, variant = V.product_labels, V.deposit_variant

    def added(labels: dict) -> dict:
        if "run_period_block" in labels:
            raise Stop("fd_vf_addition writes run_period_block itself: take period_labels_in_vf out of the profile")
        return {**labels, "run_period_block": block}

    def deposit_variant(pins):
        v = variant(pins)
        return dataclasses.replace(v, labels=added(v.labels))
    V.product_labels, V.deposit_variant = lambda dp: added(product(dp)), deposit_variant


def read_notes(named, bad: list) -> dict:
    """The two notes of the file ``named`` {path, sha256}, or {} and what is wrong with it."""
    try:
        raw = (REPO / named["path"]).read_bytes()
        notes = json.loads(raw)
        if set(named) != {"path", "sha256"} or hashlib.sha256(raw).hexdigest() != named["sha256"]:
            bad.append(f"product_notes: {named['path']} isn't the file named")
        elif sorted(notes) != sorted(PRODUCT_NOTES) or not all(isinstance(x, str) and x.strip() for x in notes.values()):
            bad.append(f"product_notes: the file must hold the texts {PRODUCT_NOTES} and nothing else")
        else:
            return notes
    except (KeyError, TypeError, AttributeError, ValueError, OSError) as e:
        bad.append(f"product_notes: {type(e).__name__} {e}")
    return {}


NOTED = ("fd_data_product", "fd_cpl_addition", "fd_vf_addition")


def product_notes(name: str, M, notes: dict) -> None:
    """The dated notes, each beside the text it is about. "cells" is in all three data products, "limitation" only in the first."""
    def added(labels: dict, keys) -> dict:
        if set(keys) & set(labels):
            raise Stop(f"{name} writes {sorted(keys)} itself: take product_notes out of the profile")
        return {**labels, **{k: notes[k] for k in keys}}
    if name == "fd_data_product":
        M.LABELS = added(M.LABELS, PRODUCT_NOTES)
    else:
        product = M.product_labels
        M.product_labels = lambda dp: added(product(dp), ("cells_note",))


def recoded(code: types.CodeType, values: dict, what: str) -> types.CodeType:
    """``code`` with each literal of ``values`` replaced by its value, in it and in the functions inside it."""
    left = set(values)

    def go(c):
        consts = []
        for x in c.co_consts:
            if isinstance(x, types.CodeType):
                x = go(x)
            elif isinstance(x, str) and x in values:
                left.discard(x)
                x = values[x]
            consts.append(x)
        return c.replace(co_consts=tuple(consts))
    out = go(code)
    if left:
        raise Stop(f"{what} does not hold {sorted(left)}")
    return out


def stopped(what: str):
    def refuse(*a, **k):
        raise Stop(f"{what} is not run under a profile: it reads inputs the profile does not set")
    return refuse


def watch(prof: dict) -> None:
    """The two rules on files opened for reading. Files outside this repository are never read here, only named."""
    replaced = {os.path.realpath(x) for x in prof["_replaced"]}
    want = {os.path.realpath(REPO / a): b for a, b in digests({k: prof[k] for k in PARTS}).items()
            if a.startswith(("docs/", "nd-unfolding/"))}
    busy = []

    def hook(event, args):
        if event != "open" or busy or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        mode, flags = args[1], args[2] or 0
        if (isinstance(mode, str) and mode[:1] in "wxa") or flags & os.O_ACCMODE == os.O_WRONLY:
            return
        busy.append(1)
        try:
            p = os.path.realpath(os.fsdecode(args[0]))
            if p in replaced:
                raise Stop(f"{p} is opened: the base's file, which this profile replaces")
            if p in want and not sha256(p).startswith(want[p]):
                raise Stop(f"{p} is opened: it is not the bytes the profile names, {want[p]}")
            if p in want:
                del want[p]
        finally:
            busy.pop()
    sys.addaudithook(hook)


def rooted(text: str, p):
    """A "$D/..." or "$P/..." value under this run's roots; anything else (a digest) as it is."""
    for mark, root in (("$D/", p.D), ("$P/", p.P)):
        if text.startswith(mark):
            return root / text[3:]
    return text


def set_paths(A, prof: dict) -> None:
    init, f0, f1 = A.Paths.__init__, A.Paths.f0, A.Paths.f1

    def new_init(self, D, P, BA):
        init(self, D, P, BA)
        for k, v in prof["paths"].items():
            setattr(self, k, rooted(v, self))

    def flags(self, argv: list) -> list:
        out = list(argv)
        for i in range(0, len(out), 2):
            if out[i] in prof["flags"]:
                out[i + 1] = str(rooted(prof["flags"][out[i]], self))
        return out
    A.Paths.__init__ = new_init
    A.Paths.f0 = lambda self: flags(self, f0(self))
    A.Paths.f1 = lambda self, f0b, sha: flags(self, f1(self, f0b, sha))


def steps(prof: dict):
    """The ``subprocess`` a chain module sees: the same calls, each step's python first installing this profile. When the
    profile's machine says Zen, each step starts through v2_run_zen.py, which sets that core and checks it before and after."""
    head = [*([str(ND / "v2_run_zen.py")] if prof.get("_zen") else []), str(ND / "fd_chain_profile.py"), "step", prof["_path"],
            prof["_sha256"]]

    def run(cmd, **kw):
        if cmd[:3] != [sys.executable, "-I", "-B"]:
            raise Stop(f"a step's command is not one this driver knows: {cmd[:4]}")
        return subprocess.run([*cmd[:3], *head, *cmd[3:]], **kw)
    return types.SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired)


def one_step(path: str, sha: str, *cmd) -> None:
    """One step of a chain in its own process: ``-c`` CODE and its arguments, or a tool's file and its arguments."""
    install(load(Path(path), sha))
    if cmd[0] != "-c":
        script(list(cmd))
    sys.argv = ["-c", *cmd[2:]]
    exec(compile(cmd[1], "<step>", "exec"), {"__name__": "__main__"})


def install(prof: dict) -> Setter:
    early = [m for m in prof["modules"] if m in sys.modules]
    if early:
        raise Stop(f"imported before the profile was installed: {early}")
    for d in (*reversed(P2_DIRS), ND):
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
    s = Setter(prof)
    sys.meta_path.insert(0, s)
    watch(prof)
    return s


def script(argv: list) -> None:
    """A tool run as its CLI: its own main(), with sys.argv as if python had been given the file."""
    path = Path(argv[0])
    if path.parent.resolve() != ND:
        raise Stop(f"{path} is not in {ND}")
    M = importlib.import_module(path.stem)
    sys.argv = list(argv)
    sys.exit(M.main())


# ---------------------------------------------------------------- CLI

def check_files(prof: dict) -> int:
    """Each committed (path, sha256) pair of the profile, and what is read at fixed places under each FD."""
    vf = prof["modules"]["fd_vf_addition"]
    want = {**digests({k: prof[k] for k in PARTS}), **{vf["SOURCES"][k]: vf["PINS"][k] for k in vf["PINS"]}}
    want = {a: b for a, b in want.items() if a.startswith(("docs/", "nd-unfolding/")) and not unmade(b)}
    if prof["_later"]:
        print(f"[profile] {len(prof['_later'])} digests are still {LATER}", flush=True)
    fixed = [f"{prof['modules'][m]['FD']}/{rel}" for m, rels in UNDER_FD.items() for rel in rels
             if rel != "fd/figures" or "figures" not in prof["omit"]]
    bad = [a for a, b in want.items() if not (REPO / a).is_file() or not sha256(REPO / a).startswith(b)]
    bad += [f"under FD: {x}" for x in fixed if not (REPO / x).exists()]
    n = len(want) + len(fixed)
    print(f"[profile] {n - len(bad)} of {n} committed files are there and match", flush=True)
    for x in bad:
        print(f"  {x}", flush=True)
    return 1 if bad else 0


def committed(p: str) -> tuple[str | None, str]:
    """The sha256 of a repository file as the last commit holds it, or None and why it has none to give."""
    p = os.path.normpath(p)
    if not p.startswith(f"{REPO}/"):
        return None, f"{p} is not in the repository"
    r = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{os.path.relpath(p, REPO)}"], capture_output=True)
    if r.returncode:
        return None, f"{p} is not committed"
    h = hashlib.sha256(r.stdout).hexdigest()
    return (h, "") if Path(p).is_file() and sha256(p) == h else (None, f"{p} is not the committed file")


def fill_later(path: Path) -> tuple[dict, list]:
    """The profile with each "$later" digest that has its file now, and the places still "$later", with the reason. A digest the base
    gives one of its committed files becomes the digest of the committed file the profile names in that one's place: the file named
    beside the digest, or else every file named for that one, if they are one file."""
    prof, base, raw = load(path), json.loads(BASE.read_bytes()), json.loads(Path(path).read_bytes())
    part, bpart = ({k: d[k] for k in PARTS} for d in (prof, base))
    pairs = [(b, n) for (_, b), (_, n) in zip(leaves(bpart), leaves(part)) if isinstance(b, str) and "/" in b]
    pairs += [(f"{base['modules'][m]['FD']}/{rel}", f"{prof['modules'][m]['FD']}/{rel}") for m, rels in UNDER_FD.items() for rel in rels]
    pairs = {(on_disk(b), on_disk(n)) for b, n in pairs if on_disk(b) and on_disk(n)}
    old = {b: sha256(b) for b in sorted({b for b, _ in pairs}) if b.startswith(f"{REPO}/") and Path(b).is_file()}
    new: dict = {}                                          # {the base's digest: {the file now: (its digest or None, why)}}
    for b, n in sorted(pairs):
        if b in old:
            h, why = committed(n) if b != n else (None, f"{n} is still the base's file")
            new.setdefault(old[b], {})[n] = (None, f"{n} has the base's bytes") if h == old[b] else (h, why)
    left = []

    def go(x, y, b, at, beside=()):                         # the value as written, as loaded, and the base's
        if x == LATER:
            found = {n: hw for h, files in new.items() if h.startswith(b) for n, hw in files.items()}
            found = {n: found[n] for n in beside if n in found} or found
            why = [w for h, w in found.values() if h is None]
            if not why and len({h for h, _ in found.values()}) > 1:
                why = [f"the base's one file is several different ones now: {sorted(found)}"]
            if why or not found:
                left.append(": ".join([at, "; ".join(why) or "no committed file of the base has this digest"]))
                return LATER
            return next(iter(found.values()))[0][:len(b)]
        if isinstance(x, (dict, list)):
            keys = list(x) if isinstance(x, dict) else range(len(x))
            at_ = "{}/{}" if isinstance(x, dict) else "{}[{}]"
            files = {k: (old[on_disk(b[k])], on_disk(y[k])) for k in keys if isinstance(b[k], str) and "/" in b[k] and on_disk(b[k]) in old}
            out = [go(x[k], y[k], b[k], at_.format(at, k), [n for h, n in files.values() if isinstance(b[k], str) and h.startswith(b[k])])
                   for k in keys]
            return dict(zip(keys, out)) if isinstance(x, dict) else out
        return x
    return {k: go(v, prof[k], base[k], k) if k in PARTS else v for k, v in raw.items()}, left


def check_predictions(prof: dict, reference: Path, figure: Path) -> int:
    """The deposit's reference predictions and the figure's are the profile's Stage G files: the same names, paths and digests in
    the same order, and the figure read the Stage G readout the deposit names as its source."""
    want = [(p["name"], p["path"], p["sha256"]) for p in decode(prof["modules"]["fd_g_compare"]["PREDICTIONS"])]
    got, bad = {}, []

    def read(what: str, path: Path, get):
        try:
            return get(json.loads(Path(path).read_bytes()))
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            bad.append(f"the {what} file {path} is not laid out as expected: {type(e).__name__} {e}")
    for what, path, f, h in (("deposit", reference, "source", "source_sha256"), ("figure", figure, "file", "sha256")):
        got[what] = read(what, path, lambda j: [(p["name"], p[f], p[h]) for p in j["predictions"]]) or []
    source = read("deposit", reference, lambda j: j["source"]["sha256"])
    inputs = read("figure", figure, lambda j: [x.get("bytes_digest_sha256") for x in j["inputs"].values()]) or []
    bad += [f"the {k} has {len(v)} predictions, the profile {len(want)}" for k, v in got.items() if len(v) != len(want)]
    bad += [f"{k}, {w[0]}: {g} is not the profile's {w}" for k, v in got.items() for g, w in zip(v, want) if g != w]
    if not isinstance(source, str) or len(source) != 64 or source not in inputs:
        bad.append(f"the figure did not read the deposit's Stage G readout {source}")
    for x in bad:
        print(f"[predictions] DIFFERENT: {x}", flush=True)
    if not bad:
        print(f"[predictions] the deposit and the figure hold the profile's {len(want)} files:", flush=True)
        for w in want:
            print("  " + " ".join(w), flush=True)
    return 1 if bad else 0


def dump(d: dict) -> str:
    return json.dumps(d, indent=1, ensure_ascii=False) + "\n"


def template(name: str) -> dict:
    base = json.loads(BASE.read_bytes())
    todo = {k: "$todo" for k in MACHINE_KEYS}
    machine = {c: {"runs_on": dict(todo), **({} if c in FRESH else {"upstream_made_on": dict(todo)})} for c in COMMANDS}
    return {"schema": SCHEMA, "name": name, "base_sha256": BASE_SHA256, "machine": machine, "split": {},
            "omit": {},
            "modules": {m: {k: "$todo" for k in d} for m, d in base["modules"].items()},
            "paths": {k: "$todo" for k in base["paths"]}, "flags": {k: "$todo" for k in base["flags"]},
            "inline": {f: {x: "$todo" for x in d} for f, d in base["inline"].items()}}


def out_dir(command: str, argv: list) -> Path | None:
    f = "--out-dir" if command in ("cpl-block", "vf-block", "p2") else "--run-dir"
    if any(len(n) > 2 and n != f and f.startswith(n) for n in (a.split("=", 1)[0] for a in argv)):
        return None                                         # the tools' parsers take --out for --out-dir, and the last one counts
    vals = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == f] + [a.split("=", 1)[1] for a in argv if a.startswith(f + "=")]
    return Path(vals[0]) if len(vals) == 1 else None


def holds_unmade(out: Path) -> list:
    """The run's text files that hold the stand-in for a "$later" digest."""
    return sorted(str(q.relative_to(out)) for q in out.rglob("*") if q.is_file() and not q.is_symlink()
                  and q.suffix in (".json", ".csv", ".md", ".txt", ".sha256") and UNMADE[:8].encode() in q.read_bytes())


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["step"]:                                # only steps() writes this command
        one_step(*argv[1:])
        return 0
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("extract")
    sub.add_parser("machine")
    sub.add_parser("template").add_argument("--name", required=True)
    c = sub.add_parser("check")
    c.add_argument("--profile", type=Path, required=True)
    c.add_argument("--files", action="store_true")
    sub.add_parser("fill").add_argument("--profile", type=Path, required=True)
    q = sub.add_parser("predictions")
    for k in ("profile", "reference", "figure"):
        q.add_argument(f"--{k}", type=Path, required=True)
    r = sub.add_parser("run")
    r.add_argument("--profile", type=Path, required=True)
    r.add_argument("--profile-sha256", required=True)
    r.add_argument("command", choices=sorted(COMMANDS))
    r.add_argument("args", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    if a.cmd == "extract":
        print(dump(extract()), end="")
        return 0
    if a.cmd == "machine":
        print(dump(this_machine()), end="")
        return 0
    if a.cmd == "template":
        print(dump(template(a.name)), end="")
        return 0
    if a.cmd == "check":
        prof = load(a.profile)
        print(f"[profile] {prof['name']} {prof['_sha256']}: every value stated", flush=True)
        return check_files(prof) if a.files else 0
    if a.cmd == "fill":
        new, left = fill_later(a.profile)
        print(dump(new), end="")
        print("".join(f"still {LATER}: {x}\n" for x in left), end="", file=sys.stderr)
        return 0
    if a.cmd == "predictions":
        return check_predictions(load(a.profile), a.reference, a.figure)
    prof = load(a.profile, a.profile_sha256)
    check_machine(prof, a.command)
    args = a.args[1:] if a.args[:1] == ["--"] else a.args
    out = out_dir(a.command, args)
    if out is None:
        raise Stop("give the output directory once, with its option written out (--run-dir for a chain, --out-dir otherwise)")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise Stop(f"{out} is already used: nothing is written there")
    os.environ.pop("PYTHONPATH", None)
    install(prof)
    mod, first = COMMANDS[a.command]
    M = importlib.import_module(mod)
    if a.command == "p2" and not prof["_base"]:
        omitted.check_p2(M, args, prof["omit"])
        old = omitted.old_records(prof["modules"]["fd_vf_p2"], json.loads(BASE.read_bytes())["modules"]["fd_vf_p2"], digests,
                                  prof["omit"])
        if old:
            raise Stop(f"phase 2 would put a new matrix into the base's own records: {old}")
    for step, why in prof["omit"].items():
        print(f"[profile] left out: {step}: {why}", flush=True)
    sys.argv = [str(ND / f"{mod}.py"), *first, *args]
    rc = M.main(sys.argv[1:], prof["omit"]) if a.command in FIRST else M.main(sys.argv[1:])
    if prof.get("_zen"):
        try:
            on_zen("after")                                 # before the record, so that it holds this run's real exit code
        except SystemExit as e:
            rc = e.code
    if out.is_dir():
        bad = holds_unmade(out)
        for x in bad:
            print(f"[profile] {x} holds the stand-in for a digest that is still {LATER}", file=sys.stderr, flush=True)
        rc = rc or int(bool(bad))
        with open(out / "PROFILE.json", "x") as fh:
            fh.write(dump({"profile": prof["name"], "profile_sha256": prof["_sha256"], "driver_sha256": sha256(__file__),
                           "omit_sha256": sha256(omitted.__file__), "base_sha256": BASE_SHA256,
                           "command": a.command, "argv": args, "rc": rc, "omit": prof["omit"],
                           "period_labels_in_vf": prof.get("period_labels_in_vf", False), "product_notes": prof.get("product_notes"),
                           "later": prof["_later"], "machine": this_machine()}))
    return rc


if __name__ == "__main__":
    sys.exit(main())
