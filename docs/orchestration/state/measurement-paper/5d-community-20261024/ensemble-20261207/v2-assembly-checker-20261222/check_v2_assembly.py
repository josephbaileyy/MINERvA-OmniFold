#!/usr/bin/env python3
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import tempfile

import numpy as np


# FORMAT.md §§1–3
CLASSES = ("central", "stat", "seed", "universe", "lateral")
AXES = ("pt", "pz", "eavail", "q3", "W")
UNION = (17, 16, 7, 7, 6)
FINE = (14, 16, 7, 7, 6)
DETECTOR = ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton", "MinosEfficiency")
MINOS = "Muon_Energy_MINOS"
LATERALS = ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", MINOS)
# FORMAT.md §3, universe band table
UNIVERSE_COUNTS = {
    "Flux": 100, "2p2h": 3,
    "AGKYxF1pi": 2, "AhtBY": 2, "BhtBY": 2, "CCQEPauliSupViaKF": 2,
    "CV1uBY": 2, "CV2uBY": 2, "EtaNCEL": 2, "FrAbs_N": 2, "FrAbs_pi": 2,
    "FrCEx_N": 2, "FrCEx_pi": 2, "FrElas_N": 2, "FrElas_pi": 2, "FrInel_N": 2,
    "FrPiProd_N": 2, "FrPiProd_pi": 2, "HighQ2": 2, "LowQ2": 2, "MFP_N": 2,
    "MFP_pi": 2, "MaCCQE": 2, "MaNCEL": 2, "MaRES": 2, "MvRES": 2, "NormDISCC": 2,
    "NormNCRES": 2, "RDecBR1gamma": 2, "Rvn1pi": 2, "Rvn2pi": 2, "Rvp2pi": 2,
    "Theta_Delta2Npi": 2, "VecFFCCQEshape": 2,
    "GEANT_Neutron": 2, "GEANT_Pion": 2, "GEANT_Proton": 2, "MinosEfficiency": 2,
}
FLUX_COUNT = UNIVERSE_COUNTS["Flux"]
GRID_DECLARATIONS = ()
CHECK_REL = 1e-12
COMPARE_REL = 1e-13
INDEPENDENCE = (
    "Not independent of the assembler for two file formats: the product identity hash "
    "and the ensemble-inputs/1 manifest. Their description was written from the module "
    "that defines them."
)


