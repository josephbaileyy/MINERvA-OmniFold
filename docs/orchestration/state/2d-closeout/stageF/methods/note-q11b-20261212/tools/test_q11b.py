#!/usr/bin/env python3
"""Offline Q11b checks. All rendered data and driver inputs are synthetic."""

import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import numpy as np

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[7]
RELEASE = "publication/release/figs/make_figs.py"
MEASURE = TOOLS.parents[1] / "note-fig910-20261211/tools/measure_fig_text.py"
BASELINE = "f67ff013"

# Keep Matplotlib's offline font cache in the worktree and clean it up on exit.
mpl_config = tempfile.TemporaryDirectory(dir=TOOLS)
os.environ["MPLCONFIGDIR"] = mpl_config.name

import check_q11b
import redraw

spec = importlib.util.spec_from_file_location("make_figs", ROOT / RELEASE)
make_figs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_figs)

from matplotlib.collections import QuadMesh
from matplotlib.figure import Figure
from matplotlib.mathtext import MathTextParser


class LegacyRedraw(unittest.TestCase):
    def test_projection_math_and_offset_at_final_scale(self):
        make_figs.style()
        fig, (top, bottom) = make_figs.plt.subplots(2, 1, figsize=(3.18, 2.9), sharex=True,
                                                  gridspec_kw={"height_ratios": (3, 1)})
        self.addCleanup(make_figs.plt.close, fig)
        line, = top.plot([0.0, 1.0], [1e-38, 2e-38])
        top.ticklabel_format(axis="y", style="sci", scilimits=(0, 0), useMathText=True)
        top.set_ylabel(r"$d\sigma/dp_T$ (cm$^2$/(GeV/$c$)/nucleon)")
        bottom.set_ylabel("This work /\nMINERvA")
        bottom.set_xlabel(r"$p_T$ (GeV/$c$)")
        before = line.get_xydata().tobytes()
        redraw.resize(fig, 3.43, [(top, "(a)")], 17)
        renderer = fig.canvas.get_renderer()
        self.assertEqual(before, line.get_xydata().tobytes())
        self.assertFalse(top.yaxis.label.get_window_extent(renderer).overlaps(
            bottom.yaxis.label.get_window_extent(renderer)))
        letter, = top.texts
        self.assertGreater(letter.get_window_extent(renderer).y0,
                           top.yaxis.offsetText.get_window_extent(renderer).y1)
        scale = 3.43 / fig.get_tightbbox(renderer).padded(redraw.PAD_IN).width
        for artist in (top.yaxis.label, top.yaxis.offsetText, bottom.xaxis.label):
            self.assertGreaterEqual(check_q11b.cap_height(
                artist.get_fontsize() * .7, scale, .683), 2)


