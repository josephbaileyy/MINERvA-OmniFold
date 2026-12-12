#!/usr/bin/env python3
"""Compare capture_palette records, or enforce the cap-height floor for every PDF span."""

from collections import Counter
import json
import math
from pathlib import Path
import sys


LEGEND = "MEFHC_5iter_xsec_proj_legend.pdf"
PANEL_LETTERS = {
    "MEFHC_5iter_xsec_proj_pt.pdf": ("(a)",),
    "MEFHC_5iter_xsec_proj_pz.pdf": ("(b)",),
    LEGEND: (),
    "MEFHC_5iter_pull_full.pdf": ("(a)", "(b)"),
}


def cap_height(size, scale, ratio, pt_mm=25.4 / 72):
    return size * scale * ratio * pt_mm


def compare_arrays(before, after, suffix):
    import numpy as np

    with np.load(f"{before}{suffix}", allow_pickle=False) as a, np.load(f"{after}{suffix}", allow_pickle=False) as b:
        if a.files != b.files:
            raise ValueError(f"{after.name}: array members or order differ")
        if not a.files:
            raise ValueError(f"{after.name}: no array members in {suffix} capture")
        for name in a.files:
            x, y = a[name], b[name]
            if (x.dtype, x.shape, x.tobytes()) != (y.dtype, y.shape, y.tobytes()):
                raise ValueError(f"{after.name}: array dtype, shape or bytes differ for {name}")
        print(f"{after.name}{suffix}: {len(a.files)} array members match in order, dtype, shape and bytes")


def compare(before, after, joint=False):
    def read(base, suffix):
        return json.loads(Path(str(base) + suffix).read_text())

    old_index, new_index = read(before, ".json"), read(after, ".json")
    if after.name == LEGEND and not joint:
        # The axes-free strip has no captured data artists. The driver compares its PDFs.
        if old_index or new_index:
            raise ValueError(f"{after.name}: unexpected data artists in legend-only capture")
    else:
        for suffix in (".npz", ".raw.npz"):
            compare_arrays(before, after, suffix)

    if old_index != new_index:
        raise ValueError(f"{after.name}: data artist index differs")

    a, b = read(before, ".texts"), read(after, ".texts")
    aa, bb = (Counter(value for _, value in record["texts"]) for record in (a, b))
    removed, added = aa - bb, bb - aa
    print(f"{after.name}: removed text {dict(removed)!r}, added text {dict(added)!r}")
    if not joint:
        expected = Counter(PANEL_LETTERS[after.name])
        if removed or added != expected:
            raise ValueError(f"{after.name}: expected only {dict(expected)!r} added and no text removed "
                             f"in the final redraw capture, got added {dict(added)!r}, removed {dict(removed)!r}")
    old_overlaps, new_overlaps = (
        Counter(tuple(sorted((x, y))) for x, y, _ in record["text_overlaps"]) for record in (a, b)
    )
    introduced = new_overlaps - old_overlaps
    if introduced:
        raise ValueError(f"{after.name}: new overlaps {dict(introduced)!r}")
    print(f"{after.name}: no new overlaps in capture_palette")

    if joint:
        # The installed and wide layouts reserve these distinct sizes for cell text.
        old_cells = [value for size, value in a["texts"] if size == 6.3]
        new_cells = [value for size, value in b["texts"] if size == 8.3]
        if not old_cells or old_cells != new_cells:
            raise ValueError(f"{after.name}: ordered cell strings differ")
        print(f"{after.name}: {len(new_cells)} ordered cell strings match, including minus signs")


def check_caps(reader, pdf, width):
    # Use the same span extraction and cap ratios as the committed measure_caps.py.
    src = reader.read_text().rstrip()
    if not src.endswith("main()"):
        raise ValueError(f"unexpected entry point in {reader}")
    env = {"__name__": "measure_fig_text"}
    exec(compile(src[:-len("main()")], str(reader), "exec"), env)
    rect, spans, _ = env["spans"](pdf)
    scale = width * 72 / rect.width
    if not spans:
        raise ValueError(f"{pdf.name}: no text spans")
    unknown = [s for s in spans if (ratio := s.get("cap")) is None or not math.isfinite(ratio) or ratio <= 0]
    if unknown:
        for s in unknown:
            print(f"CAPS-ALL :: FAIL {pdf.name}: invalid cap ratio {s.get('cap')!r} for {s['font']} {s['text']!r}")
        return False
    heights = [(cap_height(s["size"], scale, s["cap"], env["PT_MM"]), s) for s in spans]
    for height, span in heights:
        if height < 2.0:
            print(f"UNDER {height:.4f} mm {span['font']} {span['text']!r}")
    low = min(height for height, _ in heights)
    print(f"CAPS-ALL :: {'PASS' if low >= 2.0 else 'FAIL'} {pdf.name}: {len(heights)} spans, min {low:.4f} mm")
    return low >= 2.0


if __name__ == "__main__":
    mode, *args = sys.argv[1:]
    if mode == "arrays":
        compare(Path(args[0]), Path(args[1]), joint=args[2:] == ["joint"])
    elif mode == "caps":
        sys.exit(0 if check_caps(Path(args[0]), Path(args[1]), float(args[2])) else 1)
    else:
        sys.exit(f"Unknown check {mode!r}")