class Refusal(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Refusal(reason)


@contextmanager
def reading(label):
    try:
        yield
    except Refusal as error:
        raise Refusal(f"{label}: {error}") from None
    except Exception:
        raise Refusal(f"{label}: unreadable or invalid data") from None


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def json_object(raw):
    def pairs(items):
        obj = {}
        for key, value in items:
            require(key not in obj, f"repeated key {key}")
            obj[key] = value
        return obj

    def number(string):
        value = float(string)
        require(math.isfinite(value), "non-finite JSON number")
        return value

    def constant(_):
        raise Refusal("non-finite JSON number")

    obj = json.loads(raw, object_pairs_hook=pairs, parse_float=number, parse_constant=constant)
    require(isinstance(obj, dict), "expected JSON object")
    return obj


def keys(obj, names):
    require(isinstance(obj, dict), "expected object")
    expected = set(names.split())
    missing = expected - obj.keys()
    extra = obj.keys() - expected
    require(not missing, "missing key " + ", ".join(sorted(missing)))
    require(not extra, "unknown key " + ", ".join(sorted(extra)))


def text_value(value):
    return isinstance(value, str) and bool(value)


def relative(value):
    require(text_value(value), "empty or invalid relative path")
    path = Path(value)
    require(not path.is_absolute() and path.parts and ".." not in path.parts,
            "invalid relative path")
    return path


def checked(raw, expected):
    require(digest(expected) and sha(raw) == expected, "sha256 mismatch")
    return raw


def pinned(root, pin, extra=""):
    keys(pin, "path sha256 " + extra)
    require(text_value(pin["path"]), "invalid path")
    return checked((root / pin["path"]).read_bytes(), pin["sha256"])


@contextmanager
def npz(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        require(isinstance(archive, np.lib.npyio.NpzFile), "expected npz")
        require(len(archive.files) == len(set(archive.files)), "repeated npz array")
        yield archive


def metadata(array):
    require(array.shape == () and array.dtype.kind in "US", "meta must be a JSON string")
    return json_object(array.item())


def numeric(array, shape, label, dtype=None, positive=False, nonnegative=False):
    require(array.shape == shape, f"{label} shape")
    require(array.dtype.kind in "fiu" and (dtype is None or array.dtype == np.dtype(dtype)),
            f"{label} dtype")
    require(np.isfinite(array).all(), f"{label} non-finite")
    if positive:
        require((array > 0).all(), f"{label} must be positive")
    if nonnegative:
        require((array >= 0).all(), f"{label} negative")
    return array


def same(value, expected, label):
    require(type(value) is type(expected) and value == expected, f"{label} mismatch")


# FORMAT.md §§1, 6 and FORMAT-SUPPLEMENT.md, ensemble-inputs/1
def read_inputs(raw):
    inp = json_object(raw)
    keys(inp, "schema definition mode binning h2_definition n_stat seeds seed_tag universe_tag "
         "input_npz_sha256 bkg_dump_sha256 normalization_fraction flux_constraint x01 "
         "input_manifests weight_dirs cmodel classes")
    same(inp["schema"], "v2-s1-inputs/1", "schema")
    require(inp["definition"] in ("135", "139"), "definition must be the string 135 or 139")
    plumbing = inp["mode"] == "plumbing"
    if not plumbing:
        same(inp["mode"], "assembly", "mode")
    require(type(inp["n_stat"]) is int and inp["n_stat"] >= 2, "n_stat")
    seeds = inp["seeds"]
    keys(seeds, "stat_seed others replicas")
    require(type(seeds["replicas"]) is int and seeds["replicas"] >= 1
            and (plumbing or seeds["replicas"] <= inp["n_stat"]), "replicas")
    require(type(seeds["stat_seed"]) is int and isinstance(seeds["others"], list)
            and seeds["others"] and all(type(s) is int for s in seeds["others"]), "seeds")
    require(len(set([seeds["stat_seed"], *seeds["others"]])) == 1 + len(seeds["others"]),
            "seed named twice")
    for key in ("seed_tag", "universe_tag"):
        require(text_value(inp[key]) and re.fullmatch(r"[A-Za-z0-9_-]+", inp[key]), key)
    for key in ("input_npz_sha256", "bkg_dump_sha256"):
        require(digest(inp[key]), key)
    same(inp["normalization_fraction"], 0.014, "normalization_fraction")
    if plumbing:
        classes = inp["classes"]
        require(isinstance(classes, dict) and classes, "classes must be a non-empty object")
        extra = classes.keys() - set(CLASSES)
        require(not extra, "unknown class " + ", ".join(sorted(extra)))
    else:
        require(inp["cmodel"] is not None, "cmodel is null")
        keys(inp["classes"], " ".join(CLASSES))
    keys(inp["weight_dirs"], "bank detector")
    for key in inp["weight_dirs"]:
        with reading(f"weight_dirs.{key}"):
            relative(inp["weight_dirs"][key])
    require(isinstance(inp["input_manifests"], list) and (plumbing or inp["input_manifests"]),
            "input_manifests")
    return inp


def input_sources(root, inp):
    sources = {}
    for pin in inp["input_manifests"]:
        with reading("input_manifests"):
            manifest = json_object(pinned(root, pin))
            keys(manifest, "schema definition inputs")
            same(manifest["schema"], "ensemble-inputs/1", "schema")
            same(manifest["definition"], inp["definition"], "definition")
            require(isinstance(manifest["inputs"], list) and manifest["inputs"], "inputs")
            names = set()
            for entry in manifest["inputs"]:
                keys(entry, "name sha256 receipt")
                name = relative(entry["name"]).parts
                require(name not in names, "repeated input name")
                names.add(name)
                if entry["receipt"] is not None or inp["definition"] != "135":
                    relative(entry["receipt"])
                value = entry["sha256"]
                require(digest(value), "input sha256")
                require(name not in sources or sources[name] == value, "conflicting input digests")
                sources[name] = value
    return sources


def source_digest(sources, suffix):
    parts = Path(suffix).parts
    matches = [value for name, value in sources.items() if name[-len(parts):] == parts]
    require(len(matches) == 1, f"missing or ambiguous input digest for {suffix}")
    return matches[0]


# FORMAT.md §§1, 4
def flux_weights(raw):
    weights = {}
    for line in raw.decode("utf-8").splitlines():
        fields = line.split()
        if not fields or fields[0] != "Flux":
            continue
        require(len(fields) >= 2 and re.fullmatch(r"[+-]?[0-9]+", fields[1]),
                "invalid Flux index")
        index = int(fields[1])
        require(index >= 0, "negative Flux index")
        if index >= FLUX_COUNT:
            continue
        require(index not in weights, "repeated Flux index")
        require(len(fields) == 3, "invalid Flux line")
        try:
            value = float(fields[2])
        except ValueError:
            raise Refusal("invalid Flux weight") from None
        require(math.isfinite(value) and value >= 0, "invalid Flux weight")
        weights[index] = value
    require(len(weights) == FLUX_COUNT and any(weights.values()), "incomplete or zero Flux weights")
    return np.array([weights[i] for i in range(FLUX_COUNT)])


# FORMAT.md §§1, 3 and the class manifest excerpt
ROSTER_HEADER = "definition class writer stem task_argv_sha256"
MANIFEST_HEADER = (
    "member reference_sha256 done done_sha256 product product_sha256 side side_sha256 "
    "column column_sha256 attempt rejected_attempts rerun_sha256"
)


def tsv(raw, schema, header):
    names = header.split()
    lines = raw.decode("utf-8").split("\n")
    if lines[-1] == "":
        lines.pop()
    require(lines[:2] == ["# " + schema, "\t".join(names)], "invalid TSV header")
    for line in lines[2:]:
        fields = line.split("\t")
        require(len(fields) == len(names) and all(fields) and "\r" not in line, "invalid TSV row")
        yield dict(zip(names, fields))


def member_path(root, name):
    path = root
    for part in relative(name).parts:
        path = path / part
        require(not path.is_symlink(), "symlink in member path")
    return path


# FORMAT.md §§1, 3, 6
def read_class(base, config, cls, definition, plumbing=False):
    keys(config, "rosters manifests")
    require(isinstance(config["rosters"], list), "rosters")
    require(isinstance(config["manifests"], list) and config["manifests"], "manifests")
    roster, members = set(), {}
    accepted, rejected = set(), {}
    require(cls != "central" or not config["rosters"], "central rosters must be empty")
    if plumbing and cls != "central":
        require(config["rosters"], "missing roster")
    for pin in config["rosters"]:
        with reading("roster"):
            for row in tsv(pinned(base, pin), "ensemble-roster/1", ROSTER_HEADER):
                stem = row["stem"]
                require(stem not in roster, f"member named twice in roster: {stem}")
                require(row["definition"] == definition, f"{stem} roster definition mismatch")
                require(digest(row["task_argv_sha256"]), f"{stem} task_argv_sha256")
                roster.add(stem)
    for pin in config["manifests"]:
        with reading("manifest"):
            raw = pinned(base, pin, "root report")
            if not plumbing or pin["report"] is not None:
                with reading("report"):
                    require(pin["report"] is not None, "missing class report")
                    report = json_object(pinned(base, pin["report"]))
                    same(report.get("schema"), "ensemble-class-verify/1", "schema")
                    same(report["manifest"].get("sha256"), pin["sha256"], "manifest.sha256")
                    for control in ("C-COMPLETE", "C-REPEAT"):
                        require(isinstance(report.get(control), dict)
                                and report[control].get("pass") is True, f"{control}.pass")
            require(text_value(pin["root"]), "root")
            root = base / pin["root"]
            for row in tsv(raw, "ensemble-class-manifest/2", MANIFEST_HEADER):
                member = row["member"]
                stem = member.removesuffix(".npz")
                with reading(stem):
                    require(stem and stem != member, "member must end in .npz")
                    require(member == Path(row["product"]).name, "member differs from product file name")
                    require(stem not in members, "member named twice in manifest")
                    if cls != "central":
                        require(stem in roster, "missing from roster")
                    reference = row["reference_sha256"]
                    require(reference == "-" or re.fullmatch("[0-9a-fA-F]{64}", reference),
                            "invalid reference_sha256")
                    for field in ("done", "product", "side", "column"):
                        if field == "column" and row[field] == "-":
                            same(row["column_sha256"], "-", "column_sha256")
                        else:
                            member_path(root, row[field])
                            require(digest(row[field + "_sha256"]), field + "_sha256")
                    same(row["attempt"], os.path.dirname(row["done"]), "attempt")
                    accepted.add((root, row["attempt"]))
                    if row["rejected_attempts"] != "-":
                        attempts = row["rejected_attempts"].split(",")
                        require(len(attempts) == len(set(attempts)), "rejected_attempts repeated")
                        for attempt in attempts:
                            member_path(root, attempt)
                            rejected[(root, attempt)] = stem
                    require(row["rerun_sha256"] == "-" or digest(row["rerun_sha256"]),
                            "rerun_sha256")
                    members[stem] = (root, row)
    conflict = sorted(accepted & rejected.keys())
    if conflict:
        raise Refusal(f"{rejected[conflict[0]]}: rejected_attempts conflicts with accepted attempt")
    if cls != "central" and not plumbing:
        missing = sorted(roster - members.keys())
        require(not missing, f"member missing from manifest: {missing[:1]}")
    return members


# FORMAT.md §§3, 6
def member_order(inp, members):
    seeds = inp["seeds"]
    central = {"data_b-_j-": (None, None)}
    stat = {f"data_b{b}_j{100+b}": (b, None) for b in range(1, inp["n_stat"] + 1)}
    seed = {f"{inp['seed_tag']}{s}_b{b}_j{100+b}": (b, s)
            for s in seeds["others"] for b in range(1, seeds["replicas"] + 1)}
    lateral = {f"lat_{band}_{i}_b-_j-": (band, i) for band in LATERALS for i in range(2)}
    pattern = re.escape(inp["universe_tag"]) + r"_([A-Za-z0-9_]+)_(0|[1-9][0-9]*)"
    for stem in members.get("universe", {}):
        match = re.fullmatch(pattern, stem)
        require(match is not None, f"{stem} invalid universe stem")
        band = match[1]
        require(band != "Rvp1pi", f"{stem} Rvp1pi refused")
        require(band in UNIVERSE_COUNTS, f"{band} unknown universe band")
    universe = {f"{inp['universe_tag']}_{band}_{i}": (band, i)
                for band, count in sorted(UNIVERSE_COUNTS.items())
                for i in range(count)}
    ordered = dict(zip(CLASSES, (central, stat, seed, universe, lateral)))
    if inp["mode"] == "plumbing":
        present = {}
        for cls, spec in ordered.items():
            if cls in members:
                extra = sorted(members[cls].keys() - spec.keys())
                require(not extra, f"{cls} member range mismatch; extra {extra[:1]}")
                present[cls] = {stem: args for stem, args in spec.items() if stem in members[cls]}
        return present
    for cls, spec in ordered.items():
        missing = sorted(spec.keys() - members[cls].keys())
        extra = sorted(members[cls].keys() - spec.keys())
        require(not missing and not extra,
                f"{cls} member range mismatch; missing {missing[:1]}, extra {extra[:1]}")
    return ordered


# FORMAT.md §2
def volumes(edges):
    result = np.diff(edges[0])
    for edge in edges[1:]:
        result = np.multiply.outer(result, np.diff(edge))
    require(np.isfinite(result).all() and (result > 0).all(), "invalid grid volumes")
    return result.ravel()


def union_edges(side):
    edges = []
    for axis, count in enumerate(UNION):
        key = f"union_edges_{axis}"
        edge = numeric(side[key], (count + 1,), key).astype(np.float64)
        require((np.diff(edge) > 0).all(), f"{key} not increasing")
        edges.append(edge)
    return edges


def h2_box_map(definition):
    same(definition.get("schema"), "h2-definition/1", "h2_definition schema")
    size = 16
    same(definition.get("n_reporting_cells"), size, "h2_definition n_reporting_cells")
    box_map = definition.get("h2_to_reporting_cell")
    require(isinstance(box_map, list) and len(box_map) == 32
            and all(type(i) is int and -1 <= i < size for i in box_map)
            and set(range(size)) <= set(box_map), "h2_definition h2_to_reporting_cell")
    return box_map


def fine_geometry(edges, definition, pin):
    split_edges = (0.075, 0.325, 0.475)
    require(all(value in edges[0] for value in split_edges), "missing union pT split edge")
    fine = [edges[0][~np.isin(edges[0], split_edges)], *edges[1:]]
    pt_parent = np.searchsorted(fine[0], edges[0][:-1], side="right") - 1
    slab = math.prod(FINE[1:])
    parent = (pt_parent[:, None] * slab + np.arange(slab)).ravel()
    box_map = h2_box_map(definition)
    boxes = np.zeros((), dtype=np.int32)
    for edge, split in zip(fine, (0.7, 4.5, 0.8, 2.0, 1.8)):
        center = edge[:-1] + np.diff(edge) / 2
        boxes = boxes[..., None] * 2 + (center >= split)
    fine_map = np.array(box_map, dtype="<i4")[boxes].ravel()
    actual = sha(fine_map.astype("<i4", copy=False).tobytes())
    same(pin.get("fine_map_sha256"), actual, "h2_definition fine_map_sha256")
    same(definition.get("fine_map_sha256_int32le"), actual, "h2_definition fine_map_sha256_int32le")
    return parent, pt_parent, volumes(fine), fine_map


def grid_projection(edges, binning):
    require(isinstance(binning["edges"], dict) and binning["edges"]
            and binning["edges"].keys() <= set(AXES), "grid edges axes")
    require(binning["value"] in ("density", "integral"), "grid value")
    cells = np.zeros((), dtype=np.int32)
    inside = np.ones((), dtype=bool)
    widths = []
    for axis, edge in zip(AXES, edges):
        if axis not in binning["edges"]:
            cells = np.broadcast_to(cells[..., None], cells.shape + (len(edge) - 1,))
            inside = np.broadcast_to(inside[..., None], cells.shape)
            continue
        values = binning["edges"][axis]
        require(isinstance(values, list) and all(finite_number(v) for v in values), f"grid {axis} edges")
        out = np.asarray(values, dtype=np.float64)
        require(len(out) >= 2 and (np.diff(out) > 0).all() and np.isin(out, edge).all(),
                f"grid {axis} edges")
        index = np.searchsorted(out, edge[:-1], side="right") - 1
        inside = inside[..., None] & (index >= 0) & (index < len(out) - 1)
        cells = cells[..., None] * (len(out) - 1) + index
        widths.append(out)
    divisors = volumes(widths) if binning["value"] == "density" else np.ones(
        math.prod(len(edge) - 1 for edge in widths))
    return np.where(inside, cells, -1).astype(np.int32).ravel(), divisors


def read_binning(base, pin):
    obj = json_object(pinned(base, pin))
    same(obj.get("schema"), "v2-binning/1", "schema")
    require(text_value(obj.get("name")), "name")
    if obj.get("kind") == "grid":
        keys(obj, "schema name kind edges value declaration")
        with reading("grid declaration"):
            pinned(base, obj["declaration"])
            require(obj["declaration"]["sha256"] in GRID_DECLARATIONS, "digest is not approved")
    else:
        same(obj.get("kind"), "h2-cells", "kind")
        keys(obj, "schema name kind")
    return obj


# FORMAT.md §3 check 3 and FORMAT-SUPPLEMENT.md, product identity
def product_identity(product, meta, fine):
    identity = hashlib.sha256()
    for name in sorted(set(product.files) - {"meta"}):
        array = np.ascontiguousarray(fine if name == "xsec_flat" else product[name])
        header = [name, array.dtype.str, list(array.shape), array.nbytes]
        identity.update(json.dumps(header).encode("utf-8") + b"\0")
        identity.update(memoryview(array).cast("B") if array.nbytes else b"")
    filtered = {k: v for k, v in meta.items() if k not in (
        "slurm_job", "slurm_step", "seconds_load", "seconds_unfold", "peak_rss_kib")}
    if isinstance(filtered.get("refinement"), dict):
        filtered["refinement"] = dict(filtered["refinement"])
        filtered["refinement"].pop("seconds", None)
    identity.update(b"meta\0" + json.dumps(filtered, sort_keys=True, separators=(",", ":")).encode())
    return identity.hexdigest()


# FORMAT.md §3 checks 6–9
def estimator(meta, seed, universe):
    same(meta.get("schema"), "s5p-universe/1" if universe else "s5p-numerics/1", "product schema")
    for key, value in (("config", "R"), ("capacity", None), ("iters", 5), ("estimator_seed", seed)):
        require(key in meta, f"missing {key}")
        same(meta[key], value, key)
    params = meta.get("estimator_params")
    require(isinstance(params, list) and len(params) == 3, "estimator_params")
    with reading("estimator_params"):
        for item in params:
            classifier(item, 100, 8, seed)
    with reading("refinement.classifier_params"):
        classifier(meta["refinement"]["classifier_params"], 400, 31, seed + 3)


def classifier(params, trees, leaves, seed):
    for key, value in (("n_estimators", trees), ("num_leaves", leaves), ("random_state", seed)):
        same(params.get(key), value, key)


def provenance(meta, cls, args, inp, sources):
    seed = args[1] if cls == "seed" else inp["seeds"]["stat_seed"]
    estimator(meta, seed, cls == "universe")
    if cls != "universe":
        b = args[0] if cls in ("stat", "seed") else None
        for key, value in (("construction", "data"), ("bootstrap_seed", b),
                           ("jitter_seed", 100 + b if b is not None else None),
                           ("coords", "float64" if b is not None else "float32")):
            require(key in meta, f"missing {key}")
            same(meta[key], value, key)
    hashes = {key: inp[key] for key in ("input_npz_sha256", "bkg_dump_sha256")}
    if cls == "lateral":
        band, i = args
        hashes = {key: source_digest(sources, f"lat_{band}_{i}_{suffix}.npz")
                  for key, suffix in zip(hashes, ("v2", "bkg"))}
    for key, value in hashes.items():
        same(meta.get(key), value, key)
    if cls == "universe":
        band, i = args
        same(meta.get("universe"), f"{band}:{i}", "universe")
        with reading("alignment.sentinel_rows"):
            same(meta["alignment"].get("sentinel_rows"), 2801, "sentinel_rows")
        detector = band in DETECTOR
        fields = ("wt", "wr", "bkgw", "denom_nd" if detector else "tdw")
        directory = inp["weight_dirs"]["detector" if detector else "bank"]
        with reading("bank_weight_sha256"):
            weights = meta["bank_weight_sha256"]
            for key in fields:
                require(isinstance(weights, dict) and key in weights, f"missing key {key}")
                same(weights[key], source_digest(sources, f"{directory}/{band}_{i}_{key}.npy"), key)
        if band == "Flux":
            require(text_value(meta.get("flux_universe_file")), "flux_universe_file")
            with reading("universe_info.flux_ratio_mean"):
                ratio = meta["universe_info"].get("flux_ratio_mean")
                require(finite_number(ratio) and ratio > 0, "invalid flux_ratio_mean")


# FORMAT.md §§3–4
def flux_binding(meta, phi):
    with reading("normalization"):
        norm = meta["normalization"]
        with reading("flux_cv_dtype"):
            require(text_value(norm.get("flux_cv_dtype")), "missing or invalid dtype name")
            dtype = np.dtype(norm["flux_cv_dtype"])
        require(dtype.kind == "f", "flux_cv_dtype must be floating point")
        converted = phi.astype(dtype)
        require(np.array_equal(converted.astype(phi.dtype), phi), "phi_cv changes in flux_cv_dtype")
        same(norm.get("flux_cv_sha256"), sha(converted.tobytes()), "flux_cv_sha256")


def load_member(inp, cls, args, entry, sources, seen):
    root, row = entry
    blobs = {}
    member_hashes = {}
    for key in ("product", "side"):
        with reading(key):
            value = row[key + "_sha256"]
            blobs[key] = checked(member_path(root, row[key]).read_bytes(), value)
            require(value not in seen[key], f"shared {key} sha256")
            seen[key].add(value)
            member_hashes[key] = value
    with reading("product"), npz(blobs["product"]) as product:
        meta = metadata(product["meta"])
        fine = numeric(product["xsec_flat"], (math.prod(FINE),), "xsec_flat", "float64",
                       nonnegative=True)
        identity = product_identity(product, meta, fine)
        provenance(meta, cls, args, inp, sources)
    with reading("side"), npz(blobs["side"]) as side:
        meta = metadata(side["meta"])
        same(meta.get("schema"), "ensemble-union/1", "side schema")
        same(meta.get("definition"), inp["definition"], "side definition")
        same(meta.get("product_identity_sha256"), identity, "C-LINK product_identity_sha256")
        require(identity not in seen["identity"], "shared product_identity_sha256")
        seen["identity"].add(identity)
        edges = union_edges(side)
        union = numeric(side["union_xsec"], UNION, "union_xsec", "float64", nonnegative=True)
    return edges, union.ravel(), fine, meta, member_hashes


def ratio_array(diff, bound):
    ratios = np.full(diff.shape, np.inf, dtype=np.longdouble)
    np.divide(diff, bound, where=bound > 0, out=ratios)
    ratios[diff == 0] = 0
    return ratios


def covariance(rows, ddof=0, weights=None):
    x = np.asarray(rows, dtype=np.longdouble)
    if weights is None:
        centered = x - x.mean(axis=0)
        return centered.T @ centered / (len(x) - ddof)
    w = np.asarray(weights, dtype=np.longdouble)
    centered = x - ((w @ x) / w.sum())
    return centered.T @ (centered * w[:, None]) / w.sum()


def check_psd(matrix, label):
    require(np.isfinite(matrix).all(), f"{label} non-finite")
    require(np.array_equal(matrix, matrix.T), f"{label} asymmetric")
    eigenvalues = np.linalg.eigvalsh(matrix)
    require((eigenvalues >= -CHECK_REL * np.max(matrix.diagonal())).all(), f"{label} not PSD")


# FORMAT.md §§1–4, 6
def recompute(base, inp, record):
    plumbing = inp["mode"] == "plumbing"
    sources = input_sources(base, inp)
    with reading("binning"):
        binning = read_binning(base, inp["binning"])
    with reading("h2_definition"):
        definition = json_object(pinned(base, inp["h2_definition"], "fine_map_sha256"))
    with reading("x01"), npz(pinned(base, inp["x01"])) as x01:
        phi = numeric(x01["phi_cv"], (FINE[0],), "phi_cv", positive=True)
        scale = numeric(x01["scale"], (2, FINE[0]), "scale", positive=True)
    with reading("flux_constraint"):
        weights = flux_weights(pinned(base, inp["flux_constraint"]))
        if not plumbing:
            total_weight = math.fsum(weights)
            relative_weights = weights.astype(np.longdouble) / total_weight
            n_eff = float(1 / np.sum(relative_weights**2))
    members = {}
    for cls in CLASSES:
        if cls not in inp["classes"]:
            continue
        with reading(cls):
            members[cls] = read_class(base, inp["classes"][cls], cls, inp["definition"], plumbing)
            record["members_per_class"][cls] = len(members[cls])
    order = member_order(inp, members)
    hashes, vectors, classes = {}, {}, {}
    seen = {"product": set(), "side": set(), "identity": set()}
    common_edges = None
    for cls in order:
        largest = 0.0
        for stem, args in order[cls].items():
            with reading(stem):
                edges, union, fine, side_meta, hashes[stem] = load_member(
                    inp, cls, args, members[cls][stem], sources, seen)
                if common_edges is None:
                    common_edges = edges
                    parent, pt_parent, fine_volume, fine_map = fine_geometry(
                        edges, definition, inp["h2_definition"])
                    union_volume = volumes(edges)
                    if not plumbing:
                        if binning["kind"] == "h2-cells":
                            cell, divisor = fine_map[parent], np.ones(16)
                        else:
                            cell, divisor = grid_projection(edges, binning)
                        order_by_cell = np.argsort(cell, kind="stable")
                        edges_by_cell = np.searchsorted(cell[order_by_cell],
                                                        np.arange(len(divisor) + 1))
                else:
                    require(all(np.array_equal(a, b) for a, b in zip(edges, common_edges)),
                            "union_edges differ")
                mass = union * union_volume
                fine_mass = fine * fine_volume
                summed = np.bincount(parent, weights=mass, minlength=len(fine_mass))
                require(np.isfinite(fine_mass).all() and np.isfinite(summed).all(),
                        "C-UNION (a) non-finite integral")
                rel = ratio_array(np.abs(summed - fine_mass), np.abs(fine_mass))
                largest = max(largest, float(rel.max()))
                require(largest <= CHECK_REL, "C-UNION (a) mismatch")
                minos = cls == "lateral" and args[0] == MINOS
                if cls == "central" or minos:
                    flux_binding(side_meta, phi)
                if plumbing:
                    continue
                if minos:
                    mass *= np.repeat(scale[args[1], pt_parent], math.prod(UNION[1:]))
                # Each parent has at most two terms. Use extended-precision reductions
                # for the longer cell sums, means and covariance accumulation.
                sorted_mass = mass[order_by_cell]
                vectors[stem] = np.array([
                    sorted_mass[start:stop].sum(dtype=np.longdouble) / d
                    for start, stop, d in zip(edges_by_cell, edges_by_cell[1:], divisor)
                ], dtype=np.float64)
                require(np.isfinite(vectors[stem]).all(), "non-finite projected vector")
        classes[cls] = {"members": len(order[cls]), "union_max_rel": largest}
    # FORMAT.md §6. A run that read no member checked nothing.
    if plumbing:
        require(common_edges is not None, "no member in any class")
        meta = dict(schema="v2-s1-plumbing/1", status="PRELIMINARY",
                    inputs_file_sha256=record["inputs_sha256"], definition=inp["definition"],
                    binning=binning["name"], code_sha256=None, classes=classes, note=None)
        return None, meta, binning["kind"]

    # FORMAT.md §4
    stat = np.array([vectors[stem] for stem in order["stat"]])
    seed_groups = {s: [] for s in inp["seeds"]["others"]}
    for stem, (_, s) in order["seed"].items():
        seed_groups[s].append(vectors[stem])
    means = np.array([np.mean(group, axis=0, dtype=np.longdouble)
                      for group in (stat[:inp["seeds"]["replicas"]], *seed_groups.values())])
    blocks = {"C_stat": covariance(stat, ddof=1), "C_seed": covariance(means, ddof=1)}
    bands, laterals = {}, {}
    for stem, (band, _) in order["universe"].items():
        bands.setdefault(band, []).append(vectors[stem])
    for band, rows in bands.items():
        blocks[f"C_band_{band}"] = covariance(rows, weights=weights if band == "Flux" else None)
    for stem, (band, _) in order["lateral"].items():
        laterals.setdefault(band, []).append(vectors[stem].astype(np.longdouble))
    for band, (first, second) in laterals.items():
        delta = (second - first) / 2
        blocks[f"C_lat_{band}"] = np.outer(delta, delta)
    f = vectors["data_b-_j-"]
    norm = inp["normalization_fraction"] * f.astype(np.longdouble)
    blocks["C_normalization"] = np.outer(norm, norm)
    # Form one triangle in the weighted case, where multiplication order can round differently.
    blocks = {key: np.tril(matrix) + np.tril(matrix, -1).T for key, matrix in blocks.items()}
    ce = np.sum(list(blocks.values()), axis=0, dtype=np.longdouble)
    with reading("cmodel"):
        pin = inp["cmodel"]
        with npz(pinned(base, pin, "key abs_key")) as model:
            frac = numeric(model[pin["key"]], ce.shape, "fractional matrix", "float64")
            claimed = numeric(model[pin["abs_key"]], ce.shape, "absolute matrix", "float64")
        require(np.array_equal(frac, frac.T), "fractional matrix asymmetric")
        absolute = frac * np.outer(f.astype(np.longdouble), f.astype(np.longdouble))
        require((np.abs(absolute - claimed) <= CHECK_REL * np.abs(claimed)).all(),
                "absolute matrix mismatch")
    arrays = {key: matrix.astype(np.float64) for key, matrix in blocks.items()}
    arrays.update(f=f, C_e=ce.astype(np.float64), C_model_frac=frac,
                  C_model_abs=absolute.astype(np.float64), C_total=(ce + absolute).astype(np.float64),
                  cell_of_union=cell, cell_divisor=divisor, X_stat=stat,
                  X_seed_means=means.astype(np.float64))
    for key in ("C_e", "C_total"):
        check_psd(arrays[key], key)
    meta = {key: inp[key] for key in ("definition", "n_stat", "seeds", "normalization_fraction")}
    meta.update(schema="v2-s1-assembly/1", status="PRELIMINARY",
                inputs_file_sha256=record["inputs_sha256"], binning=binning["name"],
                cells=[f"R{i:02}" for i in range(len(divisor))], blocks=sorted(blocks),
                not_included=None, flux_weights={"sum": total_weight, "n_eff": n_eff},
                members_sha256=hashes, classes=classes, code_sha256=None)
    return arrays, meta, binning["kind"]


# FORMAT.md §§5–6
def compare_meta(actual, expected, kind):
    keys(actual, " ".join(expected))
    for key, value in expected.items():
        obj = actual[key]
        if key == "not_included":
            require(isinstance(obj, list) and all(isinstance(s, str) for s in obj), key)
        elif key == "code_sha256":
            require(isinstance(obj, dict) and all(text_value(name) and isinstance(h, str)
                    and re.fullmatch("[a-fA-F0-9]{64}", h) for name, h in obj.items()), key)
        elif key == "note":
            require(isinstance(obj, str), key)
        elif key == "flux_weights":
            with reading(key):
                keys(obj, "sum n_eff")
                for name, number in value.items():
                    require(finite_number(obj[name]) and
                            abs(obj[name] - number) <= COMPARE_REL * abs(number), name)
        elif key == "classes":
            with reading(key):
                keys(obj, " ".join(value))
                for cls in value:
                    with reading(cls):
                        keys(obj[cls], "members union_max_rel")
                        same(obj[cls]["members"], value[cls]["members"], "members")
                        rel = obj[cls]["union_max_rel"]
                        require(finite_number(rel) and 0 <= rel <= CHECK_REL, "union_max_rel")
        elif key == "cells" and kind == "grid":
            require(isinstance(obj, list) and len(obj) == len(value), "cells")
        else:
            require(json.dumps(obj, sort_keys=True) == json.dumps(value, sort_keys=True),
                    f"{key} mismatch")
    return actual["code_sha256"]


# FORMAT.md §6
def compare_plumbing(raw, meta, kind, record):
    try:
        with reading("assembly"), reading("meta"):
            try:
                actual = json_object(raw)
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise Refusal("expected plumbing JSON") from None
            record["code_sha256"] = compare_meta(actual, meta, kind)
    except Refusal as error:
        return [str(error)]
    record["arrays"]["meta"]["verdict"] = "PASS"
    return []


# FORMAT.md §5
def compare(raw, arrays, meta, kind, record):
    failures = []
    with reading("assembly"), npz(raw) as archive:
        f = arrays["f"].astype(np.longdouble)
        covariance_bound = COMPARE_REL * np.abs(np.outer(f, f))
        for name in sorted(archive.files):
            if name not in arrays and name != "meta":
                failures.append(f"{name}: unexpected array")
                record["arrays"][name] = {"verdict": "FAIL", "max_bound_fraction": None}
        for name in [*arrays, "meta"]:
            result = {"verdict": "FAIL", "max_bound_fraction": None}
            record["arrays"][name] = result
            try:
                with reading(name):
                    require(name in archive.files, "missing array")
                    if name == "meta":
                        record["code_sha256"] = compare_meta(metadata(archive[name]), meta, kind)
                    else:
                        want = arrays[name]
                        got = numeric(archive[name], want.shape, name, want.dtype)
                        if name in ("C_model_frac", "cell_of_union", "cell_divisor"):
                            require(np.array_equal(got, want), "exact comparison failed")
                            result["max_bound_fraction"] = 0.0
                        else:
                            bound = (covariance_bound if name.startswith("C_")
                                     else COMPARE_REL * np.abs(want.astype(np.longdouble)))
                            diff = np.abs(got.astype(np.longdouble) - want)
                            ratio = float(ratio_array(diff, bound).max())
                            result["max_bound_fraction"] = ratio if math.isfinite(ratio) else None
                            require((diff <= bound).all(), "comparison outside bound")
                            if name in ("C_e", "C_total"):
                                check_psd(got, name)
                    result["verdict"] = "PASS"
            except Refusal as error:
                failures.append(str(error))
    return failures


# FORMAT.md §5 and checker record requirements
def publish(path, record):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".check-v2-", delete=False) as stream:
            temp = Path(stream.name)
            json.dump(record, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp, path)
    finally:
        if temp is not None:
            temp.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a pinned version-2 covariance assembly.")
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--expect-inputs-sha256", required=True)
    parser.add_argument("--assembly", required=True, type=Path)
    parser.add_argument("--expect-assembly-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 1
    if os.path.lexists(args.out):
        return 2
    record = {"verdict": "FAIL", "inputs_sha256": None, "assembly_sha256": None,
              "checker_sha256": None, "members_per_class": dict.fromkeys(CLASSES, 0),
              "arrays": {}, "independence": INDEPENDENCE}
    try:
        record["checker_sha256"] = sha(Path(__file__).read_bytes())
        with reading("inputs"):
            raw = args.inputs.read_bytes()
            record["inputs_sha256"] = sha(raw)
        with reading("assembly"):
            assembled = args.assembly.read_bytes()
            record["assembly_sha256"] = sha(assembled)
        with reading("inputs"):
            checked(raw, args.expect_inputs_sha256)
            inp = read_inputs(raw)
        plumbing = inp["mode"] == "plumbing"
        if plumbing:
            record["arrays"]["meta"] = {"verdict": "FAIL", "max_bound_fraction": None}
        with reading("assembly"):
            checked(assembled, args.expect_assembly_sha256)
        with np.errstate(all="ignore"):
            arrays, meta, kind = recompute(args.inputs.parent, inp, record)
            if plumbing:
                failures = compare_plumbing(assembled, meta, kind, record)
            else:
                failures = compare(assembled, arrays, meta, kind, record)
        if not failures:
            record["verdict"] = "PASS"
    except Refusal as error:
        failures = [str(error)]
    except Exception:
        failures = ["unexpected checker error"]
    if failures:
        record["reasons"] = failures
    try:
        publish(args.out, record)
    except FileExistsError:
        return 2
    except Exception:
        print("FAIL: could not publish checker record")
        return 1
    for failure in failures:
        print(f"FAIL: {failure}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
