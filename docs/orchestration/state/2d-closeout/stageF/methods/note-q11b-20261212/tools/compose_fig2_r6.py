#!/usr/bin/env python3
"""Fig. 4 typography over the pinned r5 recipe, which also writes the legend strip."""

import io
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

from matplotlib.backends.backend_pdf import pdfRepr

from redraw import run_installed

R5 = Path(__file__).resolve().parents[2] / "note-fig2labels-20261130/tools/compose_fig2_r5.py"
R5_SHA = "6a0e9793d203e019a52e96c3cfdd102b42f0805948faef1978bf38508bf757e1"
R4 = R5.parents[2] / "note-fig2bars-20261129/tools/compose_fig2_r4.py"
PANELS = {
    "MEFHC_5iter_xsec_proj_pt": (3.43, [(0, "(a)")], 17),
    "MEFHC_5iter_xsec_proj_pz": (3.43, [(0, "(b)")], 17),
}


def projection_recipe(legacy_pages):
    """Keep the pinned r5/r4 checks while deferring the two projection PDFs."""
    run_path = runpy.run_path

    def legacy_mediabox(pdf):
        # Match the number serialization that r4 formerly read from the PDF.
        return tuple(float(pdfRepr(pt)) for pt in legacy_pages[pdf])

    def probe_page(fig, options):
        # Let the format-specific renderer compute r5's tight box. Stop before
        # print_figure crops and writes the figure.
        class PageMeasured(Exception):
            pass

        measure = fig.get_tightbbox

        def stop_after_measurement(*args, **kwargs):
            measure(*args, **kwargs)
            raise PageMeasured

        with patch.object(fig, "get_tightbbox", stop_after_measurement):
            try:
                fig.canvas.print_figure(io.BytesIO(), **options)
            except PageMeasured:
                return
        raise RuntimeError("Q11b r5 page probe did not measure a tight box")

    def adapt(path, run_name, replacements, **namespace):
        source = Path(path).read_text()
        for before, after in replacements:
            if source.count(before) != 1:
                raise RuntimeError(f"Q11b could not adapt the pinned projection save sequence: {before}")
            source = source.replace(before, after, 1)
        namespace.update(__file__=path, __name__=run_name)
        exec(compile(source, path, "exec"), namespace)
        return namespace

    def run_r4(path, init_globals=None, run_name=None):
        if Path(path) != R4:
            return run_path(path, init_globals=init_globals, run_name=run_name)

        # r5 has already verified the r4 digest. Use r5's legacy page geometry
        # and retain r4's legend fit check without saving the intermediate strip.
        return adapt(path, run_name, (
            ('pz_page = mediabox_pt(', 'pz_page = legacy_mediabox('),
            ('def write_legend(handles, labels, fontsize, stem):',
             'def write_legend(handles, labels, fontsize, stem, *, save=True):'),
            ('    f.canvas.print_figure(f"{stem}.pdf", bbox_inches=page)\n'
             '    f.canvas.print_figure(f"{stem}.png", dpi=300, bbox_inches=page)\n'
             '    mb = mediabox_pt(f"{stem}.pdf")',
             '    if save:\n'
             '        f.canvas.print_figure(f"{stem}.pdf", bbox_inches=page)\n'
             '        mb = mediabox_pt(f"{stem}.pdf")\n'
             '    else:\n'
             '        mb = (72 * page.width, 72 * page.height)'),
            ('LEGEND_AFTER, LEG["fontsize"] * scale, str(Path(argv[2]) / LEGEND_FILE))',
             'LEGEND_AFTER, LEG["fontsize"] * scale, str(Path(argv[2]) / LEGEND_FILE), save=False)'),
        ), legacy_mediabox=legacy_mediabox)

    def run_r5(path, *, run_name):
        with patch.object(runpy, "run_path", run_r4):
            return adapt(path, run_name, (
                ('_save(fig, io.BytesIO(), **dict(k, format=fmt))',
                 'probe_page(fig, dict(k, format=fmt))'),
            ), probe_page=probe_page)

    return run_r5


if __name__ == "__main__":
    legacy_pages = {}
    run_installed(R5, sys.argv[1:], R5_SHA, PANELS,
                  run_recipe=projection_recipe(legacy_pages), legacy_pages=legacy_pages)
