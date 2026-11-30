"""Tests for compose_fig2_r4.py's page and legend pieces: off_canvas() over r3's drawn-text filter (the director's
request, 2026-11-29), and for Joseph's option (ii) (2026-11-29): page_ok() (the page rule for the log p∥ figure),
drawn_xticks(), fig19_log_axis() and write_legend() (the 2x2 strip on a \\textwidth page). The functions are taken from
compose_fig2_r4.py's own source by ast (the module runs the recipe on import), so the tested code is the shipped code
byte for byte; checks_fig2.py's own Fig. 19 reader is checked against r4's. Needs matplotlib (run in figenv).

run: <figenv python3> -I -B test_fig2bars_page.py
"""
import ast
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.text import Text  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HERE, "compose_fig2_r4.py")).read()


class Stop(Exception):
    pass


def stop(msg):
    raise Stop(msg)


def consts(names):
    """Module-level constants of compose_fig2_r4.py, by ast (literals only)."""
    out = {}
    for n in ast.parse(SRC).body:
        if not (isinstance(n, ast.Assign) and len(n.targets) == 1):
            continue
        tg = n.targets[0]
        if isinstance(tg, ast.Tuple) and any(getattr(e, "id", None) in names for e in tg.elts):     # A, B = a, b
            for e, v in zip(tg.elts, ast.literal_eval(n.value)):
                if e.id in names:
                    out[e.id] = v
        elif getattr(tg, "id", None) in names:
            out[tg.id] = ast.literal_eval(n.value)
    assert sorted(out) == sorted(names), out
    return out


def load(names, extra=None):
    tree = ast.parse(SRC)
    defs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert sorted(d.name for d in defs) == sorted(names), [d.name for d in defs]
    ns = {"np": np, "Text": Text, "re": re, "Path": Path, "stop": stop, **(extra or {})}
    exec(compile(ast.Module(body=defs, type_ignores=[]), "compose_fig2_r4.py", "exec"), ns)
    return ns


NS = load(["texts_and_overlaps", "off_canvas"])
off_canvas = NS["off_canvas"]


def fig2_like():
    fig, (top, bot) = plt.subplots(2, 1, figsize=(3.185, 2.9))
    top.plot([0, 1, 2], [0.5, 3.6, 2.0], "o")
    top.set_yticks([0, 1, 2, 3, 4, 5])  # before set_ylim: set_yticks would otherwise widen the range to 5
    top.set_ylim(0, 3.83)               # "4" and "5" are outside the range, so not drawn
    top.set_ylabel("upper label")
    bot.plot([0, 1, 2], [1.0, 1.02, 0.97], "o")
    bot.set_ylim(0.9, 1.1)
    fig.subplots_adjust(top=0.97)       # as in Fig. 2's pT figure, the undrawn '5' sits past the canvas's top edge
    fig.canvas.draw()
    return fig, top


def five_off_canvas(fig, top, rend):
    """Precondition: the undrawn '5' tick label is outside the canvas (so a filter that counted it would see it)."""
    H = fig.bbox.height
    return any(t.get_text() in ("$\\mathdefault{5}$", "5") and t.get_window_extent(rend).y1 > H
               for t in top.get_yticklabels())


class PageCheck(unittest.TestCase):
    def test_an_undrawn_tick_label_that_moves_passes(self):
        fig, top = fig2_like()
        rend = fig.canvas.get_renderer()
        off0 = off_canvas(fig, rend)
        self.assertTrue(five_off_canvas(fig, top, rend), "fixture: the undrawn '5' must start off the canvas")
        top.set_ylim(0, 4.02)           # the raised top: '4' comes into range, '5' moves but stays undrawn
        fig.canvas.draw()
        self.assertTrue(five_off_canvas(fig, top, rend), "fixture: the undrawn '5' must still be off the canvas")
        off1 = off_canvas(fig, rend)
        self.assertTrue(set(off1) <= set(off0), (off0, off1))
        drawn = [t for t, _ in NS["texts_and_overlaps"](fig, top, rend)[0]]
        self.assertFalse(any(t.get_text() in ("$\\mathdefault{5}$", "5") for t in drawn))
        plt.close(fig)

    def test_the_first_case_does_refuse_under_the_old_all_text_filter(self):
        """Sensitivity: the arm-1 failure of 2026-11-29 (every visible-flagged Text, undrawn ticks included)
        refuses the same move, so the first test would have caught it."""
        def old(fig, rend):
            W, H = fig.bbox.width, fig.bbox.height
            out = []
            for t in fig.findobj(Text):
                if t.get_visible() and t.get_text():
                    b = t.get_window_extent(rend)
                    if b.x0 < 0 or b.y0 < 0 or b.x1 > W or b.y1 > H:
                        out.append((t.get_text(), tuple(round(v, 6) for v in b.bounds)))
            return out
        fig, top = fig2_like()
        rend = fig.canvas.get_renderer()
        off0 = old(fig, rend)
        top.set_ylim(0, 4.02)
        fig.canvas.draw()
        self.assertFalse(set(old(fig, rend)) <= set(off0))
        plt.close(fig)

    def test_a_drawn_label_moved_off_the_canvas_refuses(self):
        fig, top = fig2_like()
        rend = fig.canvas.get_renderer()
        off0 = off_canvas(fig, rend)
        top.yaxis.set_label_coords(-0.6, 0.5)   # pushes the drawn y label past the canvas's left edge
        fig.canvas.draw()
        off1 = off_canvas(fig, rend)
        self.assertFalse(set(off1) <= set(off0), (off0, off1))
        self.assertIn("upper label", [s for s, _ in off1])
        plt.close(fig)

    def test_a_label_already_off_the_canvas_and_unmoved_passes(self):
        fig, top = fig2_like()
        top.yaxis.set_label_coords(-0.6, 0.5)
        fig.canvas.draw()
        rend = fig.canvas.get_renderer()
        off0 = off_canvas(fig, rend)
        self.assertIn("upper label", [s for s, _ in off0])
        top.set_ylim(0, 4.02)
        fig.canvas.draw()
        self.assertTrue(set(off_canvas(fig, rend)) <= set(off0))
        plt.close(fig)


