#!/usr/bin/env python3
"""Read the G5 data-rounding and A3 seed-movement clauses for a candidate.

The report holds relative differences only, never an unfolded data value.
"""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from string import hexdigits
from unittest.mock import patch

import numpy as np

import s1_assemble
from s5p_stage2_analyze import Cells, load
from s5c_coverage import reported_functionals
from s5e_analyze_candidate import sigma_from, load_fn


PINS = {
    "config": "",
    "stage1": "def4c67cfb59f5ae",
    "s5c_contract": "",
    "s5p_receipt": "0daa7cd8a677a38a",
    "s5e_assess": "84266e309d1aae0d",
    "amendment": "f6d3791c78154e31",
    "h2_definition": "b67907615fe2e903",
    "data_boot_pins": "93f5f2e1c4dc8d52",
}
DATA = ("data_base", "data_jit1", "data_jit2")
PROBES = ("probe_base", "probe_seed43", "probe_perm1", "probe_perm2")
CELLS16 = [f"R{c:02d}" for c in range(16)]
DATA_BOOTS = {f"boot_b{b}.npz": f"/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/boot/boot_b{b}.npz"
              for b in range(1, 101)}  # the name there, and the key of its recorded sum
FAMILIES = {"J": 109, "H2": 32, "EW": 42}
EXCLUDED = ("H2_2", "H2_10", "H2_14")
EXCLUSION_REASON = "FSD erratum 2: zero simulated truth weight"
WITNESS_OUTCOMES = ("HOLDS", "JITTER NOT APPLIED", "PREMISE FAILED", "INVALID")
ON_DATA = {"construction": "data", "pseudo_seed": None, "bootstrap_seed": None, "estimator_seed": 42, "config": "R",
           "capacity": None}
ON_PROBE = {"bkg_mode": "negweight-refined", "pseudo_seed": 800000, "truth": "nominal", "amplitude": 0.0,
            "no_background": False, "prior_matches_truth": False, "estimator_seed": 42, "permute_seed": None}
# What the runner itself recorded in each product.
RAN = {"data_base": ON_DATA | {"jitter_seed": None}, "data_jit1": ON_DATA | {"jitter_seed": 1},
       "data_jit2": ON_DATA | {"jitter_seed": 2}, "probe_base": ON_PROBE,
       "probe_seed43": ON_PROBE | {"estimator_seed": 43}, "probe_perm1": ON_PROBE | {"permute_seed": 1},
       "probe_perm2": ON_PROBE | {"permute_seed": 2}}
# Keys that the runner writes only for another kind of run: the data, or a bootstrap replica.
NOT_ON_PROBE = ("data", "bootstrap_seed")
# What all seven share, and its name in the C1 config.
SHARED = {"input_npz_sha256": "npz_sha256", "bkg_dump_sha256": "bkg_sha256", "iters": "iters", "threads": "threads"}
SOURCES = {"data": DATA, "probe800000": PROBES}
# The programs that every row runs through. Each product also names the other repository files it had loaded.
CODE = {f"nd-unfolding/{name}.py" for name in (
    "c1_g5_row", "fs4_c1_data", "fb_pilot_s", "fb_pilot_probe", "fb_pilot_edges", "fb_pilot_gates", "s5p_numerics",
    "s5e_candidate", "s5n_pseudo", "s5c_unfold", "omnifold_nn_core")}
EMPTY_SEED_CLAUSE = ("C1's settings draw no random numbers, so the seed clause passes by construction. "
                     "It tests nothing about C1's stability.")
LIMITS = ("rounding_median_max_sigma", "rounding_max_sigma", "seed_movement_max_sigma")


class Refusal(Exception):
    """A binding input or contract requirement failed."""


class Invalid(Exception):
    """A required input could not be read or did not supply valid operands."""


def read_bytes(path, record):
    try:
        content = Path(path).read_bytes()
    except Exception as exc:
        raise Invalid(f"{path}: {type(exc).__name__}: {exc}") from exc
    record["sha256"] = sha256(content).hexdigest()
    return content