class JointFigures(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=TOOLS)
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        ee = np.array([0, .1, .2, .5, 1, 2, 3, 100])
        we = np.array([0, 1.1, 1.3, 1.5, 2, 3, 100])
        shape = (len(ee) - 1, len(we) - 1)
        area = np.outer(np.diff(ee), np.diff(we))
        prior = 12e-40 / area
        delta = np.linspace(-5.0, 6.0, num=prior.size).reshape(shape)
        delta[-1, -1] = -.001
        data = prior + delta * 1e-40 / area
        prior[1, 0] = 0.0
        data[0, 1] = np.nan
        self.npz = self.out / "synthetic.npz"
        np.savez(self.npz, eavail_edges=ee, W_edges=we, hData2D=data, hGenCV2D=prior)
        make_figs.style()

    def test_wide_keeps_every_mesh_and_cell_string(self):
        figures = []
        savefig = Figure.savefig

        def capture(fig, path, **kwargs):
            savefig(fig, path, **kwargs)
            figures.append(fig)

        with patch.object(Figure, "savefig", capture):
            with np.load(self.npz, allow_pickle=False) as z:
                make_figs.fig2(z, self.out)
            make_figs.main(["--npz", str(self.npz), "--outdir", str(self.out), "--fig2-wide"])

        for old, new in zip(figures[0].axes, figures[1].axes, strict=True):
            old_meshes = [c for c in old.collections if isinstance(c, QuadMesh)]
            new_meshes = [c for c in new.collections if isinstance(c, QuadMesh)]
            self.assertEqual(len(old_meshes), 1)
            self.assertEqual(len(new_meshes), 1)
            x, y = old_meshes[0].get_array(), new_meshes[0].get_array()
            for a, b in ((x.data, y.data), (np.ma.getmaskarray(x), np.ma.getmaskarray(y)),
                         (old_meshes[0].get_coordinates(), new_meshes[0].get_coordinates())):
                self.assertEqual((a.dtype, a.shape, a.tobytes()), (b.dtype, b.shape, b.tobytes()))
            self.assertEqual([t.get_text() for t in old.texts],
                             [t.get_text() for t in new.texts if t.get_text() not in ("(a)", "(b)")])

        wide = figures[1]
        self.assertEqual(len(wide.axes), 4)
        self.assertEqual(wide.get_size_inches()[0], 7)
        cells = [t for ax in wide.axes[:2] for t in ax.texts if t.get_text() not in ("(a)", "(b)")]
        self.assertTrue(any("−" in t.get_text() for t in cells))
        self.assertTrue(all("-" not in t.get_text() and t.get_text() != "−0.0" for t in cells))
        with make_figs.plt.rc_context({"mathtext.fontset": "cm"}):
            wide.canvas.draw()
        renderer = wide.canvas.get_renderer()
        for i, tag in enumerate(("(a)", "(b)")):
            ax = wide.axes[i]
            letter, = [t for t in ax.texts if t.get_text() == tag]
            bb = letter.get_window_extent(renderer)
            self.assertEqual(letter.get_fontsize(), 9)
            self.assertGreater(bb.y0, ax.bbox.y1)
            self.assertTrue(all(not bb.overlaps(other.bbox) for other in wide.axes))
        for ax in wide.axes:
            for artist in (ax.xaxis.label, ax.yaxis.label):
                if artist.get_text():
                    box = artist.get_window_extent(renderer)
                    self.assertTrue(wide.bbox.contains(box.x0, box.y0), artist.get_text())
                    self.assertTrue(wide.bbox.contains(box.x1, box.y1), artist.get_text())

    def test_stacked_pdf_matches_release_baseline_byte_for_byte(self):
        source = subprocess.check_output(["git", "show", f"{BASELINE}:{RELEASE}"], cwd=ROOT)
        original = types.ModuleType("original_make_figs")
        exec(compile(source, RELEASE, "exec"), vars(original))
        original_dir = self.out / "baseline"
        original_dir.mkdir()
        with np.load(self.npz, allow_pickle=False) as z:
            original.fig2(z, original_dir)
            make_figs.fig2(z, self.out)
        name = "fig2_joint_localization.pdf"
        self.assertEqual((original_dir / name).read_bytes(), (self.out / name).read_bytes())

    def test_capture_comparison_accepts_both_joint_layouts(self):
        # Replay just the joint renderer against the fixture, through the driver's capture hook.
        recipe = self.out / "synthetic_joint.py"
        recipe.write_text(
            "import runpy, sys\n"
            "import numpy as np\n"
            "from pathlib import Path\n"
            "module, layout, npz, out = sys.argv[1:]\n"
            "figs = runpy.run_path(module)\n"
            "figs['style']()\n"
            "with np.load(npz, allow_pickle=False) as z:\n"
            "    figs[layout](z, Path(out))\n"
        )
        stems = []
        for layout, name in (("fig2", "fig2_joint_localization.pdf"),
                             ("fig2_wide", "paper_fig2_joint_wide.pdf")):
            cap = self.out / layout
            subprocess.run([sys.executable, "-B", str(TOOLS / "capture_q11b.py"), str(cap), str(recipe),
                            str(ROOT / RELEASE), layout, str(self.npz), str(self.out)], check=True)
            stems.append(cap / name)
        check_q11b.compare(*stems, joint=True)

    @unittest.skipUnless(importlib.util.find_spec("pymupdf"), "PyMuPDF unavailable in the offline Python")
    def test_wide_pdf_caps_for_every_span(self):
        make_figs.main(["--npz", str(self.npz), "--outdir", str(self.out), "--fig2-wide"])
        self.assertTrue(check_q11b.check_caps(MEASURE, self.out / "paper_fig2_joint_wide.pdf", 7.0))


