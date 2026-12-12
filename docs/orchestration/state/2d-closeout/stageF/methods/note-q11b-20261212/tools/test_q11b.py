#!/usr/bin/env python3
"""Offline Q11b checks. All rendered data and driver inputs are synthetic."""

import ast
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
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

# Keep Matplotlib's offline font cache in scratch space.
mpl_config = tempfile.TemporaryDirectory()
os.environ["MPLCONFIGDIR"] = mpl_config.name

import check_q11b
import redraw

spec = importlib.util.spec_from_file_location("make_figs", ROOT / RELEASE)
make_figs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_figs)

from matplotlib.axes import Axes
from matplotlib.collections import QuadMesh
from matplotlib.figure import Figure
from matplotlib.mathtext import MathTextParser


class LegacyRedraw(unittest.TestCase):
    def test_projection_uses_legacy_page_for_its_once_saved_legend(self):
        import compose_fig2_r6 as projection

        # Exercise the installed legend function and its page calculation with toy handles.
        # Extract only those definitions and assignments. Never execute the pinned producer.
        source = projection.R4.read_text()
        r5_source = projection.R5.read_text()
        saved_page = next(ast.get_source_segment(r5_source, node) for node in ast.parse(r5_source).body
                          if isinstance(node, ast.FunctionDef) and node.name == "saved_page")
        inputs = {"pz_page", "scale", "legend"}
        selected = [
            ast.get_source_segment(source, node) for node in ast.parse(source).body
            if (isinstance(node, ast.FunctionDef) and node.name in {"mediabox_pt", "write_legend"})
            or (isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id in inputs for target in node.targets))
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            r4 = tmp / "r4.py"
            r4.write_text(
                "import re, sys\n"
                "from pathlib import Path\n"
                "from matplotlib.lines import Line2D\n"
                "argv = sys.argv[1:]\n"
                "PANEL_FRAC, TEXTWIDTH_IN, LEGEND_PAD_IN = .49, 6.5, .04\n"
                "LEGEND_FILE = 'MEFHC_5iter_xsec_proj_legend'\n"
                "LEGEND_AFTER = ['Original']\n"
                "LEG = {'fontsize': 9, 'handles': [Line2D([], [])]}\n"
                + "\n\n".join(selected) + "\n"
            )
            r5 = tmp / "r5.py"
            r5.write_text(
                "import io, runpy, sys\n"
                "from pathlib import Path\n"
                "from matplotlib.figure import Figure\n"
                "import matplotlib.pyplot as plt\n"
                "r4, _, out = sys.argv[1:]\n"
                "_save = Figure.savefig\n"
                + saved_page + "\n"
                "fig, ax = plt.subplots()\n"
                "ax.plot([0, 1], [1, 2])\n"
                "pdf = Path(out) / 'MEFHC_5iter_xsec_proj_pz.pdf'\n"
                "page = saved_page(fig, pdf, {'bbox_inches': 'tight', 'pad_inches': .05})\n"
                "fig.savefig(pdf, bbox_inches=page)\n"
                "g = runpy.run_path(r4, run_name='__main__')\n"
                "g['write_legend'](g['LEG']['handles'], ['Final'], 9 * g['scale'],\n"
                "                  str(Path(out) / g['LEGEND_FILE']))\n"
                "plt.close(fig)\n"
            )
            replay, redraw_out = tmp / "replay", tmp / "redraw"
            replay.mkdir()
            redraw_out.mkdir()
            old_saves = Figure.savefig
            pages = {}

            def pdf_only(fig, filename, *args, **kwargs):
                self.assertIsInstance(filename, Path, "the page probe called savefig")
                return old_saves(fig, filename, *args, **kwargs)

            with (patch.dict(os.environ, SOURCE_DATE_EPOCH="0"),
                  patch.object(sys, "argv", [str(r5), str(r4), "-", str(replay)])):
                runpy.run_path(str(r5), run_name="__main__")
                with patch.object(projection, "R4", r4), patch.object(Figure, "savefig", pdf_only):
                    redraw.run_installed(
                        r5, [str(r4), "-", str(redraw_out)], hashlib.sha256(r5.read_bytes()).hexdigest(),
                        {"MEFHC_5iter_xsec_proj_pz": (3.43, [(0, "(b)")], 17)},
                        run_recipe=projection.projection_recipe(pages), legacy_pages=pages,
                    )
            self.assertIs(Figure.savefig, old_saves)
            legend = "MEFHC_5iter_xsec_proj_legend.pdf"
            self.assertEqual((replay / legend).read_bytes(), (redraw_out / legend).read_bytes())
            self.assertEqual(sorted(p.name for p in redraw_out.iterdir()),
                             [legend, "MEFHC_5iter_xsec_proj_pz.pdf"])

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

    def test_letter_that_clears_axes_but_hits_an_outward_tick_is_refused(self):
        fig, ax = make_figs.plt.subplots()
        self.addCleanup(make_figs.plt.close, fig)
        ax.set_xticks([0])
        ax.tick_params(axis="x", top=True, direction="out", length=15)
        with self.assertRaisesRegex(RuntimeError, "tick mark"):
            redraw.resize(fig, 7.0, [(ax, "(a)")], 5)

    def test_pull_targets_histogram_even_when_colourbar_precedes_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            recipe = Path(tmp) / "synthetic_pull.py"
            output = Path(tmp) / "MEFHC_5iter_pull_full.pdf"
            recipe.write_text(
                "import sys\n"
                "import matplotlib.pyplot as plt\n"
                "fig = plt.figure()\n"
                "grid = fig.add_gridspec(1, 3)\n"
                "heatmap = fig.add_subplot(grid[0])\n"
                "colourbar = fig.add_subplot(grid[1])\n"
                "fig.colorbar(heatmap.imshow([[1, 2], [3, 4]]), cax=colourbar)\n"
                "histogram = fig.add_subplot(grid[2])\n"
                "histogram.hist([1, 2, 3])\n"
                "fig.savefig(sys.argv[1])\n"
                "plt.close(fig)\n"
            )
            installed = redraw.run_installed

            def synthetic_installed(_recipe, _args, _sha, edits, **kwargs):
                installed(recipe, [str(output)], hashlib.sha256(recipe.read_bytes()).hexdigest(), edits, **kwargs)

            with (patch.object(redraw, "run_installed", synthetic_installed),
                  patch.object(redraw, "resize") as resize,
                  patch.object(sys, "argv", ["compose_fig3_r4.py"])):
                runpy.run_path(str(TOOLS / "compose_fig3_r4.py"), run_name="__main__")
            (map_ax, map_tag), (hist_ax, hist_tag) = resize.call_args.args[2]
            self.assertEqual((map_tag, hist_tag), ("(a)", "(b)"))
            self.assertTrue(map_ax.images)
            self.assertTrue(hist_ax.containers, "(b) must be on the histogram bars")
            self.assertNotEqual(hist_ax.get_label(), "<colorbar>")


