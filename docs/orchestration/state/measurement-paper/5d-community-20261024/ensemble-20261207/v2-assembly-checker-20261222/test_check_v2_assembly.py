import ast
from contextlib import redirect_stdout
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np


CHECKER = Path(__file__).with_name("check_v2_assembly.py")
SPEC = next(p / "nd-unfolding/pv-ladder/readouts" for p in CHECKER.parents
            if (p / "nd-unfolding/pv-ladder/readouts").is_dir())
# Load by filename for python -I, without creating bytecode in the deliverable directory.
spec = importlib.util.spec_from_file_location("checker_under_test", CHECKER)
checker = importlib.util.module_from_spec(spec)
previous = sys.dont_write_bytecode
sys.dont_write_bytecode = True
spec.loader.exec_module(checker)
sys.dont_write_bytecode = previous

CLASSES = ("central", "stat", "seed", "universe", "lateral")
LATERALS = ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS")
MINOS = LATERALS[-1]
DETECTORS = ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton", "MinosEfficiency")
# FORMAT.md §3, copied independently of the checker.
COUNTS = {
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
ROSTER_CLASSES = dict(stat="C_stat set A", seed="C_seed", universe="universes", lateral="laterals")
ROSTER = "definition class writer stem task_argv_sha256".split()
HEADER = ("member reference_sha256 done done_sha256 product product_sha256 side side_sha256 "
          "column column_sha256 attempt rejected_attempts rerun_sha256").split()
CENTRAL = "data_b-_j-"
STAT = "data_b1_j101"
FLUX = "universes_Flux_0"
SEEDS = (8, 31, 12)
N, REPLICAS = 6, 5


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(arrays, meta):
    # FORMAT-SUPPLEMENT.md
    chunks = []
    for name, array in sorted(arrays.items()):
        shape = list(array.shape) or [1]
        descriptor = json.dumps([name, array.dtype.str, shape, array.nbytes])
        chunks.extend((descriptor.encode(), b"\0", array.tobytes(order="C")))
    stable = copy.deepcopy(meta)
    for key in ("slurm_job", "slurm_step", "seconds_load", "seconds_unfold", "peak_rss_kib"):
        stable.pop(key, None)
    stable["refinement"].pop("seconds", None)
    chunks.append(b"meta\0" + json.dumps(stable, separators=(",", ":"), sort_keys=True).encode())
    return sha(b"".join(chunks))


def archive(path):
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def tsv(schema, header, rows):
    return ("\n".join(["# " + schema, "\t".join(header),
                       *("\t".join(row[key] for key in header) for row in rows)]) + "\n").encode()


def vol(edges):
    widths = np.meshgrid(*(np.diff(edge) for edge in edges), indexing="ij")
    return np.prod(widths, axis=0)


def scatter(rows, denominator, weights=None):
    """Plain §4 calculation, kept separate so errors in the checker's formulas show."""
    weights = [1] * len(rows) if weights is None else weights
    mean = np.zeros_like(rows[0])
    for row, weight in zip(rows, weights):
        mean += weight * row
    mean /= sum(weights)
    result = np.zeros((mean.size, mean.size))
    for row, weight in zip(rows, weights):
        result += weight * np.outer(row - mean, row - mean)
    return result / denominator


class Ensemble:
    # FORMAT.md §§1–3. One on-disk ensemble, with isolated replacements for faults.
    def __init__(self, root):
        self.root = root
        (root / "members").mkdir()
        (root / "fault").mkdir()
        self.edges = [
            np.array([0, .07, .075, .15, .25, .325, .33, .4, .47, .475,
                      .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5]),
            np.linspace(1.5, 12, 17), np.linspace(0, 1.4, 8),
            np.linspace(0, 3.5, 8), np.linspace(0, 3.6, 7),
        ]
        mask = [i for i in range(18) if i not in (2, 5, 9)]
        fine = [self.edges[0][mask], *self.edges[1:]]
        self.pt_parent = np.digitize(self.edges[0][:-1], fine[0]) - 1
        self.volume = vol(self.edges)
        self.fine_volume = vol(fine)
        self.scale = np.vstack([1 - np.arange(14) * .012, 1 + np.arange(14) * .021])
        self.phi = np.arange(1, 15, dtype=np.float64) / 8
        self.weights = (np.arange(100, dtype=float) + 1) ** 2 / 100
        definition = json.loads((SPEC / "h2_definition.json").read_bytes())
        centers = [(edge[1:] + edge[:-1]) / 2 for edge in fine]
        high = [c >= split for c, split in zip(centers, (.7, 4.5, .8, 2, 1.8))]
        bits = np.ix_(*(x.astype(int) for x in high))
        box = 16 * bits[0] + 8 * bits[1] + 4 * bits[2] + 2 * bits[3] + bits[4]
        fine_map = np.asarray(definition["h2_to_reporting_cell"], dtype="<i4")[box]
        self.cell = fine_map[self.pt_parent]
        fine_hash = sha(fine_map.tobytes())
        definition["fine_map_sha256_int32le"] = fine_hash
        constraint = "".join(f"Flux {i} {weight:.17g}\n" for i, weight in enumerate(self.weights))
        constraint += "".join(f"Flux {i} 1\n" for i in range(100, 1000))
        self.inp = dict(schema="v2-s1-inputs/1", definition="139", mode="assembly", n_stat=N,
                        seeds=dict(stat_seed=SEEDS[0], others=list(SEEDS[1:]), replicas=REPLICAS),
                        seed_tag="estimate", universe_tag="universes",
                        input_npz_sha256=sha(b"central input"), bkg_dump_sha256=sha(b"central bkg"),
                        normalization_fraction=.014, weight_dirs=dict(bank="bank", detector="det"),
                        classes={}, input_manifests=[])
        self.inp.update(
            binning=self.write("bins.json", dict(schema="v2-binning/1", kind="h2-cells", name="H2")),
            h2_definition=dict(self.write("definition.json", definition), fine_map_sha256=fine_hash),
            flux_constraint=self.write("flux.txt", constraint.encode()),
            x01=self.save("x01.npz", phi_cv=self.phi, scale=self.scale, phi_minos=self.phi,
                          x_rescaled=self.scale, x_adopted=self.scale))
        self.rows = {cls: {} for cls in CLASSES}
        self.rosters = {cls: [] for cls in CLASSES}
        self.sources, self.vectors, self.minos_variants = [], {}, {}
        self.add("central", CENTRAL)
        for b in range(1, N + 1):
            self.add("stat", f"data_b{b}_j{100+b}", b=b)
        for seed in SEEDS[1:]:
            for b in range(1, REPLICAS + 1):
                self.add("seed", f"estimate{seed}_b{b}_j{100+b}", b=b, seed=seed)
        for band, count in COUNTS.items():
            for i in range(count):
                self.add("universe", f"universes_{band}_{i}", band=band, i=i)
        for band in LATERALS:
            for i in range(2):
                self.add("lateral", f"lat_{band}_{i}_b-_j-", band=band, i=i)
        self.source_manifest = dict(schema="ensemble-inputs/1", definition="139", inputs=self.sources)
        self.inp["input_manifests"] = [self.write("sources.json", self.source_manifest)]
        for cls in CLASSES:
            # Split the two replica classes across batches, with an independent roster order.
            groups = list(self.rows[cls].values())
            split = len(groups) // 2 if cls in ("seed", "stat") else len(groups)
            self.inp["classes"][cls] = dict(rosters=[], manifests=[])
            for batch, group in enumerate((groups[:split], groups[split:])):
                if not group:
                    continue
                self.inp["classes"][cls]["manifests"].append(self.manifest(cls, batch, group))
                if cls != "central":
                    wanted = {row["member"].removesuffix(".npz") for row in group}
                    roster = [row for row in reversed(self.rosters[cls]) if row["stem"] in wanted]
                    self.inp["classes"][cls]["rosters"].append(self.roster(cls, batch, roster))
        self.arrays, meta = self.reference()
        self.inputs = self.write("inputs.json", self.inp)
        self.arrays["meta"] = np.array(json.dumps(dict(meta, inputs_file_sha256=self.inputs["sha256"])))
        self.assembly = self.save("assembly.npz", **self.arrays)

    def write(self, name, value):
        raw = value if isinstance(value, bytes) else json.dumps(value).encode()
        (self.root / name).write_bytes(raw)
        return dict(path=name, sha256=sha(raw))

    def save(self, name, **arrays):
        stream = io.BytesIO()
        np.savez(stream, **arrays)
        return self.write(name, stream.getvalue())

    def roster(self, cls, batch, rows):
        return self.write(f"{cls}-{batch}.roster", tsv("ensemble-roster/1", ROSTER, rows))

    def manifest(self, cls, batch, rows):
        pin = self.write(f"{cls}-{batch}.tsv", tsv("ensemble-class-manifest/2", HEADER, rows))
        report = dict(schema="ensemble-class-verify/1", manifest=dict(sha256=pin["sha256"],
                      path=pin["path"]), mode="synthetic")
        report.update({"C-COMPLETE": {"pass": True, "members": len(rows)}, "C-REPEAT": {"pass": True}})
        return dict(pin, root=".", report=self.write(f"{cls}-{batch}.report.json", report))

    def source(self, name):
        value = sha(name.encode())
        self.sources.append(dict(name=name, sha256=value, receipt="fake/receipt.json"))
        return value

    def add(self, cls, stem, b=None, seed=SEEDS[0], band=None, i=None):
        member_index = sum(map(len, self.rows.values()))
        t, z, e, q, w = np.ix_(*(np.arange(size) for size in self.volume.shape))
        shape = 1 + .02 * t + .02 * z + .013 * e + .017 * q + .05 * w
        if cls == "central":
            change = 0
        elif cls in ("stat", "seed"):
            change = .013 * b + .002 * seed * (1 + .1 * e)
        else:
            change = .001 * member_index + .018 * (i + 1) * (1 + .15 * t)
        union = np.broadcast_to(3.172941e-39 * (shape + change), self.volume.shape).copy()
        fine_mass = np.zeros_like(self.fine_volume)
        for j, parent in enumerate(self.pt_parent):
            fine_mass[parent] += union[j] * self.volume[j]
        product = dict(xsec_flat=(fine_mass / self.fine_volume).ravel(),
                       shape=np.array(fine_mass.shape, dtype=np.int64), scalar=np.array(7))
        meta = dict(schema="s5p-universe/1" if cls == "universe" else "s5p-numerics/1",
                    estimator_seed=seed, config="R", capacity=None, iters=5,
                    estimator_params=[dict(n_estimators=100, num_leaves=8, random_state=seed)] * 3,
                    refinement=dict(classifier_params=dict(n_estimators=400, num_leaves=31,
                                                          random_state=seed+3), seconds=2.2),
                    slurm_job="test", seconds_load=1.0, input_npz_sha256=self.inp["input_npz_sha256"],
                    bkg_dump_sha256=self.inp["bkg_dump_sha256"])
        if cls != "universe":
            meta.update(construction="data", bootstrap_seed=b, jitter_seed=100+b if b else None,
                        coords="float64" if b else "float32")
        if cls == "universe":
            det = band in DETECTORS
            directory = "det" if det else "bank"
            meta.update(universe=f"{band}:{i}", alignment=dict(sentinel_rows=2801),
                        bank_weight_sha256={k: self.source(f"prefix/{directory}/{band}_{i}_{k}.npy")
                                            for k in ("wt", "wr", "bkgw", "denom_nd" if det else "tdw")})
            if band == "Flux":
                meta.update(flux_universe_file=f"flux_{i}.root", universe_info=dict(flux_ratio_mean=1.1))
                meta["bank_weight_sha256"]["other"] = sha(b"additional provenance")
        if cls == "lateral":
            meta.update(input_npz_sha256=self.source(f"dump/lat_{band}_{i}_v2.npz"),
                        bkg_dump_sha256=self.source(f"dump/lat_{band}_{i}_bkg.npz"))
        side_meta = dict(schema="ensemble-union/1", definition="139",
                         product_identity_sha256=identity(product, meta),
                         normalization=dict(flux_cv_dtype="<f4",
                                            flux_cv_sha256=sha(self.phi.astype("<f4").tobytes()),
                                            flux_cv_shape=[14], source="synthetic",
                                            input_npz_sha256=meta["input_npz_sha256"], data_pot=1,
                                            n_nucleons=1, extraction={}),
                         product=f"{stem}.npz", writer="synthetic",
                         input_npz_sha256=meta["input_npz_sha256"], table_sha256=sha(b"table"),
                         fine_edges_sha256=sha(b"fine"), union_edges_sha256=sha(b"union"),
                         code_sha256=sha(b"side writer"))
        side = dict(union_xsec=union, **{f"union_edges_{j}": edge for j, edge in enumerate(self.edges)})
        if cls == "central":
            side["union_xtrue"] = union.copy()
        reference = "-" if member_index % 2 == 0 else sha(f"old {stem}".encode()).upper()
        if reference == "-":
            side_meta["input_manifest_sha256"] = sha(b"synthetic input manifest")
        prod = self.save(f"members/{stem}.npz", **product, meta=np.array(json.dumps(meta)))
        side_pin = self.save(f"members/{stem}.union.npz", **side, meta=np.array(json.dumps(side_meta)))
        self.rows[cls][stem] = dict(member=f"{stem}.npz", reference_sha256=reference,
                                    done="members/DONE.json", done_sha256=sha(b"done"),
                                    product=prod["path"], product_sha256=prod["sha256"],
                                    side=side_pin["path"], side_sha256=side_pin["sha256"],
                                    column="-", column_sha256="-", attempt="members",
                                    rejected_attempts="-", rerun_sha256="-")
        if cls != "central":
            self.rosters[cls].append(dict(definition="139", writer="synthetic", stem=stem,
                                          task_argv_sha256=sha(f"argv {stem}".encode()),
                                          **{"class": ROSTER_CLASSES[cls]}))
        if band == MINOS:
            original = self.project(union)
            wrong_pt = np.minimum(np.arange(len(self.pt_parent)), 13)
            self.minos_variants[i] = (original * self.scale[i].mean(),
                                      self.project(union * self.scale[i, wrong_pt, None, None, None, None]))
            union = union * self.scale[i, self.pt_parent, None, None, None, None]
        self.vectors[stem] = self.project(union)

    def project(self, union):
        integral = union * self.volume
        return np.array([integral[self.cell == i].sum() for i in range(16)])

    def reference(self):
        # FORMAT.md §§4–5. Explicit loops and outer products give an independent baseline.
        f = self.vectors[CENTRAL]
        stat = np.array([self.vectors[f"data_b{b}_j{100+b}"] for b in range(1, N + 1)])
        means = []
        for seed in SEEDS:
            mean = np.zeros(16)
            for b in range(1, REPLICAS + 1):
                stem = f"data_b{b}_j{100+b}" if seed == SEEDS[0] else f"estimate{seed}_b{b}_j{100+b}"
                mean += self.vectors[stem]
            means.append(mean / REPLICAS)
        blocks = dict(C_stat=scatter(stat, N-1), C_seed=scatter(means, len(means)-1))
        for band, count in COUNTS.items():
            rows = [self.vectors[f"universes_{band}_{i}"] for i in range(count)]
            weights = self.weights if band == "Flux" else None
            blocks[f"C_band_{band}"] = scatter(rows, sum(weights) if weights is not None else count, weights)
        for band in LATERALS:
            delta = self.vectors[f"lat_{band}_1_b-_j-"] - self.vectors[f"lat_{band}_0_b-_j-"]
            blocks[f"C_lat_{band}"] = np.outer(delta, delta) / 4
        blocks["C_normalization"] = .014**2 * np.outer(f, f)
        ce = sum(blocks.values())
        frac = np.eye(16) * .003 + .001
        absolute = np.outer(f, f) * frac
        self.inp["cmodel"] = dict(self.save("model.npz", fraction=frac, absolute=absolute,
                                           S=frac, x=f, cells=np.arange(16)),
                                  key="fraction", abs_key="absolute")
        arrays = dict(blocks, f=f, C_e=ce, C_model_frac=frac, C_model_abs=absolute,
                      C_total=ce+absolute, cell_of_union=self.cell.ravel(), cell_divisor=np.ones(16),
                      X_stat=stat, X_seed_means=np.array(means))
        hashes = {stem: {key: row[key+"_sha256"] for key in ("product", "side")}
                  for group in self.rows.values() for stem, row in group.items()}
        meta = dict(schema="v2-s1-assembly/1", status="PRELIMINARY", definition="139",
                    n_stat=N, seeds=self.inp["seeds"], normalization_fraction=.014, binning="H2",
                    cells=[f"R{i:02}" for i in range(16)], blocks=sorted(blocks),
                    not_included=["D", "C_ML", "h", "Rvp1pi", "C_resp", "run-period", "V_F"],
                    flux_weights=dict(sum=sum(self.weights), n_eff=sum(self.weights)**2/sum(self.weights**2)),
                    members_sha256=hashes, code_sha256={"synthetic.py": sha(b"reference")},
                    classes={cls: dict(members=len(self.rows[cls]), union_max_rel=0.0) for cls in CLASSES})
        return arrays, meta


class CheckerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.ensemble = Ensemble(Path(tmp.name))

    def setUp(self):
        self.e = self.ensemble
        self.root = self.e.root
        self.inp = copy.deepcopy(self.e.inp)
        self.output = self.root / "record.json"
        self.output.unlink(missing_ok=True)

    def run_checker(self, code, reason=None, *, input_pin=None, assembly_pin=None, cli=False):
        inp = input_pin or self.e.write("test-inputs.json", self.inp)
        assembly = assembly_pin or self.e.assembly
        argv = ["--inputs", str(self.root / inp["path"]), "--expect-inputs-sha256", inp["sha256"],
                "--assembly", str(self.root / assembly["path"]),
                "--expect-assembly-sha256", assembly["sha256"], "--out", str(self.output)]
        if cli:
            child = subprocess.run([sys.executable, "-I", str(CHECKER), *argv],
                                   text=True, capture_output=True, check=False)
            self.assertEqual(child.stderr, "")
            status, screen = child.returncode, child.stdout
        else:
            with redirect_stdout(io.StringIO()) as stream:
                status = checker.main(argv)
            screen = stream.getvalue()
        self.assertEqual(status, code, screen)
        if status == 2:
            return None, screen
        record = json.loads(self.output.read_bytes())
        self.assertEqual(record["verdict"], "PASS" if code == 0 else "FAIL")
        if reason:
            self.assertIn(reason, screen)
            self.assertTrue(any(reason in item for item in record["reasons"]))
        return record, screen

    def side_fault(self, change, cls="central", stem=CENTRAL):
        def edit(product, pmeta, side, smeta):
            change(side, smeta)
        self.member_fault(edit, cls, stem)

    def product_fault(self, change, cls="central", stem=CENTRAL):
        def edit(product, pmeta, side, smeta):
            change(product, pmeta)
            smeta["product_identity_sha256"] = identity(product, pmeta)
        self.member_fault(edit, cls, stem)

    def member_fault(self, edit, cls, stem):
        original = self.e.rows[cls][stem]
        product, side = (archive(self.root / original[key]) for key in ("product", "side"))
        pmeta, smeta = (json.loads(arrays.pop("meta").item()) for arrays in (product, side))
        edit(product, pmeta, side, smeta)
        pins = [self.e.save(f"fault/{name}.npz", **arrays, meta=np.array(json.dumps(meta)))
                for name, arrays, meta in ((stem, product, pmeta), (f"{stem}.union", side, smeta))]

        def replace(rows):
            for row in rows:
                if row["member"] == f"{stem}.npz":
                    for key, pin in zip(("product", "side"), pins):
                        row[key], row[key+"_sha256"] = pin["path"], pin["sha256"]

        self.edit_manifest(cls, replace, stem)

    def edit_manifest(self, cls, edit, stem=None):
        pins = self.inp["classes"][cls]["manifests"]
        for i, pin in enumerate(pins):
            rows = [dict(zip(HEADER, line.split("\t"))) for line in
                    (self.root / pin["path"]).read_text().splitlines()[2:]]
            if stem is None or any(row["member"] == f"{stem}.npz" for row in rows):
                edit(rows)
                pins[i] = self.e.manifest(cls, "fault", rows)
                return
        self.fail(f"test fixture is missing {stem}")

    def edit_roster(self, cls, edit):
        pin = self.inp["classes"][cls]["rosters"][0]
        rows = [dict(zip(ROSTER, line.split("\t"))) for line in
                (self.root / pin["path"]).read_text().splitlines()[2:]]
        edit(rows)
        self.inp["classes"][cls]["rosters"][0] = self.e.roster(cls, "fault", rows)

    def edit_source(self, edit):
        manifest = copy.deepcopy(self.e.source_manifest)
        edit(manifest)
        self.inp["input_manifests"] = [self.e.write("fault/sources.json", manifest)]

    def accept_baseline(self):
        self.run_checker(0)
        self.output.unlink()

    def accept_with_changed_inputs(self):
        pin = self.e.write("test-inputs.json", self.inp)
        arrays = self.e.arrays.copy()
        meta = json.loads(arrays["meta"].item())
        meta["inputs_file_sha256"] = pin["sha256"]
        arrays["meta"] = np.array(json.dumps(meta))
        self.run_checker(0, input_pin=pin, assembly_pin=self.e.save("fault/assembly.npz", **arrays))

    # FORMAT.md §§1, 3. Change a band consistently in every member and source list.
    def edit_universe_band(self, band, count, new_band=None):
        cls = "universe"
        target = new_band or band
        old_stems = [f"universes_{band}_{i}" for i in range(COUNTS[band])]
        new_stems = [f"universes_{target}_{i}" for i in range(count)]
        removed = set(old_stems) - set(new_stems)
        removed_members = {f"{stem}.npz" for stem in removed}
        new_rows, new_rosters, new_sources = [], [], []
        entries = {entry["sha256"]: entry for entry in self.e.sources}
        for i, stem in enumerate(new_stems):
            if stem in self.e.rows[cls]:
                continue
            template = min(i, len(old_stems) - 1)
            row = self.e.rows[cls][old_stems[template]].copy()
            product, side = (archive(self.root / row[key]) for key in ("product", "side"))
            pmeta = json.loads(product.pop("meta").item())
            smeta = json.loads(side.pop("meta").item())
            pmeta["universe"] = f"{target}:{i}"
            if target == "Flux":
                pmeta["flux_universe_file"] = f"flux_{i}.root"
            weights = pmeta["bank_weight_sha256"]
            for key, value in weights.items():
                if value in entries:
                    name = entries[value]["name"].replace(f"/{band}_{template}_", f"/{target}_{i}_")
                    weights[key] = sha(name.encode())
                    new_sources.append(dict(entries[value], name=name, sha256=weights[key]))
            smeta.update(product=f"{stem}.npz", product_identity_sha256=identity(product, pmeta))
            row["member"] = f"{stem}.npz"
            for key, name, arrays, meta in (
                    ("product", stem, product, pmeta), ("side", f"{stem}.union", side, smeta)):
                pin = self.e.save(f"fault/{name}.npz", **arrays, meta=np.array(json.dumps(meta)))
                row[key], row[key+"_sha256"] = pin["path"], pin["sha256"]
            new_rows.append(row)
            new_rosters.append(dict(definition="139", writer="synthetic", stem=stem,
                                    task_argv_sha256=sha(f"argv {stem}".encode()),
                                    **{"class": ROSTER_CLASSES[cls]}))
        def change_manifest(rows):
            rows[:] = [row for row in rows if row["member"] not in removed_members] + new_rows

        def change_roster(rows):
            rows[:] = [row for row in rows if row["stem"] not in removed] + new_rosters

        self.edit_manifest(cls, change_manifest)
        self.edit_roster(cls, change_roster)

        def change_sources(manifest):
            prefixes = tuple(f"{stem.removeprefix('universes_')}_" for stem in removed)
            manifest["inputs"] = [entry for entry in manifest["inputs"]
                                  if not Path(entry["name"]).name.startswith(prefixes)] + new_sources
        self.edit_source(change_sources)

    # User-facing command and record requirements.
    def test_good_and_record_has_no_result_values(self):
        record, screen = self.run_checker(0, cli=True)
        self.assertEqual(screen, "")
        self.assertEqual(record["inputs_sha256"], self.e.inputs["sha256"])
        self.assertEqual(record["assembly_sha256"], self.e.assembly["sha256"])
        self.assertEqual(record["checker_sha256"], sha(CHECKER.read_bytes()))
        self.assertEqual(record["members_per_class"],
                         {cls: len(rows) for cls, rows in self.e.rows.items()})
        self.assertEqual(set(record["arrays"]), set(self.e.arrays))
        self.assertTrue(all(item["verdict"] == "PASS" for item in record["arrays"].values()))
        self.assertEqual(record["independence"],
                         "Not independent of the assembler for two file formats: the product identity "
                         "hash and the ensemble-inputs/1 manifest. Their description was written from "
                         "the module that defines them.")
        self.assertEqual(set(record), {"verdict", "inputs_sha256", "assembly_sha256", "checker_sha256",
                                       "members_per_class", "arrays", "independence", "code_sha256"})
        for result in record["arrays"].values():
            self.assertEqual(set(result), {"verdict", "max_bound_fraction"})
        combined = self.output.read_text() + screen
        for value in self.e.arrays["f"]:
            self.assertNotIn(format(value, ".5e").split("e")[0] + "e", combined)
            self.assertNotIn(str(value), combined)

    def test_existing_record(self):
        original = b"existing record\n\0"
        self.output.write_bytes(original)
        self.run_checker(2, cli=True)
        self.assertEqual(self.output.read_bytes(), original)

    def test_bad_arguments(self):
        result = subprocess.run([sys.executable, "-I", str(CHECKER)], capture_output=True)
        self.assertEqual(result.returncode, 1)

    def test_imports(self):
        source = ast.parse(CHECKER.read_text())
        for node in ast.walk(source):
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                names = [node.module]
            else:
                continue
            for name in names:
                self.assertIn(name.split(".")[0], sys.stdlib_module_names | {"numpy"})
        for node in ast.walk(source):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if isinstance(node.func.value, ast.Name) and node.func.value.id == "np" and node.func.attr == "load":
                    option = next(arg.value for arg in node.keywords if arg.arg == "allow_pickle")
                    self.assertIs(option.value, False)

    def test_unexpected_exception(self):
        with patch.object(checker, "recompute", side_effect=RuntimeError("private number")):
            _, screen = self.run_checker(1, "unexpected checker error")
        self.assertNotIn("private number", screen)

    # FORMAT.md §§1–2 and FORMAT-SUPPLEMENT.md
    def test_input_digest(self):
        self.run_checker(1, "inputs: sha256", input_pin=dict(self.e.inputs, sha256=sha(b"bad")))

    def test_assembly_digest(self):
        self.run_checker(1, "assembly: sha256", assembly_pin=dict(self.e.assembly, sha256=sha(b"bad")))

    def test_pinned_file_digests(self):
        for key in ("binning", "h2_definition", "flux_constraint", "x01", "cmodel", "input_manifests"):
            with self.subTest(key=key):
                self.inp = copy.deepcopy(self.e.inp)
                pin = self.inp[key][0] if key == "input_manifests" else self.inp[key]
                pin["sha256"] = sha(b"bad")
                self.output.unlink(missing_ok=True)
                self.run_checker(1, f"{key}: sha256")

    def test_unknown_inputs_key(self):
        self.inp["unexpected"] = None
        self.run_checker(1, "unknown key unexpected")

    def test_repeated_inputs_key(self):
        pin = self.e.write("fault/repeated.json", json.dumps(self.inp).encode()[:-1]+b', "n_stat": 6}')
        self.run_checker(1, "repeated key n_stat", input_pin=pin)

    def test_missing_inputs_key(self):
        del self.inp["n_stat"]
        self.run_checker(1, "missing key n_stat")

    def test_nonfinite_inputs_number(self):
        raw = json.dumps(dict(self.inp, normalization_fraction=float("nan"))).encode()
        self.run_checker(1, "non-finite JSON number", input_pin=self.e.write("fault/nonfinite.json", raw))

    def test_replicas_exceed_stat(self):
        self.inp["seeds"]["replicas"] = N + 1
        self.run_checker(1, "replicas")

    def test_repeated_seed(self):
        self.inp["seeds"]["others"].append(SEEDS[0])
        self.run_checker(1, "seed named twice")

    def test_input_manifest_wrong_definition(self):
        self.edit_source(lambda m: m.update(definition="135"))
        self.run_checker(1, "input_manifests: definition")

    def test_numeric_definition(self):
        for location, reason in (("inputs", "inputs: definition"),
                                 ("side", "side definition mismatch"),
                                 ("input manifest", "input_manifests: definition mismatch")):
            with self.subTest(location=location):
                self.inp = copy.deepcopy(self.e.inp)
                self.output.unlink(missing_ok=True)
                self.accept_baseline()
                if location == "inputs":
                    self.inp["definition"] = 139
                elif location == "side":
                    self.side_fault(lambda _, meta: meta.update(definition=139))
                else:
                    self.edit_source(lambda manifest: manifest.update(definition=139))
                self.run_checker(1, reason)

    def test_null_input_receipt(self):
        # FORMAT-SUPPLEMENT.md allows null only for definition "135".
        self.accept_baseline()
        self.edit_source(lambda manifest: manifest["inputs"][0].update(receipt=None))
        self.run_checker(1, "input_manifests: empty or invalid relative path")
        self.inp["definition"] = "135"

        def change_definition_and_receipt(manifest):
            manifest["definition"] = "135"
            manifest["inputs"][0]["receipt"] = None

        self.edit_source(change_definition_and_receipt)
        sources = checker.input_sources(self.root, self.inp)
        entry = self.e.sources[0]
        self.assertEqual(sources[Path(entry["name"]).parts], entry["sha256"])

    def test_input_manifest_conflicting_digests(self):
        entry = dict(self.e.sources[0], sha256=sha(b"different"))
        self.inp["input_manifests"].append(self.e.write("fault/conflict.json", dict(
            schema="ensemble-inputs/1", definition="139", inputs=[entry])))
        self.run_checker(1, "conflicting input digests")

    def test_x01_bad_factor(self):
        for value in (0, -1, np.nan, np.inf):
            with self.subTest(value=value):
                self.output.unlink(missing_ok=True)
                scale = self.e.scale.copy()
                scale[0, 0] = value
                self.inp["x01"] = self.e.save("fault/x01.npz", phi_cv=self.e.phi, scale=scale)
                self.run_checker(1, "x01: scale")

    def test_flux_constraint(self):
        lines = (self.root / self.e.inp["flux_constraint"]["path"]).read_bytes().splitlines(keepends=True)
        for replacement, reason in (
                (b"", "incomplete or zero Flux weights"), (lines[1], "repeated Flux index"),
                (b"Flux 0 -1\n", "invalid Flux weight"), (b"Flux 0 inf\n", "invalid Flux weight"),
                (b"Flux 100 1\n", "incomplete or zero Flux weights"),
                (b"Flux -1 1\n", "negative Flux index"), (b"Flux 0.5 1\n", "invalid Flux index")):
            with self.subTest(replacement=replacement):
                self.inp = copy.deepcopy(self.e.inp)
                self.output.unlink(missing_ok=True)
                self.accept_baseline()
                self.inp["flux_constraint"] = self.e.write("fault/flux.txt", replacement+b"".join(lines[1:]))
                self.run_checker(1, f"flux_constraint: {reason}")

    def test_flux_tail_is_ignored(self):
        recomputed = []
        recompute = checker.recompute

        def collect(*args):
            result = recompute(*args)
            recomputed.append(result[0])
            return result

        with patch.object(checker, "recompute", side_effect=collect):
            self.accept_baseline()
            lines = (self.root / self.inp["flux_constraint"]["path"]).read_text().splitlines(keepends=True)
            unused = ("-7", "nan", "inf", "unused")
            tail = [f"Flux {i} {unused[i % len(unused)]}\n" for i in range(100, 1000)]
            self.inp["flux_constraint"] = self.e.write("fault/flux.txt", "".join(lines[:100]+tail).encode())
            self.accept_with_changed_inputs()
        before, after = recomputed
        self.assertEqual(before.keys(), after.keys())
        for name in before:
            self.assertTrue(np.array_equal(before[name], after[name]), name)

    def test_unauthorized_grid(self):
        self.inp["binning"] = self.e.write("fault/grid.json", dict(
            schema="v2-binning/1", kind="grid", name="grid", edges={"pt": [0, 4.5]},
            value="integral", declaration=self.e.write("fault/declaration", b"Grid declaration.")))
        self.run_checker(1, "grid declaration: digest is not approved")

    def test_grid_projection(self):
        edges = [np.array([0., 1., 3., 4.]), np.array([0., 2., 3.]),
                 np.array([0., .5, 2.]), np.array([0., 1.]), np.array([0., 1.])]
        binning = {"edges": {"eavail": [0, .5, 2], "pt": [1, 4]}, "value": "density"}
        cells, divisor = checker.grid_projection(edges, binning)
        expected = np.array([-1] * 4 + [0, 1, 0, 1] * 2, dtype=np.int32)
        np.testing.assert_array_equal(cells, expected)
        np.testing.assert_array_equal(divisor, [1.5, 4.5])
        _, integral = checker.grid_projection(edges, dict(binning, value="integral"))
        np.testing.assert_array_equal(integral, [1., 1.])
        binning["edges"]["pt"] = [1, 2.5]
        with self.assertRaisesRegex(checker.Refusal, "grid pt edges"):
            checker.grid_projection(edges, binning)

    def test_fine_map_digest(self):
        self.inp["h2_definition"]["fine_map_sha256"] = sha(b"bad")
        self.run_checker(1, "fine_map_sha256")

    def test_roster_digest(self):
        self.inp["classes"]["stat"]["rosters"][0]["sha256"] = sha(b"bad")
        self.run_checker(1, "roster: sha256")

    def test_roster_definition(self):
        self.accept_baseline()
        self.edit_roster("stat", lambda rows: rows[0].update(definition="135"))
        self.run_checker(1, "roster definition mismatch")

    def test_roster_class_and_writer_are_labels(self):
        self.edit_roster("stat", lambda rows: rows[0].update({"class": "my own label",
                                                            "writer": "another writer"}))
        self.accept_with_changed_inputs()

    def test_manifest_digest(self):
        self.inp["classes"]["stat"]["manifests"][0]["sha256"] = sha(b"bad")
        self.run_checker(1, "manifest: sha256")

    def test_manifest_member_file_name(self):
        for member, reason in ((STAT, "member must end in .npz"),
                               ("different.npz", "member differs from product file name")):
            with self.subTest(member=member):
                self.inp = copy.deepcopy(self.e.inp)
                self.output.unlink(missing_ok=True)
                self.accept_baseline()
                self.edit_manifest("stat", lambda rows: rows[0].update(member=member), STAT)
                self.run_checker(1, reason)

    def test_manifest_reference_digest(self):
        for cls in CLASSES:
            with self.subTest(cls=cls):
                self.inp = copy.deepcopy(self.e.inp)
                self.output.unlink(missing_ok=True)
                self.accept_baseline()
                self.edit_manifest(cls, lambda rows: rows[0].update(reference_sha256="g" * 64))
                self.run_checker(1, "invalid reference_sha256")

    def test_report_digest(self):
        self.inp["classes"]["stat"]["manifests"][0]["report"]["sha256"] = sha(b"bad")
        self.run_checker(1, "report: sha256")

    def test_report_binds_manifest(self):
        pin = self.inp["classes"]["stat"]["manifests"][0]
        report = json.loads((self.root / pin["report"]["path"]).read_bytes())
        report["manifest"]["sha256"] = sha(b"different")
        pin["report"] = self.e.write("fault/report.json", report)
        self.run_checker(1, "report: manifest.sha256")

    def test_failed_class_report(self):
        for control in ("C-COMPLETE", "C-REPEAT"):
            with self.subTest(control=control):
                self.output.unlink(missing_ok=True)
                pin = copy.deepcopy(self.e.inp["classes"]["stat"]["manifests"][0])
                report = json.loads((self.root / pin["report"]["path"]).read_bytes())
                report[control]["pass"] = False
                pin["report"] = self.e.write("fault/report.json", report)
                self.inp["classes"]["stat"]["manifests"][0] = pin
                self.run_checker(1, f"{control}.pass")

    def test_missing_class_report(self):
        self.accept_baseline()
        self.inp["classes"]["stat"]["manifests"][0]["report"] = None
        self.run_checker(1, "missing class report")

    def test_member_named_twice(self):
        self.edit_manifest("stat", lambda rows: rows.append(rows[0].copy()))
        self.run_checker(1, "member named twice in manifest")

    def test_member_named_twice_in_roster(self):
        self.edit_roster("stat", lambda rows: rows.append(rows[0].copy()))
        self.run_checker(1, "member named twice in roster")

    def test_rejected_attempt_conflicts_with_accepted_attempt(self):
        self.edit_manifest("central", lambda rows: rows[0].update(rejected_attempts="members"))
        self.run_checker(1, "rejected_attempts conflicts with accepted attempt")

    def test_repeated_rejected_attempt(self):
        self.edit_manifest("central", lambda rows: rows[0].update(rejected_attempts="old,old"))
        self.run_checker(1, "rejected_attempts repeated")

    def test_member_missing_from_roster(self):
        self.edit_roster("stat", lambda rows: rows.pop())
        self.run_checker(1, f"{STAT}: missing from roster")

    def test_member_missing_from_manifest(self):
        self.edit_manifest("stat", lambda rows: rows.pop(0))
        self.run_checker(1, "member missing from manifest")

    def test_member_missing_from_replica_range(self):
        self.accept_baseline()
        self.edit_roster("stat", lambda rows: rows.pop())
        self.edit_manifest("stat", lambda rows: rows.pop(0))
        self.run_checker(1, "stat member range mismatch")

    def test_rvp1pi(self):
        self.accept_baseline()
        self.edit_universe_band("Rvp2pi", 2, "Rvp1pi")
        self.run_checker(1, "Rvp1pi refused")

    def test_universe_band_table(self):
        self.assertEqual(checker.UNIVERSE_COUNTS, COUNTS)
        self.assertEqual(len(COUNTS), 38)
        self.assertEqual(sum(COUNTS.values()), 175)

    def test_unknown_universe_band(self):
        self.accept_baseline()
        self.edit_universe_band("Rvp2pi", 2, "UnknownBand")
        self.run_checker(1, "UnknownBand unknown universe band")

    def test_universe_band_counts(self):
        for band, count, reason in (
                ("Rvp2pi", 0, "missing ['universes_Rvp2pi_0']"),
                ("Rvp2pi", 3, "extra ['universes_Rvp2pi_2']"),
                ("2p2h", 2, "missing ['universes_2p2h_2']"),
                ("Flux", 99, "missing ['universes_Flux_99']"),
                ("Flux", 101, "extra ['universes_Flux_100']")):
            with self.subTest(band=band, count=count):
                self.inp = copy.deepcopy(self.e.inp)
                self.output.unlink(missing_ok=True)
                self.accept_baseline()
                self.edit_universe_band(band, count)
                self.run_checker(1, reason)

    # FORMAT.md §3 member checks, in numbered order.
    def test_member_product_digest(self):
        self.edit_manifest("central", lambda rows: rows[0].update(product_sha256=sha(b"bad")))
        self.run_checker(1, f"{CENTRAL}: product: sha256")

    def test_member_side_digest(self):
        self.edit_manifest("central", lambda rows: rows[0].update(side_sha256=sha(b"bad")))
        self.run_checker(1, f"{CENTRAL}: side: sha256")

    def test_member_side_schema(self):
        self.side_fault(lambda _, meta: meta.update(schema="wrong"))
        self.run_checker(1, "side schema")

    def test_member_side_definition(self):
        self.side_fault(lambda _, meta: meta.update(definition="135"))
        self.run_checker(1, "side definition")

    def test_member_link(self):
        self.side_fault(lambda _, meta: meta.update(product_identity_sha256=sha(b"bad")))
        self.run_checker(1, "C-LINK product_identity_sha256")

    def test_member_union_conservation(self):
        self.side_fault(lambda side, _: side["union_xsec"].__setitem__((0, 0, 0, 0, 0), 4e-39))
        record, screen = self.run_checker(1, "C-UNION (a) mismatch")
        self.assertNotIn("4e-39", screen + json.dumps(record))
        self.assertNotIn(str(self.e.arrays["f"][0]), screen + json.dumps(record))

    def test_member_union_zero_exactly(self):
        self.product_fault(lambda prod, _: prod["xsec_flat"].__setitem__(0, 0))
        self.run_checker(1, "C-UNION (a) mismatch")

    def test_member_negative(self):
        self.product_fault(lambda prod, _: prod["xsec_flat"].__setitem__(0, -1e-39))
        self.run_checker(1, "xsec_flat negative")

    def test_member_cross_section_dtype(self):
        self.accept_baseline()
        self.product_fault(lambda prod, _: prod.update(xsec_flat=prod["xsec_flat"].astype("float32")))
        self.run_checker(1, "xsec_flat dtype")

    def test_member_nonfinite(self):
        self.side_fault(lambda side, _: side["union_xsec"].__setitem__((0, 0, 0, 0, 0), np.inf))
        self.run_checker(1, "union_xsec non-finite")

    def test_member_estimator(self):
        self.product_fault(lambda _, meta: meta["refinement"]["classifier_params"].update(num_leaves=32))
        self.run_checker(1, "refinement.classifier_params: num_leaves")

    def test_member_replica_metadata(self):
        self.product_fault(lambda _, meta: meta.update(jitter_seed=102), "stat", STAT)
        self.run_checker(1, f"{STAT}: product: jitter_seed")

    def test_member_source(self):
        stem = f"lat_{LATERALS[0]}_0_b-_j-"
        self.product_fault(lambda _, meta: meta.update(input_npz_sha256=sha(b"bad")), "lateral", stem)
        self.run_checker(1, f"{stem}: product: input_npz_sha256")

    def test_member_universe_weights(self):
        self.product_fault(lambda _, meta: meta["bank_weight_sha256"].update(wr=sha(b"bad")),
                           "universe", FLUX)
        self.run_checker(1, f"{FLUX}: product: bank_weight_sha256: wr")

    def test_missing_universe_weight(self):
        self.accept_baseline()
        self.product_fault(lambda _, meta: meta["bank_weight_sha256"].pop("wr"), "universe", FLUX)
        self.run_checker(1, f"{FLUX}: product: bank_weight_sha256: missing key wr")

    def test_member_universe_flux_provenance(self):
        self.product_fault(lambda _, meta: meta.pop("flux_universe_file"), "universe", FLUX)
        self.run_checker(1, f"{FLUX}: product: flux_universe_file")

    def test_shared_member_file_digest(self):
        for field in ("product", "side"):
            with self.subTest(field=field):
                self.inp = copy.deepcopy(self.e.inp)
                self.output.unlink(missing_ok=True)
                orig = self.e.rows["central"][CENTRAL]
                path = orig[field]
                if field == "product":
                    path = self.e.write(f"fault/{STAT}.npz", (self.root / path).read_bytes())["path"]
                def swap(rows):
                    rows[0].update({field: path, field + "_sha256": orig[field + "_sha256"]})
                self.edit_manifest("stat", swap, STAT)
                self.run_checker(1, f"{STAT}: {field}: shared {field} sha256")

    def test_shared_product_identity(self):
        band = LATERALS[0]
        first = f"lat_{band}_0_b-_j-"
        second = f"lat_{band}_1_b-_j-"
        p, s = (archive(self.root / self.e.rows["lateral"][first][key]) for key in ("product", "side"))
        def duplicate(prod, pmeta, side, smeta):
            prod.update({key: value for key, value in p.items() if key != "meta"})
            side.update({key: value for key, value in s.items() if key != "meta"})
            pmeta.update(json.loads(p["meta"].item()), slurm_job="different run")
            smeta.update(json.loads(s["meta"].item()), comment="different file")
        self.member_fault(duplicate, "lateral", second)
        def change_sources(manifest):
            entries = {item["name"]: item for item in manifest["inputs"]}
            for suffix in ("v2", "bkg"):
                entries[f"dump/lat_{band}_1_{suffix}.npz"]["sha256"] = (
                    entries[f"dump/lat_{band}_0_{suffix}.npz"]["sha256"])
        self.edit_source(change_sources)
        self.run_checker(1, f"{second}: side: shared product_identity_sha256")

    def test_member_inconsistent_edges(self):
        self.side_fault(lambda side, _: side["union_edges_1"].__setitem__(1, 1.6), "stat", STAT)
        self.run_checker(1, f"{STAT}: union_edges differ")

    # FORMAT.md §4
    def test_x01_flux_digest(self):
        self.side_fault(lambda _, m: m["normalization"].update(flux_cv_sha256=sha(b"bad")))
        self.run_checker(1, "flux_cv_sha256")

    def test_x01_flux_dtype_name(self):
        self.side_fault(lambda _, m: m["normalization"].update(flux_cv_dtype=None))
        self.run_checker(1, "flux_cv_dtype: missing or invalid dtype name")

    def test_x01_flux_inexact_cast(self):
        self.inp["x01"] = self.e.save("fault/x01.npz", phi_cv=self.e.phi+.00001, scale=self.e.scale)
        self.run_checker(1, "phi_cv changes in flux_cv_dtype")

    def change_model(self, edit):
        model = archive(self.root / self.e.inp["cmodel"]["path"])
        edit(model)
        self.inp["cmodel"].update(self.e.save("fault/model.npz", **model))

    def test_model_wrong_size(self):
        self.change_model(lambda model: model.update(fraction=model["fraction"][:-1]))
        self.run_checker(1, "cmodel: fractional matrix shape")

    def test_model_asymmetric(self):
        self.change_model(lambda model: model["fraction"].__setitem__((0, 1), .1))
        self.run_checker(1, "cmodel: fractional matrix asymmetric")

    def test_model_null(self):
        self.accept_baseline()
        self.inp["cmodel"] = None
        self.run_checker(1, "cmodel is null")

    def test_model_absolute_mismatch(self):
        self.change_model(lambda model: model["absolute"].__setitem__((0, 0), 0))
        self.run_checker(1, "cmodel: absolute matrix mismatch")

    def test_model_absolute_dtype(self):
        self.accept_baseline()
        self.change_model(lambda model: model.update(absolute=model["absolute"].astype("float32")))
        self.run_checker(1, "cmodel: absolute matrix dtype")

    def test_total_not_psd(self):
        def edit(model):
            model["fraction"] *= -10000
            model["absolute"] *= -10000
        self.change_model(edit)
        self.run_checker(1, "C_total not PSD")

    def test_wrong_band_denominator_is_visible(self):
        rows = [self.e.vectors[f"universes_2p2h_{i}"] for i in range(3)]
        self.assert_block_differs(scatter(rows, 2), "C_band_2p2h")

    def test_unweighted_flux_is_visible(self):
        rows = [self.e.vectors[f"universes_Flux_{i}"] for i in range(100)]
        self.assert_block_differs(scatter(rows, len(rows)), "C_band_Flux")

    def test_minos_after_projection_is_visible(self):
        self.assert_minos_differs(0)

    def test_minos_wrong_pt_is_visible(self):
        self.assert_minos_differs(1)

    def assert_minos_differs(self, index):
        delta = self.e.minos_variants[1][index] - self.e.minos_variants[0][index]
        self.assert_block_differs(np.outer(delta, delta) / 4, f"C_lat_{MINOS}")

    def assert_block_differs(self, block, key):
        f = self.e.arrays["f"]
        self.assertTrue(np.any(np.abs(block-self.e.arrays[key]) > 1e-13 * np.outer(f, f)))

    def test_seed_means_wrong_order_is_visible(self):
        means = self.e.arrays["X_seed_means"]
        self.assertTrue(np.any(np.abs(means[[0, 2, 1]] - means) > 1e-13 * np.abs(means)))

    # FORMAT.md §5
    def alter_output(self, edit, code, reason=None):
        arrays = self.e.arrays.copy()
        edit(arrays)
        pin = self.e.save("fault/assembly.npz", **arrays)
        return self.run_checker(code, reason, assembly_pin=pin)

    def test_missing_array(self):
        self.alter_output(lambda arrays: arrays.pop("C_seed"), 1, "C_seed: missing array")

    def test_extra_array(self):
        self.alter_output(lambda arrays: arrays.update(extra=np.array(1)), 1, "extra: unexpected array")

    def test_wrong_array_dtype(self):
        self.alter_output(lambda a: a.update(cell_of_union=a["cell_of_union"].astype("int64")), 1,
                          "cell_of_union dtype")

    def test_wrong_array_shape(self):
        self.alter_output(lambda a: a.update(f=a["f"][:-1]), 1, "f shape")

    def test_exact_array_comparisons(self):
        for name in ("cell_of_union", "cell_divisor", "C_model_frac"):
            with self.subTest(name=name):
                self.output.unlink(missing_ok=True)
                def edit(a):
                    arr = a[name].copy()
                    arr.flat[0] = np.nextafter(arr.flat[0], np.inf) if arr.dtype.kind == "f" else -1
                    a[name] = arr
                self.alter_output(edit, 1, f"{name}: exact comparison failed")

    def test_assembly_nonfinite(self):
        for value in (np.nan, np.inf):
            with self.subTest(value=value):
                self.output.unlink(missing_ok=True)
                self.alter_output(lambda a: a.update(f=np.full(16, value)), 1, "f non-finite")

    def test_output_metadata(self):
        changes = [
            ("schema", "other"), ("status", "other"), ("inputs_file_sha256", "other"),
            ("definition", "135"), ("definition", 139), ("n_stat", 7), ("seeds", {}),
            ("normalization_fraction", .1),
            ("binning", "other"), ("cells", []), ("blocks", []), ("not_included", [1]),
            ("flux_weights", {"sum": 1., "n_eff": 1.}), ("members_sha256", {}),
            ("classes", {}), ("code_sha256", {"x": "bad"}), ("unrecognized", None),
        ]
        # The good CLI test runs the full comparison; exercise each metadata field on its own here.
        meta = json.loads(self.e.arrays["meta"].item())
        checker.compare_meta(meta, meta, "h2-cells")
        for key, bad in changes:
            with self.subTest(key=key), self.assertRaisesRegex(checker.Refusal, key):
                checker.compare_meta(dict(meta, **{key: bad}), meta, "h2-cells")

    def test_zero_comparison_bound(self):
        actual = np.array([0.0, np.nextafter(0., 1.)])
        ratios = checker.ratio_array(actual, np.zeros(2))
        self.assertEqual(ratios[0], 0.)
        self.assertEqual(ratios[1], np.inf)

    # FORMAT.md §6. Use only the first stat batch and keep the whole stat roster.
    def plumbing_batch(self, with_report=False):
        self.inp = copy.deepcopy(self.e.inp)
        stat = self.inp["classes"]["stat"]
        stat["manifests"] = stat["manifests"][:1]
        if not with_report:
            stat["manifests"][0]["report"] = None
        self.inp.update(mode="plumbing", classes={"stat": stat}, cmodel=None, input_manifests=[])
        self.inp["seeds"]["replicas"] = 7

    def plumbing_files(self, counts, edit=None):
        inp = self.e.write("test-inputs.json", self.inp)
        summary = dict(schema="v2-s1-plumbing/1", status="PRELIMINARY",
                       inputs_file_sha256=inp["sha256"], definition="139", binning="H2",
                       code_sha256={"assembler.py": sha(b"plumbing reference").upper()},
                       classes={cls: dict(members=count, union_max_rel=1e-12)
                                for cls, count in counts.items()}, note="Synthetic batch")
        raw = edit(summary) if edit else None
        if raw is None:
            raw = json.dumps(summary)
        return inp, self.e.write("plumbing.json", raw.encode())

    def run_plumbing(self, counts, code=0, reason=None, *, edit=None, cli=False):
        inp, assembly = self.plumbing_files(counts, edit)
        record, screen = self.run_checker(code, reason, input_pin=inp, assembly_pin=assembly, cli=cli)
        if code == 0:
            self.assertEqual(screen, "")
            self.assertEqual(record["members_per_class"], {cls: counts.get(cls, 0) for cls in CLASSES})
            self.assertEqual(record["arrays"], {"meta": {"verdict": "PASS", "max_bound_fraction": None}})
            self.assertEqual(record["code_sha256"], {"assembler.py": sha(b"plumbing reference").upper()})
        return record, screen

    def accept_plumbing(self, counts):
        self.run_plumbing(counts)
        self.output.unlink()

    def test_plumbing_stat_batch(self):
        for report in (False, True):
            with self.subTest(report=report):
                self.plumbing_batch(with_report=report)
                self.accept_plumbing({"stat": 3})

    def test_plumbing_empty_batch(self):
        self.plumbing_batch()
        self.accept_plumbing({"stat": 3})
        self.edit_manifest("stat", lambda rows: rows.clear())
        self.inp["classes"]["stat"]["manifests"][0]["report"] = None
        self.run_plumbing({"stat": 0}, 1, "no member in any class")

    def test_plumbing_laterals_without_central(self):
        self.inp.update(mode="plumbing", classes={"lateral": self.inp["classes"]["lateral"]},
                        cmodel=dict(self.inp["cmodel"], path="absent-model.npz"))
        self.run_plumbing({"lateral": 10})

    def test_plumbing_complete(self):
        self.inp["mode"] = "plumbing"
        self.run_plumbing(dict(central=1, stat=6, seed=10, universe=175, lateral=10))

    def test_plumbing_edges_without_central(self):
        self.plumbing_batch()
        self.accept_plumbing({"stat": 3})
        stem = "data_b2_j102"
        self.side_fault(lambda side, _: side["union_edges_1"].__setitem__(1, 1.6), "stat", stem)
        self.run_plumbing({"stat": 3}, 1, f"{stem}: union_edges differ")

    def test_plumbing_minos_flux_binding(self):
        self.inp.update(mode="plumbing", classes={"lateral": self.inp["classes"]["lateral"]})
        self.accept_plumbing({"lateral": 10})
        stem = f"lat_{MINOS}_0_b-_j-"
        self.side_fault(lambda _, meta: meta["normalization"].update(flux_cv_sha256=sha(b"bad")),
                        "lateral", stem)
        self.run_plumbing({"lateral": 10}, 1, f"{stem}: normalization: flux_cv_sha256 mismatch")

    def test_plumbing_missing_input_source(self):
        self.inp.update(mode="plumbing", classes={"universe": self.inp["classes"]["universe"]})
        self.accept_plumbing({"universe": 175})
        self.inp["input_manifests"] = []
        self.run_plumbing({"universe": 175}, 1, "missing or ambiguous input digest for bank/2p2h_0_wt.npy")

    def test_plumbing_record_and_screen_have_no_member_values(self):
        self.plumbing_batch()
        record, screen = self.run_plumbing({"stat": 3}, cli=True)
        self.assertEqual(set(record), {"verdict", "inputs_sha256", "assembly_sha256", "checker_sha256",
                                       "members_per_class", "arrays", "independence", "code_sha256"})
        combined = self.output.read_text() + screen
        for stem in (STAT, "data_b2_j102", "data_b3_j103"):
            row = self.e.rows["stat"][stem]
            product, side = (archive(self.root / row[key]) for key in ("product", "side"))
            for value in (*self.e.vectors[stem], product["xsec_flat"][0], side["union_xsec"].flat[0]):
                self.assertNotIn(format(value, ".5e").split("e")[0] + "e", combined)
                self.assertNotIn(str(value), combined)

    def test_plumbing_member_outside_declared_set(self):
        self.plumbing_batch()
        self.accept_plumbing({"stat": 3})
        stem = "data_b9_j109"
        row = self.e.rows["stat"][STAT]
        pin = self.e.write(f"fault/{stem}.npz", (self.root / row["product"]).read_bytes())
        self.edit_manifest("stat", lambda rows: rows[0].update(member=f"{stem}.npz", product=pin["path"]))
        self.edit_roster("stat", lambda rows: rows[-1].update(stem=stem))
        self.run_plumbing({"stat": 3}, 1, f"stat member range mismatch; extra ['{stem}']")

    def test_plumbing_member_missing_from_roster(self):
        self.plumbing_batch()
        self.accept_plumbing({"stat": 3})
        self.edit_roster("stat", lambda rows: rows.pop())
        self.run_plumbing({"stat": 3}, 1, f"{STAT}: missing from roster")

    def test_plumbing_changed_member_files(self):
        for field in ("product", "side"):
            with self.subTest(field=field):
                self.plumbing_batch()
                row = self.e.rows["stat"][STAT]
                raw = (self.root / row[field]).read_bytes()
                pin = self.e.write(f"fault/{Path(row[field]).name}", raw)
                self.edit_manifest("stat", lambda rows: rows[0].update({field: pin["path"]}))
                self.accept_plumbing({"stat": 3})
                try:
                    self.e.write(pin["path"], raw + b"changed")
                    self.run_plumbing({"stat": 3}, 1, f"{STAT}: {field}: sha256 mismatch")
                finally:
                    self.output.unlink(missing_ok=True)

    def test_plumbing_union_conservation(self):
        self.plumbing_batch()
        self.accept_plumbing({"stat": 3})
        self.side_fault(lambda side, _: side["union_xsec"].flat.__setitem__(0, 4e-39), "stat", STAT)
        record, screen = self.run_plumbing({"stat": 3}, 1, "C-UNION (a) mismatch")
        self.assertNotIn("4e-39", screen + json.dumps(record))

    def test_plumbing_shared_product(self):
        self.plumbing_batch()
        self.accept_plumbing({"stat": 3})
        row = self.e.rows["stat"][STAT]
        stem = "data_b2_j102"
        pin = self.e.write(f"fault/{stem}.npz", (self.root / row["product"]).read_bytes())
        self.edit_manifest("stat", lambda rows: rows[1].update(product=pin["path"],
                                                              product_sha256=pin["sha256"]))
        self.run_plumbing({"stat": 3}, 1, f"{stem}: product: shared product sha256")

    def test_plumbing_report_failure(self):
        self.plumbing_batch(with_report=True)
        self.accept_plumbing({"stat": 3})
        pin = self.inp["classes"]["stat"]["manifests"][0]
        report = json.loads((self.root / pin["report"]["path"]).read_bytes())
        report["C-REPEAT"]["pass"] = False
        pin["report"] = self.e.write("fault/report.json", report)
        self.run_plumbing({"stat": 3}, 1, "report: C-REPEAT.pass")

    def test_plumbing_class_list(self):
        for fault, reason in (("unknown", "unknown class other"),
                              ("none", "classes must be a non-empty object"),
                              ("no roster", "stat: missing roster"),
                              ("no manifest", "stat: manifests")):
            with self.subTest(fault=fault):
                self.plumbing_batch()
                self.accept_plumbing({"stat": 3})
                classes = self.inp["classes"]
                if fault == "unknown":
                    classes["other"] = classes["stat"]
                elif fault == "none":
                    classes.clear()
                else:
                    classes["stat"][fault.split()[1] + "s"] = []
                self.run_plumbing({"stat": 3}, 1, reason)
                self.output.unlink()

    def test_plumbing_metadata(self):
        def remove_note(meta):
            del meta["note"]

        cases = [
            ("count", lambda m: m["classes"]["stat"].update(members=2), "classes: stat: members mismatch"),
            ("count type", lambda m: m["classes"]["stat"].update(members=3.0),
             "classes: stat: members mismatch"),
            ("bound", lambda m: m["classes"]["stat"].update(union_max_rel=2e-12),
             "classes: stat: union_max_rel"),
            ("NaN", lambda m: m["classes"]["stat"].update(union_max_rel=float("nan")),
             "non-finite JSON number"),
            ("missing key", remove_note, "missing key note"),
            ("extra key", lambda m: m.update(extra=None), "unknown key extra"),
            ("repeat key", lambda m: json.dumps(m)[:-1] + ', "note": "again"}', "repeated key note"),
            ("digest", lambda m: m.update(inputs_file_sha256=sha(b"different inputs")),
             "inputs_file_sha256 mismatch"),
        ]
        for label, edit, reason in cases:
            with self.subTest(label=label):
                self.plumbing_batch()
                self.accept_plumbing({"stat": 3})
                record, _ = self.run_plumbing({"stat": 3}, 1, f"assembly: meta: {reason}", edit=edit)
                self.assertEqual(record["arrays"], {"meta": {"verdict": "FAIL", "max_bound_fraction": None}})
                self.output.unlink()

    def test_plumbing(self):
        self.plumbing_batch()
        self.accept_plumbing({"stat": 3})
        self.run_checker(1, "expected plumbing JSON")

    def test_unknown_mode(self):
        self.accept_baseline()
        self.inp["mode"] = "other"
        self.run_checker(1, "mode mismatch")

    def test_assembly_refuses_plumbing_json(self):
        self.accept_baseline()
        _, plumbing = self.plumbing_files(dict(central=1, stat=6, seed=10, universe=175, lateral=10))
        self.run_checker(1, "assembly: unreadable or invalid data", assembly_pin=plumbing)

    def test_assembly_missing_class(self):
        self.accept_baseline()
        del self.inp["classes"]["central"]
        self.run_checker(1, "missing key central")

    # FORMAT.md §5. Only the claimed assembly changes in the per-array tests.
    comparison_result = None

    def comparison_recompute(self, base, inp, record):
        self.assertEqual(base, self.root)
        self.assertEqual(inp, self.e.inp)
        self.assertEqual(record["inputs_sha256"], self.e.inputs["sha256"])
        if CheckerTests.comparison_result is None:
            result = self.original_recompute(base, inp, record)
            CheckerTests.comparison_result = result, record["members_per_class"].copy()
        result, counts = CheckerTests.comparison_result
        record["members_per_class"].update(counts)
        return result


def comparison_test(name):
    def test(self):
        for multiple, code in ((10, 1), (.1, 0)):
            with self.subTest(multiple=multiple):
                self.output.unlink(missing_ok=True)
                def edit(arrays):
                    arr = arrays[name].copy()
                    scale = self.e.arrays["f"][0]**2 if name.startswith("C_") else abs(arr.flat[0])
                    arr.flat[0] += multiple * 1e-13 * scale
                    arrays[name] = arr
                reason = f"{name}: comparison outside bound" if code else None
                self.original_recompute = checker.recompute
                with patch.object(checker, "recompute", side_effect=self.comparison_recompute):
                    record, _ = self.alter_output(edit, code, reason)
                self.assertAlmostEqual(record["arrays"][name]["max_bound_fraction"], multiple, delta=.01)
    return test


# One independently reported test per block, plus the three relative vector arrays.
COMPARED = ["C_stat", "C_seed", "C_normalization", "C_e", "C_model_abs", "C_total",
            *(f"C_band_{band}" for band in COUNTS), *(f"C_lat_{band}" for band in LATERALS),
            "f", "X_stat", "X_seed_means"]
for name in COMPARED:
    setattr(CheckerTests, f"test_compare_{name}", comparison_test(name))


if __name__ == "__main__":
    unittest.main()
