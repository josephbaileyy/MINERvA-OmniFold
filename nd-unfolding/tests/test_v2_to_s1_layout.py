"""Controls for v2_to_s1_layout.py on made-up numbers: every number is copied bit for bit, version 1's own reader takes the
result, and a swapped block, one changed value and every broken link between the files are refused. No real data are read."""
import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
import build_cresp  # noqa: E402
import s1_assemble as sa  # noqa: E402
import v2_to_s1_layout as c  # noqa: E402

DEFINITION = Path(__file__).resolve().parents[1] / "pv-ladder/readouts/h2_definition.json"


def sha(p) -> str:
    return hashlib.sha256(p if isinstance(p, bytes) else Path(p).read_bytes()).hexdigest()


def fake(text: str) -> str:
    return sha(text.encode())


class Source:
    """A made-up v2-s1-assembly/1, its readout and its inputs file. ``edit(arrays, meta, readout, inputs)`` changes them
    before they are written; the digests that tie them together are then made to fit, unless it sets ``stale``."""

    def __init__(self, d: Path, edit=None):
        self.d = d
        rng = np.random.default_rng(20261222)
        f = rng.uniform(1, 9, 16) * 1e-39

        def cov(size):
            x = rng.normal(size=(20, 16)) * size * f
            return x.T @ x / 20
        z = {"f": f}
        for i, b in enumerate(c.BLOCKS):
            z[c.key_of(b)] = cov(0.01 + 0.002 * i)
        a = rng.normal(size=(3, 16)) * 0.05
        frac = a.T @ a
        frac = (frac + frac.T) / 2
        z["C_e"] = sum(z[c.key_of(b)] for b in sorted(c.BLOCKS, key=c.key_of))
        z |= {"C_model_frac": frac, "C_model_abs": sa.model_abs(f, frac)}
        z["C_total"] = z["C_e"] + z["C_model_abs"]
        z |= {"cell_of_union": c.union_cell_map(sa.fine_map(DEFINITION)).astype(np.int32), "cell_divisor": np.ones(16),
              "X_stat": np.ones((60, 16)), "X_seed_means": np.ones((5, 16))}
        stems = ["data_b-_j-"] + [f"data_b{b}_j{100 + b}" for b in range(1, 61)]
        stems += [f"S1seed{s}_b{b}_j{100 + b}" for s in (45, 48, 51, 54) for b in range(1, 21)]
        stems += [f"S1_{b}_{i}" for b, n in sa.EXPECT.items() for i in range(n)]
        stems += [f"lat_{b}_{i}_b-_j-" for b in sa.LATERAL_BANDS for i in (0, 1)]
        inputs = {"schema": "v2-s1-inputs/1", "definition": "139", "mode": "assembly", "input_npz_sha256": fake("npz"),
                  "h2_definition": {"sha256": sha(DEFINITION)}, **{k: {"sha256": fake(k)} for k in ("x01", "flux_constraint", "cmodel")}}
        meta = {"schema": "v2-s1-assembly/1", "status": "PRELIMINARY", "definition": "139", "binning": "cells16", "cells": c.CELLS,
                "n_stat": 60, "seeds": {"stat_seed": 42, "others": [45, 48, 51, 54], "replicas": 20}, "normalization_fraction": 0.014,
                "blocks": sorted(c.key_of(b) for b in c.BLOCKS), "not_included": ["C_resp"], "flux_weights": {"sum": 100.0, "n_eff": 60.0},
                "members_sha256": {s: {"product": fake(s), "side": fake("side" + s)} for s in stems}, "code_sha256": {"a.py": fake("a")}}
        rel = c.summary_of(z)["relative_sigma"]
        rel["C_model_abs"] = rel.pop("C_model")
        readout = {"schema": "v2-s1-readout/1", "status": "PRELIMINARY", "relative_sigma": rel}
        self.stale = edit(z, meta, readout, inputs) if edit else None
        (d / "inputs.json").write_text(json.dumps(inputs))
        if self.stale != "inputs":
            meta["inputs_file_sha256"] = sha(d / "inputs.json")
        else:
            meta["inputs_file_sha256"] = fake("another inputs file")
        np.savez(d / "in.npz", **z, meta=np.array(json.dumps(meta)))
        readout |= {"assembly_sha256": fake("x") if self.stale == "readout" else sha(d / "in.npz"), "meta": meta}
        (d / "in.json").write_text(json.dumps(readout))
        self.z = z

    def argv(self, do, **over):
        a = {"assembly": self.d / "in.npz", "assembly-sha256": sha(self.d / "in.npz"), "readout": self.d / "in.json",
             "readout-sha256": sha(self.d / "in.json"), "inputs": self.d / "inputs.json", "definition-label": "139",
             "definition": DEFINITION, "out": self.d / "out.npz", **over}
        return [do, *(x for k, v in a.items() for x in (f"--{k}", str(v)))]

    def run(self, do="convert", **over):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            c.main(self.argv(do, **over))
        return json.loads(buf.getvalue())