class CaptureAndCaps(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def capture(self, capture, recipe, args=(), single_save=()):
        return subprocess.run(
            [sys.executable, "-B", str(TOOLS / "capture_q11b.py"), str(capture), str(recipe), *map(str, args)],
            env=dict(os.environ, Q11B_SINGLE_SAVE=" ".join(single_save)), capture_output=True, text=True,
        )

    def test_capture_hook_sees_only_the_post_resize_save(self):
        recipe = self.out / "synthetic_proj.py"
        capture = self.out / "capture"
        pdf = self.out / "MEFHC_5iter_xsec_proj_pt.pdf"
        recipe.write_text(
            "import sys\n"
            "from pathlib import Path\n"
            "import matplotlib.pyplot as plt\n"
            "pdf, capture = map(Path, sys.argv[1:])\n"
            "fig, ax = plt.subplots()\n"
            "ax.plot([0, 1], [1, 2])\n"
            "fig.savefig(pdf)\n"
            "assert not pdf.exists(), 'recipe wrote a preliminary PDF'\n"
            "assert not list(capture.iterdir()), 'capture saw a preliminary save'\n"
            "plt.close(fig)\n"
        )
        wrapper = self.out / "invoke_redraw.py"
        wrapper.write_text(
            "import hashlib, sys\n"
            "from pathlib import Path\n"
            "tools, recipe, pdf, capture = sys.argv[1:]\n"
            "sys.path.insert(0, tools)\n"
            "from redraw import run_installed\n"
            "recipe = Path(recipe)\n"
            "run_installed(recipe, [pdf, capture], hashlib.sha256(recipe.read_bytes()).hexdigest(),\n"
            "              {Path(pdf).stem: (3.43, [(0, '(a)')], 17)})\n"
        )
        result = self.capture(capture, wrapper, [TOOLS, recipe, pdf, capture], single_save=[pdf.name])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"{pdf.name}: one PDF save and one palette capture", result.stdout)
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
        records = json.loads((capture / (pdf.name + ".texts")).read_text())
        self.assertEqual([text for _, text in records["texts"] if text.startswith("(")], ["(a)"])

    def test_capture_rejects_missing_duplicate_or_uncaptured_pdf(self):
        recipe = self.out / "save_count.py"
        pdf = self.out / "synthetic.pdf"
        for saves, error in (
            ("", "expected one save and capture each"),
            ("fig.savefig(pdf)\nfig.savefig(pdf)\n", "more than one PDF save"),
            ("fig.canvas.print_figure(pdf)\n", "expected one save and capture each"),
        ):
            with self.subTest(saves=saves):
                recipe.write_text("import sys\nimport matplotlib.pyplot as plt\n"
                                  "pdf = sys.argv[1]\nfig, ax = plt.subplots()\n"
                                  + saves + "sys.exit(0)\n")
                result = self.capture(self.out / "capture", recipe, [pdf], single_save=[pdf.name])
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(error, result.stderr)

    def test_unedited_fig4_and_fig5_fail_arm1_identity_and_overlap_gate(self):
        names = ("MEFHC_5iter_xsec_proj_pt.pdf", "MEFHC_5iter_xsec_proj_pz.pdf",
                 "MEFHC_5iter_pull_full.pdf")
        recipe = self.out / "unedited.py"
        recipe.write_text(
            "import sys\n"
            "from pathlib import Path\n"
            "import matplotlib.pyplot as plt\n"
            "out, *names = sys.argv[1:]\n"
            "for name in names:\n"
            "    fig, (left, right) = plt.subplots(1, 2)\n"
            "    if 'pull' in name:\n"
            "        left.imshow([[1, 2], [3, 4]])\n"
            "        right.hist([1, 2, 3])\n"
            "    else:\n"
            "        left.errorbar([0, 1], [1, 2], yerr=[.1, .2])\n"
            "        right.plot([0, 1], [1, 1])\n"
            "    fig.savefig(Path(out) / name)\n"
            "    plt.close(fig)\n"
        )
        arm0 = self.out / "arm0"
        result = self.capture(arm0, recipe, [self.out, *names])
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in names:
            with (self.subTest(figure=name), redirect_stdout(io.StringIO()),
                  self.assertRaisesRegex(ValueError, "final redraw capture")):
                check_q11b.compare(arm0 / name, arm0 / name)

    def test_nonjoint_comparison_requires_exact_text_delta(self):
        for filename, letters in (
            ("MEFHC_5iter_xsec_proj_pt.pdf", ["(a)"]),
            ("MEFHC_5iter_xsec_proj_pz.pdf", ["(b)"]),
            ("MEFHC_5iter_pull_full.pdf", ["(a)", "(b)"]),
        ):
            before = self.out / "arm0" / filename
            after = self.out / "arm1" / filename
            for base in (before, after):
                base.parent.mkdir(exist_ok=True)
                for suffix in (".npz", ".raw.npz"):
                    np.savez(str(base) + suffix, member=[1])
                Path(str(base) + ".json").write_text("[]")

            def texts(base, values):
                Path(str(base) + ".texts").write_text(json.dumps({
                    "texts": [[9, value] for value in values], "text_overlaps": [],
                }))

            texts(before, ["axis label"])
            texts(after, ["axis label", *letters])
            with redirect_stdout(io.StringIO()):
                check_q11b.compare(before, after)
            for wrong in (["axis label"], ["axis label", *letters, *letters], letters):
                with self.subTest(figure=filename, text=wrong):
                    texts(after, wrong)
                    with (redirect_stdout(io.StringIO()),
                          self.assertRaisesRegex(ValueError, "final redraw capture")):
                        check_q11b.compare(before, after)

    def test_empty_array_comparison_is_refused(self):
        before, after = self.out / "before", self.out / "after"
        for path in (before, after):
            np.savez(str(path) + ".npz")
        with self.assertRaisesRegex(ValueError, "no array members"):
            check_q11b.compare_arrays(before, after, ".npz")

    def test_missing_or_zero_cap_ratio_is_refused(self):
        reader = self.out / "synthetic_reader.py"
        for span in ({"cap": None}, {"cap": 0.0}, {}):
            with self.subTest(span=span):
                span.update(size=8.2, font="cmr10", text="T")
                reader.write_text(
                    "from types import SimpleNamespace\n"
                    "PT_MM = 25.4 / 72\n"
                    f"def spans(_): return SimpleNamespace(width=504), [{span!r}], None\n"
                    "main()\n"
                )
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertFalse(check_q11b.check_caps(reader, self.out / "test.pdf", 7.0))
                self.assertIn("invalid cap ratio", output.getvalue())