class FontFloors(unittest.TestCase):
    def test_plain_text_at_each_print_width(self):
        for printed, natural in ((3.43, 3.18), (7.0, 4.056), (7.0, 7.0)):
            for pt in (redraw.SERIF_PT, redraw.PANEL_PT, make_figs.WIDE_TEXT_PT, make_figs.WIDE_CELL_PT,
                       make_figs.WIDE_PANEL_PT):
                with self.subTest(printed=printed, natural=natural, pt=pt):
                    self.assertGreaterEqual(check_q11b.cap_height(pt * natural / printed, printed / natural, .729), 2)

    def test_mathtext_letters_and_scripts(self):
        parser = MathTextParser("path")
        for string, base, printed, natural in (
            (r"$W$", make_figs.WIDE_MATH_PT, 7.0, 7.0),
            (r"$p_T$ (GeV/$c$)", redraw.font_floor(r"$p_T$ (GeV/$c$)"), 7.0, 4.056),
            (r"$(\mathrm{GeV}/c)^2$", redraw.font_floor(r"$(\mathrm{GeV}/c)^2$"), 3.43, 3.18),
            (r"$10^{-38}$", redraw.font_floor(r"$10^{-38}$"), 3.43, 3.18),
            (r"$10^{-40}$ cm$^2$", make_figs.WIDE_SCRIPT_BASE_PT, 7.0, 7.0),
            (r"$E_{\mathrm{avail}}$", make_figs.WIDE_SCRIPT_BASE_PT, 7.0, 7.0),
        ):
            properties = make_figs.matplotlib.font_manager.FontProperties(
                size=base * natural / printed, math_fontfamily="cm")
            for font, size, char, *_ in parser.parse(string, dpi=72, prop=properties).glyphs:
                with self.subTest(string=string, char=chr(char), size=size):
                    ratio = .683 if font.postscript_name.lower().startswith("cm") else .729
                    self.assertGreaterEqual(check_q11b.cap_height(size, printed / natural, ratio), 2)


class DriverPreflight(unittest.TestCase):
    def invoke(self, input_vars):
        with tempfile.TemporaryDirectory(dir=TOOLS) as tmp:
            tmp = Path(tmp)
            synthetic = tmp / "fixture"
            synthetic.write_text("synthetic\n")
            env = {"PATH": os.defpath, "Q11B_DRY_RUN": "1",
                   **{key: str(synthetic) for key in input_vars}}
            out = tmp / "new-output"
            result = subprocess.run(["bash", str(TOOLS / "run_q11b.sh"), str(ROOT), str(out)],
                                    env=env, capture_output=True, text=True)
            self.assertFalse(out.exists())
            return result

    def test_wrong_sha_refused(self):
        result = self.invoke(("ER", "A", "RC7"))
        self.assertEqual(result.returncode, 2)
        self.assertRegex(result.stderr, r"REFUSE: .*fixture sha256 [a-f0-9]{64}, expected")

    def test_missing_variable_refused(self):
        for missing in ("ER", "A", "RC7"):
            with self.subTest(missing=missing):
                result = self.invoke(set(("ER", "A", "RC7")) - {missing})
                self.assertEqual(result.returncode, 2)
                self.assertIn(f"REFUSE: missing {missing} in dry mode", result.stderr)

    @unittest.skip("ROOT and the pinned producer inputs are outside the offline test scope")
    def test_root_recipes(self):
        """Production replay, cap heights and collisions are gated by the driver."""


if __name__ == "__main__":
    unittest.main(verbosity=2)