def pinned_json(spec, prefix, record):
    path, separator, expected = spec.rpartition(":")
    if not separator or not path or len(expected) != 64 or any(c not in hexdigits for c in expected):
        raise Refusal(f"{spec}: expected PATH:SHA256")
    expected = expected.lower()
    record.update(path=path, expected_sha256=expected)
    content = read_bytes(path, record)
    if record["sha256"] != expected or not record["sha256"].startswith(prefix):
        raise Refusal(f"{path}: SHA-256 mismatch or required pin {prefix} does not match")
    try:
        return json.loads(content)
    except Exception as exc:
        raise Invalid(f"{path}: {type(exc).__name__}: {exc}") from exc


def read_products(inputs):
    products = {}
    paths = {}
    seen = {}
    duplicates = []
    for role in DATA + PROBES:
        record = inputs[role]
        path = record["path"]
        if path in paths:
            content, record["sha256"] = paths[path]
        else:
            content = read_bytes(path, record)
            paths[path] = content, record["sha256"]
        products[role] = content
        digest = record["sha256"]
        if digest in seen:
            duplicates.append(f"{role} and {seen[digest]} have the same product SHA-256 ({digest})")
        else:
            seen[digest] = role
    if duplicates:
        raise Refusal(*duplicates)
    return products


def product_meta(content):
    with np.load(BytesIO(content), allow_pickle=False) as archive:
        return json.loads(str(archive["meta"]))


def check_identity(products, candidate, report):
    """Each product is the run its role names, by the runner's own record. All seven share config, inputs and code; the
    rows on one input share its edges."""
    errors, shared, edges, code = [], {}, {}, {}
    for role, content in products.items():
        meta = product_meta(content)
        g5 = meta["g5"]
        wrong = [key for key, value in RAN[role].items() if key not in meta or meta[key] != value]
        wrong += [key for key in NOT_ON_PROBE if role in PROBES and meta.get(key) is not None]
        wrong += [key for key, value in (("candidate", candidate), ("role", role)) if g5.get(key) != value]
        if wrong:
            errors.append(f"{role}: another run's product ({', '.join(wrong)})")
        for key, value in [(key, meta.get(key)) for key in SHARED] + [("config_sha256", g5.get("config_sha256"))]:
            if value is None or shared.setdefault(key, value) != value:
                errors.append(f"{role}: {key} is missing or differs from the other products'")
        source = next(name for name, roles in SOURCES.items() if role in roles)
        index = g5.get("edges_index_sha256")
        if not index or edges.setdefault(source, index) != index:
            errors.append(f"{role}: edges_index_sha256 is missing or differs from the other {source} products'")
        files = g5.get("code_sha256")
        # Two rows may load different files, but a file that both loaded has one sum.
        other = sorted(name for name, value in (files or {}).items() if code.setdefault(name, value) != value)
        if not files or other:
            errors.append(f"{role}: code_sha256 is missing or differs from the other products' ({', '.join(other)})")
    if errors:
        raise Refusal(*errors)
    report.update(shared=shared, edges_index_sha256=edges, code_of_the_rows=code)


def check_config(products, config, report):
    """The seven ran with the config that the command line names, and each recorded the programs it ran through."""
    errors = [f"{key}: the products have another value than the config" for key, name in SHARED.items()
              if report["shared"][key] != config.get(name)]
    if report["shared"]["config_sha256"] != report["inputs"]["config"]["sha256"]:
        errors.append("config_sha256: the products were made with another config")
    if report["edges_index_sha256"] != config.get("edges_index_sha256"):
        errors.append("edges_index_sha256: the products have other edges than the config")
    for role, content in products.items():
        absent = sorted(CODE - product_meta(content)["g5"]["code_sha256"].keys())
        if absent:
            errors.append(f"{role}: code_sha256 lacks {', '.join(absent)}")
    if errors:
        raise Refusal(*errors)


def check_witnesses(products, report):
    outcomes = report["witnesses"] = {}
    errors = []
    for role, content in products.items():
        try:
            outcome = product_meta(content)["g5"]["witnesses"]["outcome"]
            if outcome not in WITNESS_OUTCOMES:
                raise ValueError(f"unknown witness outcome {outcome!r}")
        except Exception as exc:
            errors.append(f"{role}: invalid G5 witness ({type(exc).__name__}: {exc})")
            outcome = "INVALID"
        outcomes[role] = outcome
    if errors:
        report["errors"] = errors
        return "INVALID"
    return next((outcome for outcome in outcomes.values() if outcome != "HOLDS"), "HOLDS")