C = consts(["TEXTWIDTH_IN", "LEGEND_PAD_IN", "OFFSET_PT", "MS_THIS", "MS_PUB", "PRIOR_LW", "DASHED_LW", "UNITY_GREY"])
FIG19 = Path(HERE).parents[1] / "note-fig18-20261121/tools/compose_fig18.py"
NS2 = load(["page_ok", "drawn_xticks", "fig19_log_axis", "write_legend", "mediabox_pt"], {**C, "FIG19": FIG19})
LABELS = ["This work (OmniFold)", "Published (PRD 104, 092007)", "Tune v1 (OmniFold prior)",
          "Tune v1 (published prediction)"]


class OptionII(unittest.TestCase):
    def test_the_constants_are_joseph_s_option_ii(self):
        self.assertEqual((C["OFFSET_PT"], C["MS_THIS"], C["MS_PUB"], C["PRIOR_LW"], C["DASHED_LW"], C["UNITY_GREY"]),
                         (1.5, 4.0, 3.5, 1.6, 0.9, "0.5"))
        self.assertEqual(C["TEXTWIDTH_IN"], 6.5)

    def test_page_rule(self):
        t0 = (-0.24, -0.07, 3.1767, 2.7824)
        ok = NS2["page_ok"]
        self.assertTrue(ok(t0, t0, False))
        self.assertTrue(ok(t0, (-0.24, -0.07, 3.1079, 2.7824), True))      # the log figure's width may change
        self.assertFalse(ok(t0, (-0.24, -0.07, 3.1079, 2.7824), False))    # the pT figure's may not
        for i in (0, 1, 3):                                                 # x0, y0 and the height never
            t1 = list(t0); t1[i] += 1e-6
            self.assertFalse(ok(t0, t1, True), i)

    def test_fig19_ticks_read_by_r4_and_by_checks_agree(self):
        xr, ticks = NS2["fig19_log_axis"]()
        self.assertEqual((xr, ticks), ((1.5, 60.0), (2.0, 5.0, 10.0, 20.0, 50.0)))
        sys.path.insert(0, HERE)
        import checks_fig2
        self.assertEqual(checks_fig2.fig19_log_axis(), (list(xr), list(ticks)))

    def test_drawn_xticks_on_the_log_axis(self):
        fig, (top, bot) = plt.subplots(2, 1, sharex=True)
        bot.plot([1.75, 50], [1, 1])
        from matplotlib.ticker import FixedLocator, NullLocator, ScalarFormatter
        bot.set_xscale("log"); bot.set_xlim(1.5, 60)
        bot.xaxis.set_major_locator(FixedLocator([1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0]))
        bot.xaxis.set_major_formatter(ScalarFormatter()); bot.xaxis.set_minor_locator(NullLocator())
        fig.canvas.draw()
        self.assertEqual(NS2["drawn_xticks"](bot), ["2", "5", "10", "20", "50"])   # 1 and 100 lie outside: not drawn
        plt.close(fig)

    def test_write_legend_is_a_textwidth_page_with_the_four_strings(self):
        fig, ax = plt.subplots()
        hs = [ax.errorbar([1], [1], yerr=[0.1], fmt="o", mfc="none"), ax.plot([1], [1], "s")[0],
              ax.plot([1, 2], [1, 1], lw=1.6)[0], ax.plot([1, 2], [1, 1], "--", lw=0.9)[0]]
        with tempfile.TemporaryDirectory() as d:
            rec = NS2["write_legend"](hs, LABELS, 7.92, os.path.join(d, "leg"))
            b = Path(d, "leg.pdf").read_bytes()
            self.assertTrue(Path(d, "leg.png").is_file())
        m = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([0-9.]+)\s+([0-9.]+)", b)
        self.assertAlmostEqual(float(m.group(1)), 468.0, places=6)
        self.assertEqual(rec["mediabox_pt"][0], 468.0)
        self.assertEqual((rec["ncol"], rec["frameon"], rec["labels"]), (2, False, LABELS))
        lb = rec["legend_bbox_in"]
        self.assertTrue(0 < lb[0] and lb[0] + lb[2] < 6.5 and abs(lb[0] - (6.5 - lb[0] - lb[2])) < 0.02)  # centred
        plt.close(fig)

    def test_write_legend_refuses_a_strip_wider_than_the_textwidth(self):
        fig, ax = plt.subplots()
        hs = [ax.plot([1], [1], "o")[0] for _ in LABELS]
        with tempfile.TemporaryDirectory() as d, self.assertRaises(Stop):
            NS2["write_legend"](hs, LABELS, 20.0, os.path.join(d, "leg"))
        plt.close(fig)


if __name__ == "__main__":
    unittest.main(verbosity=2)