class Convert(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="v2-to-s1-"))
        self.addCleanup(shutil.rmtree, self.t)

    def source(self, edit=None) -> Source:
        d = Path(tempfile.mkdtemp(dir=self.t))
        return Source(d, edit)

    def refused(self, text, edit=None, **over):
        s = self.source(edit)
        with self.assertRaises(SystemExit) as e:
            s.run(**over)
        self.assertIn(text, str(e.exception))
        self.assertFalse((s.d / "out.npz").exists() or (s.d / "out.json").exists())

    def rewrite(self, s: Source, change) -> None:
        """Change the converted file, and make its readout name it again: only the comparison with the source can see it."""
        with np.load(s.d / "out.npz") as z:
            a = {k: z[k] for k in z.files}
        change(a)
        np.savez_compressed(s.d / "out.npz", **a)
        r = json.loads((s.d / "out.json").read_text())
        meta = json.loads(str(a["meta"]))
        r |= {"assembly_sha256": sha(s.d / "out.npz"), "meta": meta, **c.summary_of(a)}
        (s.d / "out.json").write_text(json.dumps(r))

    def check_refuses(self, text, change):
        s = self.source()
        s.run()
        self.rewrite(s, change)
        with self.assertRaises(SystemExit) as e:
            s.run("check")
        self.assertIn(text, str(e.exception))

    def test_every_number_is_bit_identical(self):
        s = self.source()
        self.assertEqual(s.run()["arrays_identical"], 1 + 4 + 46)
        with np.load(s.d / "out.npz") as z:
            out = {k: z[k] for k in z.files}
        numbers = {k for k in s.z if k == "f" or k.startswith("C_")}
        self.assertEqual(len(numbers), 51)
        self.assertEqual(set(out), numbers | {"U", "meta"})
        for k in numbers:
            self.assertEqual((out[k].dtype, out[k].shape, out[k].tobytes()), (s.z[k].dtype, s.z[k].shape, s.z[k].tobytes()), k)
        self.assertTrue(s.run("check")["ok"])

    def test_a_swapped_block_is_refused(self):
        def swap(a, x="C_band_MaRES", y="C_band_AhtBY"):          # one group, so no group sum moves
            a[x], a[y] = a[y], a[x]
        self.check_refuses("C_band_AhtBY differs from the source", swap)
        self.check_refuses("C_lat_BeamAngleX differs", lambda a: swap(a, "C_lat_BeamAngleX", "C_stat"))

    def test_one_changed_value_is_refused(self):
        def last_bit(k, *at):
            def go(a):
                a[k] = a[k].copy()
                a[k][at] = np.nextafter(a[k][at], a[k].dtype.type(np.inf))
            return go
        self.check_refuses("C_band_Flux differs from the source", last_bit("C_band_Flux", 3, 7))
        self.check_refuses("f differs from the source", last_bit("f", 0))
        self.check_refuses("U is not the definition's", last_bit("U", 2, 100))

    def test_a_block_misfiled_in_the_source_is_refused(self):
        def swap(z, *_):
            z["C_stat"], z["C_seed"] = z["C_seed"], z["C_stat"]
        self.refused("the relative uncertainties are not the source readout's", swap)

    def test_version_1s_readers_take_it(self):
        s = self.source()
        s.run()
        U = sa.functional_matrix(sa.fine_map(DEFINITION))
        with mock.patch.object(build_cresp, "S1_ASSEMBLY_SHA256", sha(s.d / "out.npz")):
            got = build_cresp.load_s1(s.d / "out.npz", U)
        self.assertEqual(got["C_total"].tobytes(), s.z["C_total"].tobytes())
        r = json.loads((s.d / "out.json").read_text())
        self.assertEqual((r["schema"], r["meta"]["schema"], r["cells"]), ("s1-readout/1", "s1-assembly/1", c.CELLS))
        self.assertEqual(set(r["relative_sigma"]), {"stat", "interaction", "flux", "detector", "lateral", "normalization", "seed",
                                                    "C_e", "C_model", "C_total"})
        self.assertEqual(set(r), {"schema", "assembly_sha256", "meta", "cells", "relative_sigma", "median_relative_sigma", "trace_share", "eigen"})

    def test_the_digests_and_the_link_to_the_source(self):
        s = self.source()
        s.run()
        m = json.loads((s.d / "out.json").read_text())["meta"]
        i = m["inputs_sha256"]
        self.assertEqual(len(i), 1 + 175 + 10 + 5 * 20 + 5)        # version 1 records no replica above 20
        self.assertEqual((i["central"], i["S1_Flux_99.npz"], i["constraint"], i["definition"]),
                         (fake("data_b-_j-"), fake("S1_Flux_99"), fake("flux_constraint"), sa.DEFINITION_SHA256))
        self.assertIn("data_b20_j120.npz", i)
        self.assertNotIn("data_b21_j121.npz", i)
        f = m["converted_from"]
        self.assertEqual((f["npz_sha256"], f["readout_sha256"], f["inputs_file_sha256"]),
                         tuple(sha(s.d / n) for n in ("in.npz", "in.json", "inputs.json")))
        self.assertEqual((m["status"], m["definition"], m["stat_replicas"]), ("PRELIMINARY", "139", 60))

    def test_the_files_must_belong_together(self):
        self.refused("the assembly", **{"assembly-sha256": "0" * 64})
        self.refused("the readout", **{"readout-sha256": "0" * 64})
        self.refused("the readout is of another assembly", lambda *a: "readout")
        self.refused("the inputs file", lambda *a: "inputs")
        self.refused("definition '139', not '135'", **{"definition-label": "135"})

        def other(z, meta, r, inputs):
            inputs["definition"] = "135"
        self.refused("the inputs file is not this assembly's", other)

        def plumbing(z, meta, r, inputs):
            inputs["mode"] = "plumbing"
        self.refused("the inputs file is not this assembly's", plumbing)

        def h2(z, meta, r, inputs):
            inputs["h2_definition"]["sha256"] = fake("h2")
        self.refused("another H2 definition", h2)

    def test_the_form_is_exact(self):
        def meta(**k):
            return lambda z, m, r, i: m.update(k) and None
        self.refused("not a v2 assembly", meta(schema="s1-assembly/1"))
        self.refused("a projection has no version 1 layout", meta(cells=["a", "b"]))
        self.refused("the blocks are not version 1's", lambda z, m, r, i: m["blocks"].pop() and None)

        def array(k, v):
            return lambda z, *_: z.__setitem__(k, v(z.get(k)))
        self.refused("other arrays than FORMAT.md", array("C_extra", lambda _: np.eye(16)))
        self.refused("C_seed is not a finite", array("C_seed", lambda x: x * np.nan))
        self.refused("C_seed is not a finite", array("C_seed", lambda x: x.astype(np.float32)))
        self.refused("f is not 16 positive", array("f", lambda x: x * np.r_[0.0, np.ones(15)]))
        self.refused("the cells are not integrals", array("cell_divisor", lambda x: 2 * x))
        self.refused("cell map is not the definition's", array("cell_of_union", lambda x: np.roll(x, 1)))
        self.refused("C_total is not C_e + C_model_abs", array("C_total", lambda x: x * (1 + 1e-15)))

        def flux(z, m, r, i):
            m["members_sha256"]["S2_Flux_0"] = m["members_sha256"].pop("S1_Flux_0")
        self.refused("not named S1_Flux_0..99", flux)

    def test_the_sum_and_the_model_are_recomputed(self):
        def scaled(z, *_):
            z["C_e"] = z["C_e"] * (1 + 1e-9)
            z["C_total"] = z["C_e"] + z["C_model_abs"]
        self.refused("C_e is not the sum of the blocks", scaled)

        def model(z, *_):
            z["C_model_frac"] = z["C_model_frac"] * (1 + 1e-9)
        self.refused("C_model_abs is not C_model on this f", model)

    def test_nothing_is_overwritten(self):
        for name in ("out.npz", "out.json"):
            s = self.source()
            (s.d / name).write_text("mine")
            with self.assertRaises(SystemExit) as e:
                s.run()
            self.assertIn("exists", str(e.exception))
            self.assertEqual((s.d / name).read_text(), "mine")

    def test_both_files_or_neither(self):
        s = self.source()
        with mock.patch.object(c.os, "fsync", side_effect=[None, OSError("disk full")]), self.assertRaises(OSError):
            s.run()
        self.assertFalse((s.d / "out.npz").exists() or (s.d / "out.json").exists())


if __name__ == "__main__":
    unittest.main()
