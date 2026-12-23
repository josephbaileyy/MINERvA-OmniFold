#!/usr/bin/env python3
"""C3P and C4 development queues and selection, using the pinned C2 drivers."""
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
import re
from statistics import mean
import subprocess
import sys
import zlib
from pathlib import Path
from zipfile import BadZipFile

import numpy as np

from smooth_c4_row import LOSS_SCHEMA, loss_path

ND = Path(__file__).resolve().parent
DRIVERS = {
    "smooth_dev": "56ee13d0f3def649ef01cfee0453daaefde0d9421a7816f7ddd6657dc7c9258c",
    "smooth_select": "469cf9e969379f1acc5104594558fe7b39bd25589ab2f36b95b6e2e0a262b940",
}
C3P_GRID = (1e-2, 1e-3, 1e-4, 1e-5, 1e-6)
# (hidden layers, width, smoke position or None), by increasing parameter count.
C4_GRID = ((2, 32, None), (3, 32, 3), (2, 64, None),
           (3, 64, None), (2, 128, 2), (3, 128, 1))
C3P_FIXED = {"tol": 1e-10, "max_iter": 3000, "threads": 32}
C3P_REFUSAL = "L-BFGS-B stopped at max_iter"
C4_REFUSALS = ("Non-finite minibatch loss encountered during training.", "Non-finite evaluation logits encountered.")
C4_REFUSAL = "non-finite loss or evaluation logits"
C4_STATUS = "fit refused: non-finite"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def private_driver(name):
    path = ND / f"{name}.py"
    raw = path.read_bytes()
    if digest(raw) != DRIVERS[name]:
        raise ValueError(f"{path.name} differs from the pinned SHA-256")
    spec = importlib.util.spec_from_file_location(f"_smooth_rest_{name}", path)
    module = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


