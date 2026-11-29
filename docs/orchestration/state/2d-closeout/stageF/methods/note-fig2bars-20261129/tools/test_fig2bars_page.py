"""Tests for compose_fig2_r4.py's page check: off_canvas() over r3's drawn-text filter (the director's request,
2026-11-29). The two functions are taken from compose_fig2_r4.py's own source by ast (the module runs the recipe on
import), so the tested code is the shipped code byte for byte. Needs matplotlib (run in figenv).

run: <figenv python3> -I -B test_fig2bars_page.py
"""
import ast
import os
import unittest

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.text import Text  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HERE, "compose_fig2_r4.py")).read()


def load(names):
    tree = ast.parse(SRC)
    defs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert sorted(d.name for d in defs) == sorted(names), [d.name for d in defs]
    ns = {"np": np, "Text": Text}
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