def checked_vector(value, size, label):
    if np.shape(value) != (size,):
        raise Refusal(f"{label}: expected a vector of length {size}")
    return np.asarray(value, dtype=float)


def data_layout(cells, stage1, receipt):
    names = []
    truth, sigma = [], []
    n1 = receipt["study_N"]["N1_data"]
    for family, count in FAMILIES.items():
        if len(cells.names[family]) != count:
            raise Refusal(f"Cells.names[{family}]: expected {count} names")
        names.extend(cells.names[family])
        truth.append(checked_vector(stage1["mc"][family]["truth_denominator"], count,
                                    f"{family} truth_denominator"))
        sigma.append(checked_vector(n1[family]["sigma_boot_rel"], count, f"{family} sigma_boot_rel"))
    if len(set(names)) != len(names):
        raise Refusal("Cells.names contains duplicate names")
    sigma = np.concatenate(sigma)
    for label, values in (("truth_denominator", np.concatenate(truth)), ("sigma_boot_rel", sigma)):
        zeros = {name for name, value in zip(names, values) if value == 0.0}
        if zeros != set(EXCLUDED):
            raise Refusal(f"{label}: zero-valued names {sorted(zeros)} must equal {list(EXCLUDED)}")
    return names, sigma


def data_values(cells, products):
    """The data stay sealed: no message here quotes an exception, which could hold a value."""
    values = []
    flat_length = len(cells.vol)
    for role in DATA:
        try:
            flat = np.asarray(load(BytesIO(products[role]))["xsec_flat"])
        except Exception as exc:
            raise Invalid(f"{role}: unreadable product ({type(exc).__name__})") from None
        if flat.shape != (flat_length,):
            raise Invalid(f"{role}: xsec_flat must be 1-D with length {flat_length}, got {flat.shape}")
        try:
            integrals = cells.of(flat)
            values.append(np.concatenate([integrals[family] for family in FAMILIES]))
        except Exception as exc:
            raise Invalid(f"{role}: the functionals failed ({type(exc).__name__})") from None
    return np.asarray(values)


def json_number(value):
    """Keep nonfinite values explicit while emitting standard JSON."""
    return float(value) if np.isfinite(value) else str(float(value))


def data_operands(cells, stage1, receipt, products, report):
    names, sigma = data_layout(cells, stage1, receipt)
    values = data_values(cells, products)
    errors = []
    excluded = report["excluded"] = {}
    for name in EXCLUDED:
        measured = values[:, names.index(name)]
        excluded[name] = {"reason": EXCLUSION_REASON,
                          "is_zero": {role: bool(value == 0.0) for role, value in zip(DATA, measured)}}
        errors.extend(f"{name}: {role} F must be exactly 0.0" for role, value in zip(DATA, measured)
                      if value != 0.0)

    graded = np.array([name not in EXCLUDED for name in names])
    names = [name for name, keep in zip(names, graded) if keep]
    base, jit1, jit2 = values[:, graded]
    sigma = sigma[graded]
    for name, b, j1, j2, s in zip(names, base, jit1, jit2, sigma):
        if not np.isfinite(b) or b == 0.0:
            errors.append(f"{name}: data_base F must be finite and nonzero")
        if not np.isfinite(j1):
            errors.append(f"{name}: data_jit1 F must be finite")
        if not np.isfinite(j2):
            errors.append(f"{name}: data_jit2 F must be finite")
        if not np.isfinite(s) or s <= 0.0:
            errors.append(f"{name}: sigma_boot_rel must be finite and positive")
    if errors:
        raise Invalid(*errors)
    return names, base, jit1, jit2, sigma