class JointFigures(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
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

    def test_wide_rejects_letter_collision_before_saving(self):
        annotate = Axes.annotate

        def colliding_annotation(ax, label, *args, **kwargs):
            kwargs["xytext"] = (0, -3)
            return annotate(ax, label, *args, **kwargs)

        with (np.load(self.npz, allow_pickle=False) as z,
              patch.object(Axes, "annotate", colliding_annotation),
              self.assertRaisesRegex(RuntimeError, "axes box")):
            make_figs.fig2_wide(z, self.out)
        self.assertFalse((self.out / "paper_fig2_joint_wide.pdf").exists())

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
            self.assertEqual(letter.get_fontfamily(), ["DejaVu Serif"])
            self.assertAlmostEqual(bb.x0, ax.bbox.x0)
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
        for layout, name, command in (
            ("fig2", "fig2_joint_localization.pdf",
             [str(recipe), str(ROOT / RELEASE), "fig2", str(self.npz), str(self.out)]),
            ("fig2_wide", "paper_fig2_joint_wide.pdf",
             [str(ROOT / RELEASE), "--npz", str(self.npz), "--outdir", str(self.out), "--fig2-wide"]),
        ):
            cap = self.out / layout
            result = subprocess.run(
                [sys.executable, "-B", str(TOOLS / "capture_q11b.py"), str(cap), *command],
                env=dict(os.environ, Q11B_SINGLE_SAVE=name if layout == "fig2_wide" else ""),
                capture_output=True, text=True, check=True,
            )
            if layout == "fig2_wide":
                self.assertIn(f"{name}: one PDF save and one palette capture", result.stdout)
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
        with tempfile.TemporaryDirectory() as tmp:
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

    def test_non_dry_preflight_refuses_before_creating_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            fixture = tmp / "fixture"
            fixture.write_text("synthetic\n")
            git = tmp / "git"
            git.write_text(
                "#!/bin/sh\n"
                'case "$3" in\n'
                '    rev-parse) printf "synthetic-head\\n" ;;\n'
                '    status) if [ "$DIRTY" = 1 ]; then printf "?? fixture\\n"; fi ;;\n'
                '    *) exit 99 ;;\n'
                "esac\n"
            )
            git.chmod(0o755)
            out = tmp / "new-output"
            env = {"PATH": f"{tmp}:{os.defpath}", "HOME": str(tmp),
                   **dict.fromkeys(("ER", "A", "RC7", "ROOTMPL", "MPL", "PDFEDIT", "MEASURE_PY"), str(fixture))}
            for dirty, expected in (
                ("0", r"REFUSE: .*fixture sha256 [a-f0-9]{64}, expected"),
                ("1", r"REFUSE: worktree is dirty"),
            ):
                with self.subTest(dirty=dirty):
                    result = subprocess.run(
                        ["bash", str(TOOLS / "run_q11b.sh"), str(tmp), str(out)],
                        env=dict(env, DIRTY=dirty), capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 2)
                    self.assertRegex(result.stderr, expected)
                    self.assertFalse(out.exists())

    @unittest.skip("ROOT and the pinned producer inputs are outside the offline test scope")
    def test_root_recipes(self):
        """Production replay, cap heights and collisions are gated by the driver."""


if __name__ == "__main__":
    unittest.main(verbosity=2)
