#!/usr/bin/env python3
"""Build the C1 data member's E1 edges and count its potential straddlers."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))

CONFIG_TYPES = {
    "schema": str, "npz_sha256": str, "bkg_sha256": str, "eavail_ratio_sha256": type(None),
    "iters": int, "threads": int, "estimator_seed": int, "capacity": type(None),
    "refine_config": str, "edge_set": str, "max_bin": int, "offset": float, "lightgbm": str,
}
CONFIG_VALUES = {"schema": "c1-config/1", "refine_config": "R", "edge_set": "E1", "max_bin": 255, "offset": 0.0}
RECEIPT = "c1-data-edges.json"
RECEIPT_KEYS = {"config_sha256", "index_sha256", "member", "code_sha256"}
ROLES = ("clf1", "reg", "clf2", "ref")
CODE_FILES = (Path(__file__).name, "fb_pilot_s.py", "fb_pilot_probe.py", "fb_pilot_edges.py")


class Refusal(Exception):
    pass


class Captured(Exception):
    def __init__(self, mats, exp):
        self.mats, self.exp = mats, exp


def sha256_path(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def json_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Refusal("duplicate JSON key")
    return obj


def load_config(spec: str) -> tuple[object, str]:
    path, sep, want = spec.rpartition(":")
    if not sep or not path or not re.fullmatch(r"[0-9a-f]{64}", want):
        raise Refusal("--config requires PATH:SHA256")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != want:
        raise Refusal("C1 config SHA256 mismatch")
    return json.loads(raw, object_pairs_hook=json_object), want


def check_config(config) -> None:
    if not isinstance(config, dict) or config.keys() != CONFIG_TYPES.keys():
        raise Refusal("C1 config has missing or extra keys")
    for key, kind in CONFIG_TYPES.items():
        if type(config[key]) is not kind:
            raise Refusal(f"C1 config has the wrong type for {key}")
    for key, value in CONFIG_VALUES.items():
        if config[key] != value:
            raise Refusal(f"C1 config requires {key} = {value!r}")
    for key in ("npz_sha256", "bkg_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", config[key]):
            raise Refusal(f"C1 config has an invalid {key}")


def read_config(spec: str) -> tuple[dict, str]:
    config, digest = load_config(spec)
    check_config(config)
    return config, digest


def parse_runner_args(argv: list[str]) -> argparse.Namespace:
    options = {arg.split("=", 1)[0] for arg in argv if arg.startswith("--")}
    if any("--out".startswith(option) for option in options):
        raise Refusal("the runner's --out is reserved")
    slurm = os.environ.get("SLURM_CPUS_PER_TASK")
    if slurm is not None:
        if not slurm.isdecimal():
            raise Refusal("SLURM_CPUS_PER_TASK must be a decimal integer")
        int(slurm)  # The runner converts its default even with explicit --threads.
    if "--threads" not in options:
        raise Refusal("give --threads explicitly")

    # Mirror s5p_numerics.main's parser so the runner only sees validated arguments.
    ap = argparse.ArgumentParser(prog="s5p_numerics.py", add_help=False)
    ap.add_argument("--npz", type=Path, required=True)
    ap.add_argument("--bkg", type=Path, required=True)
    ap.add_argument("--expect-npz-sha256", required=True)
    ap.add_argument("--expect-bkg-sha256", required=True)
    ap.add_argument("--config", choices=("R",), default="R")
    ap.add_argument("--capacity")
    ap.add_argument("--iters", type=int, default=5)
    ap.add_argument("--construction", choices=("data", "pseudo"), required=True)
    ap.add_argument("--truth", default="nominal")
    ap.add_argument("--amplitude", type=float, default=0.0)
    ap.add_argument("--eavail-ratio", type=Path)
    ap.add_argument("--pseudo-seed", type=int)
    ap.add_argument("--pseudo-seeds")
    ap.add_argument("--fixed-split-seed", type=int)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--estimator-seed", type=int, default=42)
    ap.add_argument("--threads", type=int, required=True)
    ap.add_argument("--tag", required=True)
    return ap.parse_args(argv)


def check_data_rule(ns: argparse.Namespace, config: dict) -> None:
    expected = {
        "construction": "data", "pseudo_seed": None, "pseudo_seeds": None, "fixed_split_seed": None,
        "truth": "nominal", "amplitude": 0.0, "pairs": "-:-", "capacity": None,
        "expect_npz_sha256": config["npz_sha256"], "expect_bkg_sha256": config["bkg_sha256"],
        "iters": config["iters"], "threads": config["threads"], "estimator_seed": config["estimator_seed"],
        "config": config["refine_config"],
        "eavail_ratio": None,  # a truth reweight that only pseudo-data uses
    }
    for key, value in expected.items():
        if getattr(ns, key) != value:
            raise Refusal(f"data rule requires --{key.replace('_', '-')} = {value!r}")


@contextmanager
def rebound(module, **names):
    saved = {name: getattr(module, name) for name in names}
    try:
        for name, value in names.items():
            setattr(module, name, value)
        yield
    finally:
        for name, value in saved.items():
            setattr(module, name, value)


def capture(argv: list[str]):
    import fb_pilot_probe
    import numpy as np
    import s5p_numerics

    def stop(exp, *args, **kwargs):
        raise Captured(fb_pilot_probe.role_matrices(exp, np.float32), exp)

    with TemporaryDirectory(prefix="fs4-c1-data-") as scratch:
        with rebound(s5p_numerics, unfold_one=stop):
            try:
                code = s5p_numerics.main([*argv, "--out", scratch])
            except Captured as captured:
                return captured.mats, captured.exp
            except SystemExit as exc:
                code = exc.code
    raise Refusal(f"s5p_numerics exited with code {code} before capture")


def code_digests() -> dict:
    return {name: sha256_path(_ND / name) for name in CODE_FILES}


def write_json(path: Path, record: dict) -> None:
    contents = json.dumps(record, indent=2, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8") as fh:
        fh.write(contents)


def data_member(argv: list[str]):
    import fb_pilot_s
    import fs4_t1_members

    mats, exp = capture(argv)
    refs = fb_pilot_s.references(exp, mats)
    sim_fit = {role: refs[role]["sim_fit"] for role in ROLES}
    member = fs4_t1_members.member_digest(fs4_t1_members.components(mats, sim_fit))
    return mats, refs, sim_fit, member


def prep(out: Path, argv: list[str], ns: argparse.Namespace, config: dict, config_sha: str) -> None:
    import fb_pilot_edges
    import fb_pilot_s

    if fb_pilot_s.o3_check()["lightgbm"] != config["lightgbm"]:
        raise Refusal("O3 LightGBM version differs from the C1 config")
    mats, refs, _, member = data_member(argv)
    names, _ = fb_pilot_s.prep_rebindings({"last": (mats, refs), "ns": ns})
    edge_set = config["edge_set"]
    with rebound(fb_pilot_edges, **names):
        fb_pilot_edges.build_edges(mats, out, {edge_set: fb_pilot_edges.SETS[edge_set]})
    raw = (out / "INDEX.json").read_bytes()
    roles = json.loads(raw)["sets"][edge_set]["roles"]
    if not isinstance(roles, dict) or not set(ROLES).issubset(roles):
        raise Refusal("INDEX.json is missing at least one E1 role")
    write_json(out / RECEIPT, {"config_sha256": config_sha, "index_sha256": hashlib.sha256(raw).hexdigest(),
                              "member": member, "code_sha256": code_digests()})


def dstrad(edges: Path, out: Path, argv: list[str], config: dict, config_sha: str) -> None:
    import fb_pilot_edges
    import fb_pilot_s
    import numpy as np

    record = json.loads((edges / RECEIPT).read_bytes(), object_pairs_hook=json_object)
    if not isinstance(record, dict) or record.keys() != RECEIPT_KEYS:
        raise Refusal("C1 edge receipt has missing or extra keys")
    if record["config_sha256"] != config_sha:
        raise Refusal("C1 edge receipt config SHA256 mismatch")
    index = edges / "INDEX.json"
    index_sha = sha256_path(index)
    if record["index_sha256"] != index_sha:
        raise Refusal("C1 edge receipt INDEX.json SHA256 mismatch")
    mats, _, sim_fit, member = data_member(argv)
    if record["member"] != member:
        raise Refusal("C1 edge receipt member digest mismatch")

    counts = {}
    for role in ROLES:
        fit, scored = mats[role]
        intended = fb_pilot_edges.load_intended(index, config["edge_set"], role)
        if len(intended) != fit.shape[1]:
            raise Refusal(f"{role} has the wrong number of intended feature lists")
        for feature, bounds in enumerate(intended):
            if np.shape(bounds) != (config["max_bin"],) or bounds[-1] != np.inf:
                raise Refusal(f"{role} feature {feature} requires {config['max_bin']} bounds ending in +inf")
        potential = fb_pilot_s.potential(fit, scored, sim_fit[role], intended)
        counts[role] = [{"sim": row["simulation"], "obs": row["observed"]} for row in potential]
    if sha256_path(index) != index_sha:
        raise Refusal("INDEX.json changed during D-STRAD")
    write_json(out, {"schema": "c1-dstrad/1", "counts": counts, "index_sha256": index_sha,
                     "config_sha256": config_sha, "code_sha256": code_digests()})


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(description=__doc__)
    modes = ap.add_subparsers(dest="mode", required=True)
    prepare = modes.add_parser("prep", allow_abbrev=False)
    prepare.add_argument("--config", required=True)
    prepare.add_argument("--edges-out", type=Path, required=True)
    count = modes.add_parser("dstrad", allow_abbrev=False)
    count.add_argument("--config", required=True)
    count.add_argument("--edges", type=Path, required=True)
    count.add_argument("--out", type=Path, required=True)
    status = 2
    try:
        cut = argv.index("--") if "--" in argv else len(argv)
        args = ap.parse_args(argv[:cut])
        if cut == len(argv):
            raise Refusal("separate the s5p_numerics arguments with --")
        runner_argv = argv[cut + 1:]
        config, config_sha = read_config(args.config)
        ns = parse_runner_args(runner_argv)
        check_data_rule(ns, config)
        if args.mode == "prep":
            if args.edges_out.exists() or args.edges_out.is_symlink():
                raise Refusal(f"{args.edges_out} already exists")
            status = 5
            prep(args.edges_out, runner_argv, ns, config, config_sha)
        else:
            status = 4
            dstrad(args.edges, args.out, runner_argv, config, config_sha)
    except SystemExit as exc:
        return exc.code
    except Exception as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return status
    return 0


if __name__ == "__main__":
    sys.exit(main())