def seed_sigma(directory, U, seeds, record):
    # sigma_from opens boot_b*.npz through numpy.load. Bind each read to its report digest.
    files = {directory / f"boot_b{seed}.npz" for seed in range(seeds[0], seeds[1] + 1)}
    numpy_load = np.load

    def load_boot(file, *args, **kwargs):
        path = Path(file)
        if path not in files:
            raise Invalid(f"unexpected K5 bootstrap file: {path}")
        entry = record.setdefault(path.name, {"path": str(path)})
        try:
            return numpy_load(BytesIO(read_bytes(path, entry)), *args, **kwargs)
        except Invalid:
            raise
        except Exception as exc:
            raise Invalid(f"{path}: {type(exc).__name__}: {exc}") from exc

    with patch.object(np, "load", load_boot):
        sig, reps = sigma_from(directory, U, *seeds)
    if set(record) != {path.name for path in files}:
        raise Invalid("sigma_from did not read the full K5 bootstrap file list")
    return np.asarray(sig, dtype=float), np.asarray(reps, dtype=float)


def seed_operands(contract, assess, amendment, directory, products, report):
    U, names = reported_functionals(contract)
    if names != assess["functional_names"]:
        raise Refusal("s5c reported functional names do not match assess functional_names")

    seeds = amendment["development"]["K5"]["bootstrap_seeds"]
    sig, reps = seed_sigma(directory, U, seeds, report["inputs"]["s5e_sigma_dir"]["files"])
    if sig.shape != (len(names),) or reps.shape != (seeds[1] - seeds[0] + 1, len(names)):
        raise Invalid("unexpected K5 sigma or replica shape")
    bad = [name for name, s in zip(names, sig) if not np.isfinite(s) or s <= 0.0]
    if bad:
        raise Invalid(*(f"{name}: K5 sigma must be finite and positive" for name in bad))
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        rel_pct = (100 * sig / np.abs(reps.mean(0))).tolist()
    actual = np.asarray(rel_pct, dtype=np.float64).view(np.uint64)
    expected = np.asarray(assess["sigma_rel_pct"], dtype=np.float64).view(np.uint64)
    if not np.array_equal(actual, expected):
        raise Invalid("recomputed sigma_rel_pct differs bit for bit from the assessment")

    values = {}
    for role in PROBES:
        try:
            f = np.asarray(load_fn(BytesIO(products[role]), U)["f"], dtype=float)
            if f.shape != sig.shape or not np.isfinite(f).all():
                raise ValueError("expected one finite F per assessment functional")
        except Exception as exc:
            raise Invalid(f"{role}: {type(exc).__name__}: {exc}") from exc
        values[role] = f
    base, seed43 = (np.load(BytesIO(products[role]), allow_pickle=False)["xsec_flat"] for role in PROBES[:2])
    return sig, values, base.dtype == seed43.dtype and base.tobytes() == seed43.tobytes()


def measure(report, limits, data, seed):
    names, base, jit1, jit2, sigma = data
    sig, probes, same_bits = seed
    report["seed43_same_bits_as_42"] = same_bits
    if same_bits and report["candidate"] == "C1":
        report["seed_clause"] = EMPTY_SEED_CLAUSE
    with np.errstate(over="ignore"):
        r1, r2 = jit1 / base - 1, jit2 / base - 1
        d = np.maximum(np.abs(r1), np.abs(r2)) / sigma
        median, maximum = np.median(d), d.max()
        movements = {role.removeprefix("probe_"): (np.abs(probes[role] - probes["probe_base"]) / sig).max()
                     for role in PROBES[1:]}
    report.update(graded={name: {"r1": json_number(a), "r2": json_number(b),
                                 "d": json_number(delta), "sigma": float(s)}
                          for name, a, b, delta, s in zip(names, r1, r2, d, sigma)},
                  median=json_number(median), max=json_number(maximum), argmax=names[d.argmax()],
                  m_p={role: json_number(value) for role, value in movements.items()})
    median_limit, max_limit, seed_limit = limits
    return (median <= median_limit and maximum <= max_limit
            and all(value <= seed_limit for value in movements.values()))