class Development:
    def __init__(self, candidate):
        if candidate not in ("C3P", "C4"):
            raise ValueError("smooth_rest takes C3P or C4")
        self.sd = sd = private_driver("smooth_dev")
        self.ss = ss = private_driver("smooth_select")
        ss.sd = sd
        sd.__doc__ = f"{candidate} development prep and queue."
        ss.__doc__ = f"{candidate} development setting selection."
        import smooth_candidate as sc

        self.candidate, self.sc = candidate, sc
        self.c4 = candidate == "C4"
        self.spec = sc._SPECS[candidate]
        self.program = "smooth_c4_row.py" if self.c4 else "smooth_candidate.py"
        self.fixed = self.spec.fixed if self.c4 else C3P_FIXED
        self.arrays = ("mean", "sd") if self.c4 else ("axis_knots", "pair_knots")
        sd.CANDIDATE = candidate
        sd.PREP_SCHEMA = "smooth-rest-prep/1"
        sd.CODE_FILES = (*sd.CODE_FILES[:-1], f"2d-unfolding/{self.spec.module}")
        if self.c4:
            self.settings = {f"h{h}_w{w}": {"n_hidden": h, "width": w} for h, w, _ in C4_GRID}
            smoke = [f"h{h}_w{w}" for h, w, _ in sorted(
                (row for row in C4_GRID if row[2] is not None), key=lambda row: row[2])]
        else:
            self.settings = {f"c{c:g}": {"c": c} for c in C3P_GRID}
            smoke = list(self.settings)
        sd.NAMES = sd.ORDER = tuple(self.settings)
        sd.SMOKE_CELLS = (*smoke, "B0")
        sd.THREADS = self.fixed["threads"]
        self.configs = {self.config_name(nm): values for nm, values in self.settings.items()}
        sd.manifests = self.manifests
        sd.load_prep = self.load_prep
        sd.build_queue = self.build_queue
        sd.run_row = self.run_row
        sd.MAX_ITER_REFUSAL = C4_REFUSAL if self.c4 else C3P_REFUSAL
        if self.c4:
            sd.said_max_iter = self.said_nonfinite
            sd.k1_products_check = self.c4_products_check
            ss.do_k1 = self.c4_do_k1
            ss.k23 = self.c4_k23
            ss.NOTES = ("The training loss per epoch is a readout. It decides nothing.", ss.NOTES[1])
        self.base_check = ss.check_product
        ss.check_product = self.check_product
        ss.selection = self.selection
        self.frozen = ss.frozen
        ss.frozen = self.with_tools

    def config_name(self, nm):
        return f"{self.candidate.lower()}_{nm}.json"

    def with_tools(self):
        fz = self.frozen()
        fz["tools"]["smooth_rest.py"] = self.sd.sha256_path(__file__)
        if self.c4:
            fz["tools"]["smooth_c4_row.py"] = self.sd.sha256_path(ND / self.program)
        return fz

    def prep_fixed(self):
        return self.fixed if self.c4 else {**self.fixed, "n_rows": self.sc.N_ROWS}

    def manifests(self, npz, bkg, npz_sha, bkg_sha, sigma_spec, names_spec, out):
        sd, sc = self.sd, self.sc
        for path, want in ((npz, npz_sha), (bkg, bkg_sha)):
            if sd.sha256_path(path) != want:
                raise sd.DevRefusal(f"{path} does not hash to {want}")
        sigma = sd.sigma_source(sigma_spec, names_spec)
        if out.exists() and (not out.is_dir() or any(out.iterdir())):
            raise sd.DevRefusal(f"{out} exists and is not an empty directory")
        import s5n_pseudo

        def members(path, names):
            with np.load(path, allow_pickle=False) as archive:
                try:
                    return [archive[key] for key in names]
                except (KeyError, ValueError) as exc:
                    raise sd.DevRefusal(f"{path}: {exc}") from exc

        n_axes, = members(npz, ("nedges",))
        if n_axes.shape != () or n_axes.dtype.kind not in "iu" or n_axes != sd.N_AXES:
            raise sd.DevRefusal(f"{npz}: nedges is not {sd.N_AXES}")
        edges = [np.asarray(e, float) for e in members(npz, [f"edges_{i}" for i in range(sd.N_AXES)])]
        if not all(e.ndim == 1 and len(e) > 1 and np.all(np.diff(e) > 0) for e in edges):
            raise sd.DevRefusal(f"{npz}: an axis has edges that do not rise")
        reco, w, meta = members(bkg, ("bkg_reco", "bkg_w", "meta"))
        try:
            dumped_against = json.loads(str(meta))["npz_sha256"]
        except (ValueError, KeyError, TypeError) as exc:
            raise sd.DevRefusal(f"{bkg} meta has no npz_sha256") from exc
        if dumped_against != npz_sha:
            raise sd.DevRefusal(f"{bkg} was dumped against npz {dumped_against}, not {npz_sha}")
        if "\n" in getattr(sc, "N_ROWS_SOURCE", "\n"):
            raise sd.DevRefusal("smooth_candidate predates M1 v3.3 (multi-line N_ROWS_SOURCE); no manifest is built")
        window = s5n_pseudo.fid_mask(reco, edges)
        feat, n_rows = sc.template_rows({"tmpl": reco[window], "tmpl_w": np.asarray(w, float)[window]})
        if n_rows != sc.N_ROWS:
            raise sd.DevRefusal(f"n_rows {n_rows} is not M1's pinned N_ROWS {sc.N_ROWS}")
        template = np.ascontiguousarray(feat, dtype=np.float64)
        try:
            docs = {fname: (sc.build_c4_manifest(template, **setting) if self.c4 else
                            sc.build_c3p_manifest(template, n_rows, **setting, **self.fixed))
                    for fname, setting in self.configs.items()}
        except sc.SmoothRefusal as exc:
            raise sd.DevRefusal(f"{self.candidate} manifest: {exc}") from exc
        sd.fresh_dir(out)
        files = {}
        for fname, doc in docs.items():
            sc.write_manifest(doc, out / fname)
            files[fname] = sd.sha256_path(out / fname)
        prep = {"schema": sd.PREP_SCHEMA, "candidate": self.candidate, "npz_sha256": npz_sha, "bkg_sha256": bkg_sha,
                "template_rows": int(template.shape[0]), "template_sha256": digest(template.tobytes()), **self.prep_fixed(),
                "manifests": files, "sigma_source": sigma, "b0_k1_reuse": sd.B0_REUSE}
        (out / "prep.json").write_bytes(sd.dump(prep))
        return prep

    def load_prep(self, spec):
        sd, sc = self.sd, self.sc
        path, sha, raw = sd.pinned(spec)
        prep = sd.parsed(path, raw)
        want = {"schema": sd.PREP_SCHEMA, "candidate": self.candidate, **self.prep_fixed()}
        keys = {"npz_sha256", "bkg_sha256", "template_rows", "template_sha256", "manifests", "sigma_source", "b0_k1_reuse"}
        if not isinstance(prep, dict) or set(prep) != keys | want.keys() or any(
                sd.dump(prep[k]) != sd.dump(v) for k, v in want.items()):
            raise sd.DevRefusal(f"{path} is not a pinned {self.candidate} {sd.PREP_SCHEMA} record")
        files = prep["manifests"]
        if not isinstance(files, dict) or set(files) != self.configs.keys():
            raise sd.DevRefusal("prep.json must list exactly the grid manifests")
        for key in ("npz_sha256", "bkg_sha256", "template_sha256"):
            if not isinstance(prep[key], str) or re.fullmatch(r"[0-9a-f]{64}", prep[key]) is None:
                raise sd.DevRefusal(f"prep.json {key} is not a sha256")
        if (type(prep["template_rows"]) is not int or prep["template_rows"] < 1
                or prep["b0_k1_reuse"] != sd.B0_REUSE):
            raise sd.DevRefusal("prep.json has an invalid template row count or B0 reuse rule")
        stats = set()
        for fname, setting in self.configs.items():
            try:
                doc = sc.load_manifest(path.parent / fname, files[fname])
            except sc.SmoothRefusal as exc:
                raise sd.DevRefusal(f"manifest {fname}: {exc}") from exc
            fields = {"schema": self.spec.schema, "module": self.spec.module, **self.prep_fixed(), **setting}
            if not self.c4:
                fields["n_rows_source"] = sc.N_ROWS_SOURCE
            array_fields = {k for name in self.arrays for k in (name, f"{name}_sha256")}
            if set(doc) != fields.keys() | array_fields or any(sd.dump(doc[k]) != sd.dump(v) for k, v in fields.items()):
                raise sd.DevRefusal(f"manifest {fname} differs from its name or pinned settings")
            stats.add(tuple(doc[f"{name}_sha256"] for name in self.arrays))
        if len(stats) != 1:
            raise sd.DevRefusal("the manifests do not share one template")
        return path, sha, prep

    def build_queue(self, prep_path, prep_sha, prep, npz, bkg, root, account,
                    after_sha=None, table=None, repo=None, config_dir=None):
        sd = self.sd

        def head(nm):
            fname = self.config_name(nm)
            config = Path(config_dir or prep_path.parent) / fname
            return [self.program, "--candidate", self.candidate, "--config", f"{config}:{prep['manifests'][fname]}"]

        rows = []
        b0 = ("B0", ["s5e_candidate.py", "--candidate", "B0"])
        if table is None:
            for nm, h in [(nm, head(nm)) for nm in sd.NAMES] + [b0]:
                rows += sd.rows_for(nm, "k1", sd.K1, npz, bkg, prep, root, h)
        else:
            cells = [(nm, head(nm)) for nm in sd.NAMES if nm in table["pass"]]
            if table["b0_reference"] == "rerun":
                cells.append(b0)
            for nm, h in cells:
                k2 = (*sd.K2[:2], f"{repo}/{sd.EAVAIL_RATIO}", sd.K2[3])
                rows += sd.rows_for(nm, "k2", k2, npz, bkg, prep, root, h)
                rows += sd.rows_for(nm, "k3", sd.K3, npz, bkg, prep, root, h)
        if len({r[0] for r in rows}) != len(rows) or len({sd.row_product(r) for r in rows}) != len(rows):
            raise sd.DevRefusal("queue row ids or outputs are not unique")
        smoke = [] if table is not None else [next(r for r in rows if r[0].startswith(f"{nm}_k1_")) for nm in sd.SMOKE_CELLS]
        meta = {"schema": sd.QUEUE_SCHEMA, "account": account, "rows": len(rows), "smoke_rows": len(smoke),
                "prep_sha256": prep_sha, "after_k1_sha256": after_sha, "stage": "K1" if table is None else "K2K3",
                "threads_env": {v: str(sd.THREADS) for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
                "b0_k1_reuse": prep["b0_k1_reuse"] if table is None else None,
                "k1_products_sha256sums": None if table is None else table["k1_products_sha256sums"],
                "eavail_ratio": None if table is None else {
                    "path": f"{repo}/{sd.EAVAIL_RATIO}", "sha256": sd.EAVAIL_SHA256,
                    "row_check": "at readout, each K2 product's meta eavail_ratio_sha256 must equal sha256"}}

        def tsv(items):
            return "".join("\t".join(row) + "\n" for row in items).encode()

        files = {"queue.json": sd.dump(meta), "queue.tsv": tsv(rows), "smoke.tsv": tsv(smoke)}
        files["SHA256SUMS"] = "".join(f"{digest(raw)}  {name}\n" for name, raw in files.items()).encode()
        return files

    def selection(self, q, table, chosen, stage, record, doc):
        sd = self.sd
        config = None if chosen is None else self.config_name(chosen)
        return {"schema": self.ss.SCHEMA, "candidate": self.candidate, "verdict": "STOP" if chosen is None else "SELECTED",
                "decided_at": stage, "selected": chosen, "config": config,
                "config_sha256": config and q["prep"]["manifests"][config], "prep_sha256": q["prep_sha"],
                "account": q["account"], "k1_products_sha256sums": record["k1_products_sha256sums"],
                "table_sha256": digest(sd.dump(doc)), "eligible": [nm for nm in sd.ORDER if table[nm].get("eligible")]}

    def check_product(self, raw, row, prep, code, n_cells):
        sd, ss, sc = self.sd, self.ss, self.sc
        if row[2] == "s5e_candidate.py":
            # The frozen B0 check removes these two smooth-only digests.
            base = {k: v for k, v in code.items() if k != self.spec.module}
            return self.base_check(raw, row, prep, base, n_cells)

        args = dict(zip(row[row.index("--") + 1::2], row[row.index("--") + 2::2]))
        seed = int(args["--pseudo-seed"])
        want = {"schema": "s5n-unfold/1", "bkg_mode": "negweight-refined", "config": "deterministic",
                "threads": sd.THREADS, "iters": 5, "estimator_seed": int(args.get("--estimator-seed", 42)),
                "input_npz_sha256": prep["npz_sha256"], "bkg_dump_sha256": prep["bkg_sha256"],
                "truth": args["--truth"], "amplitude": float(args["--amplitude"]),
                "eavail_ratio_sha256": sd.EAVAIL_SHA256 if "--eavail-ratio" in args else None,
                "no_background": False, "prior_matches_truth": False,
                "permute_seed": int(args["--permute-seed"]) if "--permute-seed" in args else None,
                "pseudo_seed": seed, "split_key": ss.s5c_pseudo.split_key_for(seed), "data": None,
                "bootstrap_seed": int(args["--bootstrap-seeds"].split(":")[0]) if "--bootstrap-seeds" in args else None}
        config, _, cfg_sha = row[row.index("--config") + 1].rpartition(":")
        fname = Path(config).name
        if (row[2] != self.program or row[4] != self.candidate or fname not in self.configs
                or prep["manifests"].get(fname) != cfg_sha):
            raise sd.DevRefusal(f"{row[0]}: row names another candidate or configuration")
        want_code = {**code, "candidate": self.candidate, "candidate_refine_override": {}, "config_sha256": cfg_sha}
        params = {**self.configs[fname], **self.fixed}
        identity = {"candidate": self.candidate, "module": self.spec.module, "module_sha256": code[self.spec.module],
                    "config_sha256": cfg_sha, "threads": sd.THREADS, "n_rows_pinned": sc.N_ROWS}
        if self.c4:
            identity.update(seed=self.fixed["seed"], torch_num_threads=sd.THREADS)
        else:
            params["lam"] = params["c"] * sc.N_ROWS
            identity.update(lam=params["lam"], overlap_k=2048, overlap_seed=20261221)
        try:
            with np.load(io.BytesIO(raw), allow_pickle=False) as z:
                meta, xsec, xtrue, shape = json.loads(str(z["meta"])), z["xsec_flat"], z["xtrue_flat"], z["shape"]
            ref = meta["refinement"]
            bad = [k for k, v in want.items() if meta.get(k) != v or type(meta.get(k)) is not type(v)]
            bad += ["code_sha256"] if meta["code_sha256"] != want_code else []
            bad += ["shape"] if not (xsec.shape == xtrue.shape == (n_cells,) and shape.dtype.kind == "i" and int(shape.prod()) == n_cells) else []
            bad += ["number type"] if not xsec.dtype == xtrue.dtype == np.float64 else []
            bad += ["refinement"] if ref["ran"] is not True or not isinstance(meta["experiment"], dict) else []
            ev = ref["identity"]
            bad += [f"identity {k}" for k, v in identity.items() if ev.get(k) != v or type(ev.get(k)) is not type(v)]
            bad += ["classifier_params"] if sd.dump(ref["classifier_params"]) != sd.dump(params) else []
            if self.c4:
                bad += ["overlap fields"] if any(k.startswith("overlap_") for k in ev) else []
            else:
                bad += ["overlap_path"] if ev.get("overlap_path") not in ("full", "subsample") else []
        except (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError, RecursionError,
                NotImplementedError, BadZipFile, zlib.error) as exc:
            raise sd.DevRefusal(f"{row[0]}: this row's file is not a readable product") from exc
        if bad:
            raise sd.DevRefusal(f"{row[0]}: the product differs from its row in {', '.join(bad)}")
        ss.finite(row[0], xsec, xtrue)
        return {**meta, "xtrue_sha256": digest(xtrue.tobytes()), "xsec_sha256": digest(xsec.tobytes())}

    def said_nonfinite(self, log):
        last = next((line for line in reversed(log.splitlines()) if line.strip()), "")
        return any(re.fullmatch(rf"(?:(?:__main__|smooth_candidate)\.)?SmoothRefusal: {re.escape(message)}\s*", last)
                   for message in C4_REFUSALS)

    def refusal_code(self):
        code = self.sd.code_sha256()
        if self.c4:
            code[self.program] = self.sd.sha256_path(self.sd._ND / self.program)
        return code

    def run_row(self, queue_spec, row_id):
        sd = self.sd
        path, queue_sha, raw = sd.pinned(queue_spec)
        job = os.environ.get("SLURM_JOB_ID", "")
        if re.fullmatch(r"[0-9]+", job) is None:
            raise sd.DevRefusal("run-row runs only in a Slurm job")
        if path.name != "queue.tsv":
            raise sd.DevRefusal("run-row takes queue.tsv, also for the smoke's rows")
        rows = [r for r in (line.split("\t") for line in raw.decode().splitlines()) if r[0] == row_id]
        if len(rows) != 1 or len(rows[0]) < 6 or rows[0][2] not in (self.program, "s5e_candidate.py"):
            raise sd.DevRefusal(f"{row_id!r} is not one runnable row of the queue")
        row = rows[0]
        smooth = row[2] == self.program
        if not sd.pseudo_only(row):
            raise sd.DevRefusal(f"{row_id} has an option that no development row has; observed data is refused")
        if (smooth and (row[3:6] != ["--candidate", self.candidate, "--config"] or row[7:8] != ["--"])
                or not smooth and row[3:6] != ["--candidate", "B0", "--"]):
            raise sd.DevRefusal(f"{row_id} names another candidate or has a bad row header")
        product = Path(sd.row_product(row))
        record = Path(f"{product}.refused.json")
        loss = loss_path(product)
        if product.exists() or record.exists() or self.c4 and loss.exists():
            raise sd.DevRefusal(f"{row_id} already has a result; a row runs once")
        code = self.refusal_code()
        logs = []
        with subprocess.Popen([sys.executable, str(sd._ND / row[2]), *row[3:]], stderr=subprocess.PIPE) as child:
            for line in child.stderr:
                sys.stderr.buffer.write(line)
                sys.stderr.buffer.flush()
                logs.append(line)
        rc, log = child.returncode, b"".join(logs).decode("utf-8", "replace")
        if self.c4:
            if smooth:
                if product.exists() != loss.exists() or rc == 0 and not product.exists():
                    raise sd.DevRefusal(f"{row_id} needs a C4 product and its loss file together")
                if loss.exists():
                    self.check_loss(sd.read(loss), row, sd.sha256_path(product), code)
            elif loss.exists():
                raise sd.DevRefusal(f"{row_id} is a B0 row with a loss file")
        if (rc == 1 and sd.said_max_iter(log) and smooth and "--bootstrap-seeds" not in row
                and not product.exists() and self.refusal_code() == code):
            record.parent.mkdir(parents=True, exist_ok=True)
            part = Path(f"{record}.{job}-{os.getpid()}.part")
            part.write_bytes(sd.dump({**sd.refused_record(row, queue_sha, code), "slurm_job": job, "stderr": log}))
            part.rename(record)
        return rc if rc >= 0 else 128 - rc

    def check_loss(self, raw, row, product_sha, code):
        sd = self.sd
        doc = sd.parsed(loss_path(sd.row_product(row)), raw)
        expected = {"schema": LOSS_SCHEMA, "product_sha256": product_sha,
                    "config_sha256": row[row.index("--config") + 1].rpartition(":")[2],
                    "code_sha256": {k: code[k] for k in (self.spec.module, self.program)}}
        keys = {"rows_per_epoch", "minibatches_per_epoch", "epoch_loss"}
        if not isinstance(doc, dict) or set(doc) != expected.keys() | keys or any(doc[k] != v for k, v in expected.items()):
            raise sd.DevRefusal(f"{row[0]}: loss file does not name this product, configuration and code")
        n, count, values = (doc[k] for k in ("rows_per_epoch", "minibatches_per_epoch", "epoch_loss"))
        batch = self.fixed["batch_size"]
        if type(n) is not int or n < 1 or type(count) is not int or count != (n + batch - 1) // batch:
            raise sd.DevRefusal(f"{row[0]}: loss file has invalid row or minibatch counts")
        try:
            valid = (isinstance(values, list) and len(values) == self.fixed["epochs"]
                     and all(type(v) in (int, float) and math.isfinite(v) for v in values))
        except OverflowError:
            valid = False
        if not valid:
            raise sd.DevRefusal(f"{row[0]}: loss file does not have one finite value per epoch")
        return doc

    def c4_products_check(self, products, want_sha, tsv, root, stage="K1", *, readout=None, full=False):
        """Verify every listed byte. K1 records bind the list with the loss entries removed."""
        sd = self.sd
        sums = sd.read(products / "SHA256SUMS")
        listed, decision_lines = {}, []
        for line in sums.splitlines(keepends=True):
            digest_text, sep, rel = line.decode("utf-8", "replace").rstrip("\r\n").partition("  ")
            if not sep or len(digest_text) != 64 or rel in listed or rel.startswith("/") or ".." in Path(rel).parts:
                raise sd.DevRefusal(f"the {stage} products' SHA256SUMS has a bad line: {line!r}")
            listed[rel] = digest_text
            if not rel.endswith(".loss.json"):
                decision_lines.append(line)
        decision_sha = digest(b"".join(decision_lines))
        if digest(sums) != want_sha and (full or stage != "K1" or decision_sha != want_sha):
            raise sd.DevRefusal(f"the {stage} products' SHA256SUMS does not hash to {want_sha}")
        if readout is not None:
            readout["sha256"] = decision_sha

        rows = self.ss.rows_of({"queue.tsv": tsv})
        outs = [sd.row_product(row) for row in rows]
        if not all(out.startswith(f"{root}/") for out in outs):
            raise sd.DevRefusal(f"a {stage} output lies outside the root")
        if len(set(outs)) != len(outs):
            raise sd.DevRefusal(f"two {stage} rows name one output")
        files, refused, used = {}, {}, set()
        code = self.refusal_code()

        def take(rel):
            raw = sd.read(products / rel)
            if digest(raw) != listed[rel]:
                raise sd.DevRefusal(f"{stage} product {rel} does not hash as its SHA256SUMS says")
            used.add(rel)
            return raw

        for row, out in zip(rows, outs):
            rid = row[0]
            rel = out[len(root) + 1:]
            record, loss = f"{rel}.refused.json", f"{rel}.loss.json"
            smooth = row[2] == self.program
            if (rel in listed) == (record in listed):
                raise sd.DevRefusal(f"the {stage} products' SHA256SUMS must list one result for {rel}")
            if (loss in listed) != (smooth and rel in listed) or (products / loss).exists() != (loss in listed):
                raise sd.DevRefusal(f"{stage} row {rid} has a missing or unexpected loss file")
            if rel in listed:
                if (products / record).exists():
                    raise sd.DevRefusal(f"{stage} row {rid} has a product and a refusal")
                files[rid] = take(rel)
                if smooth:
                    doc = self.check_loss(take(loss), row, listed[rel], code)
                    if readout is not None:
                        readout[rid] = doc
            else:
                if (products / rel).exists():
                    raise sd.DevRefusal(f"{stage} row {rid} has a product and a refusal")
                doc = sd.parsed(products / record, take(record))
                job, log = (doc.pop("slurm_job", 0), doc.pop("stderr", 0)) if isinstance(doc, dict) else (0, 0)
                if (not smooth or "--bootstrap-seeds" in row or not isinstance(log, str) or not sd.said_max_iter(log)
                        or not isinstance(job, str) or re.fullmatch(r"[0-9]+", job) is None
                        or sd.dump(doc) != sd.dump(sd.refused_record(row, digest(tsv), code))):
                    raise sd.DevRefusal(f"{record} is not this row's record of a non-finite refusal from a Slurm job")
                refused[rid] = {"sha256": listed[record], "slurm_job": job}
        if used != set(listed):
            raise sd.DevRefusal(f"the {stage} products' SHA256SUMS has unexpected entries")
        return files, refused

    def c4_do_k1(self, q, products, sums, fz, *, full=True):
        sd, ss = self.sd, self.ss
        queue = q["build"](q["account"])
        rows = ss.rows_of(queue)
        readout = {}
        files, refused = sd.k1_products_check(products, sums, queue["queue.tsv"], q["root"], readout=readout, full=full)
        metas = ss.checked(files, rows, q["prep"], fz)
        for rid in readout.keys() & metas.keys():
            if readout[rid]["rows_per_epoch"] != metas[rid]["refinement"]["identity"].get("n_rows_fit"):
                raise sd.DevRefusal(f"{rid}: loss file and product differ in their number of rows")
        table = {}
        for cell in (*sd.NAMES, "B0"):
            prefix = f"{cell}_k1_"
            lost = sorted(r for r in refused if r.startswith(prefix))
            entry = {"K1": C4_STATUS if lost else None, "refused_rows": lost}
            if not lost:
                pt = ss.point(f"{cell} K1", ss.cell_files(cell, "k1", rows, files), fz, fz["sigma"])
                crit = ss.ac.c3(pt, fz["crit"]["C3"])
                entry.update(K1="pass" if crit["pass"] else "fail", K1_criterion=crit, K1_summary=pt["summary"],
                             K1_per_functional=pt["per_functional"])
            if cell != "B0":
                entry["overlap_paths"] = "not applicable"
                losses = [readout[r[0]]["epoch_loss"] for r in rows if r[0].startswith(prefix) and r[0] in files]
                entry["loss_per_epoch"] = ({"mean": [mean(epoch) for epoch in zip(*losses)],
                                            "smallest": np.min(losses, axis=0).tolist(),
                                            "largest": np.max(losses, axis=0).tolist()} if losses else None)
            table[cell] = entry
        old = ss.b0_is_the_old_one(table["B0"]["K1_summary"], fz["b0"])
        record = {"account": q["account"], "b0_reference": "committed" if old else "rerun",
                  "k1_products_sha256sums": readout["sha256"], "k1_sha256sums": digest(queue["SHA256SUMS"]),
                  "prep_sha256": q["prep_sha"], "refused": refused, "pass": [nm for nm in sd.NAMES if table[nm]["K1"] == "pass"]}
        return table, record

    def c4_k23(self, q, a, fz):
        sd, ss = self.sd, self.ss
        sd.eavail_check()
        sha, record = sd.k1_pass_list(a.k1_pass, q["prep_sha"], q["build"], a.products, q["root"])
        table, again = ss.do_k1(q, a.products, record["k1_products_sha256sums"], fz, full=False)
        if again != record:
            raise sd.DevRefusal("the K1 pass record is not what these K1 products give")
        queue = q["build"](record["account"], sha, record)
        rows = ss.rows_of(queue)
        files, refused = sd.k1_products_check(a.k23_products, a.k23_sums, queue["queue.tsv"], q["root"], "K2/K3")
        ss.checked(files, rows, q["prep"], fz)
        tol = fz["crit"]["departure_not_worse_relative"]
        ref = {"k2": fz["b0"]["B0_reference_s5n"]["eavail"], "k3": fz["b0"]["B0_reference_s5n"]["q3"]}
        if record["b0_reference"] == "rerun":
            ref = {k: ss.point(f"B0 {k}", ss.cell_files("B0", k, rows, files), fz, fz["sigma"])["summary"] for k in ref}
        ref = {k: {n: v[n] for n in ("n", "ew_median_abs_pct", "ew_max_abs_pct")} for k, v in ref.items()}
        table["B0"].update(reference=record["b0_reference"], K2_reference=ref["k2"], K3_reference=ref["k3"])
        for cell in sd.NAMES:
            entry = table[cell]
            entry["eligible"] = cell in record["pass"]
            for k in ("k2", "k3"):
                K = k.upper()
                lost = sorted(r for r in refused if r.startswith(f"{cell}_{k}_"))
                if cell not in record["pass"]:
                    entry[K] = "not run: K1 did not pass"
                elif lost:
                    entry[K], entry["refused_rows"], entry["eligible"] = C4_STATUS, entry["refused_rows"] + lost, False
                else:
                    pt = ss.point(f"{cell} {K}", ss.cell_files(cell, k, rows, files), fz, fz["sigma"])
                    ok = ss.not_worse(pt["summary"], ref[k], tol)
                    entry.update({K: "pass" if ok else "fail", f"{K}_summary": pt["summary"], f"{K}_per_functional": pt["per_functional"]})
                    entry["eligible"] &= ok
        chosen = next((nm for nm in sd.ORDER if table[nm]["eligible"]), None)
        doc = {**ss.table_doc("K2K3", table, record, fz), "k23_record": {
            "products_sha256sums": a.k23_sums, "sha256sums": digest(queue["SHA256SUMS"]), "refused": refused}}
        return {"table.json": doc, "selection.json": ss.selection(q, table, chosen, "K2K3", record, doc)}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True, choices=("C3P", "C4"))
    parser.add_argument("command", choices=("dev", "select"))
    args = parser.parse_args(argv[:3])
    try:
        dev = Development(args.candidate)
    except (OSError, ValueError) as exc:
        print(f"smooth_rest: refusing: {exc}", file=sys.stderr)
        return 2
    driver = dev.sd if args.command == "dev" else dev.ss
    return driver.main(argv[3:])


if __name__ == "__main__":
    sys.exit(main())