def cells16(products, definition, boot_dir, pins, limits):
    """V1 (A3R16-AMENDMENT-1, section 1) with the candidate's products: per reported cell, the larger of the two jitters'
    movements over the SD of the 100 data bootstraps. Reported beside G5, not gated."""
    matrix = s1_assemble.functional_matrix(s1_assemble.fine_map(Path(definition)))
    boots = []
    for name, key in DATA_BOOTS.items():
        content = (boot_dir / name).read_bytes()
        if sha256(content).hexdigest() != pins["inputs"][key]["sha256"]:
            raise Refusal(f"{name} is not the recorded data bootstrap")
        boots.append(load_fn(BytesIO(content), matrix)["f"])
    base, *jittered = (load_fn(BytesIO(products[role]), matrix)["f"] for role in DATA)
    d = np.max([np.abs(f - base) for f in jittered], axis=0) / np.std(boots, axis=0, ddof=1)
    if d.shape != (len(CELLS16),) or not np.isfinite(d).all():
        raise Refusal("not one finite number per cell")
    median, maximum = float(np.median(d)), float(d.max())
    return {"V1": "PASS" if median <= limits[0] and maximum <= limits[1] else "FAIL", "median": median, "max": maximum,
            "argmax": CELLS16[int(d.argmax())], "d": dict(zip(CELLS16, d.tolist()))}


def beside(report, *args):
    """No verdict depends on the 16 cells, so what goes wrong here is only named. The files hold data: no other text."""
    try:
        report["cells16"] = cells16(*args)
    except Refusal as exc:
        report["cells16"] = {"error": str(exc)}
    except (Exception, SystemExit) as exc:
        report["cells16"] = {"error": type(exc).__name__}
    report["cells16"]["gated"] = False


def evaluate(args, report):
    inputs = report["inputs"]
    products = read_products(inputs)
    witness = check_witnesses(products, report)
    if witness != "HOLDS":
        return witness
    check_identity(products, args.candidate, report)

    config, stage1, contract, receipt, assess, amendment, _, boot_pins = (
        pinned_json(getattr(args, key), prefix, inputs[key]) for key, prefix in PINS.items()
    )
    check_config(products, config, report)
    criteria = amendment.get("criteria")
    if not isinstance(criteria, dict):
        raise Refusal("amendment criteria missing or malformed")
    missing = [key for key in LIMITS if key not in criteria]
    if missing:
        raise Refusal(f"amendment criteria missing: {', '.join(missing)}")
    limits = [criteria[key] for key in LIMITS]
    data = data_operands(Cells(stage1, contract), stage1, receipt, products, report)
    seed = seed_operands(contract, assess, amendment, args.s5e_sigma_dir, products, report)
    verdict = "PASS" if measure(report, limits, data, seed) else "FAIL"
    beside(report, products, inputs["h2_definition"]["path"], args.data_boot_dir, boot_pins, limits)
    return verdict


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True)
    for key in PINS:
        parser.add_argument("--" + key.replace("_", "-"), required=True, metavar="PATH:SHA256")
    for role in DATA + PROBES:
        parser.add_argument("--" + role.replace("_", "-"), required=True, type=Path)
    parser.add_argument("--s5e-sigma-dir", required=True, type=Path)
    parser.add_argument("--data-boot-dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    inputs = {}
    for key in PINS:
        path, _, expected = getattr(args, key).rpartition(":")
        inputs[key] = {"path": path, "expected_sha256": expected}
    inputs.update({role: {"path": str(getattr(args, role))} for role in DATA + PROBES})
    inputs["s5e_sigma_dir"] = {"path": str(args.s5e_sigma_dir), "files": {}}
    report = {"schema": "g5-readout/2", "candidate": args.candidate, "inputs": inputs,
              "probe_experiment": 800000}
    try:
        report["code_sha256"] = sha256(Path(__file__).read_bytes()).hexdigest()
        verdict = evaluate(args, report)
    except Refusal as exc:
        verdict = "REFUSED"
        report["errors"] = list(exc.args)
    except Invalid as exc:
        verdict = "INVALID"
        report["errors"] = list(exc.args)
    except Exception as exc:
        verdict = "INVALID"
        report["errors"] = [f"{type(exc).__name__}: {exc}"]
    report["verdict"] = verdict
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return {"PASS": 0, "FAIL": 1, "REFUSED": 3}.get(verdict, 2)


if __name__ == "__main__":
    raise SystemExit(main())
