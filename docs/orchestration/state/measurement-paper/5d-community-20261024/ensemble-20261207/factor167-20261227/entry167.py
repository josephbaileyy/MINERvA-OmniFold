#!/usr/bin/env python3
"""The entry of every unfolding in factor167-20261227: version 2's s5p_numerics.py with another factor on the measured available energy.

    entry167.py --factor-mc F --factor-data F --window scaled|stored -- <s5p_numerics.py args>

The event loop multiplies the measured E_avail by 1.17 and stores it for signal, background and data, and uses it nowhere else. So a factor F is the same as multiplying
these three columns by F/1.17. That happens in s5n_pseudo.build_data, after the rounding change of s5p_numerics.py: --factor-mc on signal and background, --factor-data on
the data. A factor of 1.17 leaves the arrays untouched. Each column keeps its number format; the marks for "no value" (-9999) stay.
--window scaled: data and background are cut at 100 GeV after the multiplication, as version 2 would have done with this factor. --window stored: the same events as with 1.17.
The product's record gets the factors, the window and how many events the factor moves out of it, and this file's sha256. No number is printed.
noatime139.install() comes first, because other jobs watch the access times of the two event files.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

COL, WAS, NOTHING = 2, 1.17, -9000.0             # E_avail's column (s5n_pseudo.AXIS), the factor in the stored files, below this there is no value


def scale(x, factor):
    """``x`` with E_avail times factor/1.17, in x's own number format."""
    if factor == WAS:
        return x
    c = np.asarray(x[:, COL], np.float64)
    if not np.isfinite(c).all():
        raise SystemExit("STOP an E_avail value is not finite")
    out = np.array(x)
    out[:, COL] = np.where(c > NOTHING, c * (factor / WAS), c)
    return out


def install(mod, mc, data, window):
    """Replace mod.build_data and mod.write_product. Returns the list of their calls, which must end as ["build_data", "write_product"]."""
    if mod.AXIS["eavail"] != COL:
        raise SystemExit("STOP E_avail is another column")
    build, write, calls, note = mod.build_data, mod.write_product, [], {}

    def build_data(inputs, bkg):
        calls.append("build_data")
        new = dict(inputs, MCreco=scale(inputs["MCreco"], mc), measured=scale(inputs["measured"], data))
        new_bkg = dict(bkg, bkg_reco=scale(bkg["bkg_reco"], mc))
        if window == "scaled":
            exp = build(new, new_bkg)
        else:
            exp = build(inputs, bkg)
            exp.update(MCreco=new["MCreco"], obs=scale(exp["obs"], data), tmpl=scale(exp["tmpl"], mc))

        def moved(old, now, ok=True):
            return int((ok & mod.fid_mask(old, inputs["edges"]) & ~mod.fid_mask(now, inputs["edges"])).sum())
        note.update(eavail_factor_mc=mc, eavail_factor_data=data, eavail_window=window, eavail_moved_out={
            "data": moved(inputs["measured"], new["measured"]), "background": moved(bkg["bkg_reco"], new_bkg["bkg_reco"]),
            "signal": moved(inputs["MCreco"], new["MCreco"], np.asarray(inputs["pass_reco"], bool))})
        return exp

    def write_product(out, arrays, meta):
        calls.append("write_product")
        code = {**meta["code_sha256"], Path(__file__).name: mod.sha256_path(Path(__file__).resolve())}
        return write(out, arrays, {**meta, **note, "code_sha256": code})

    mod.build_data, mod.write_product = build_data, write_product
    return calls


def main(argv):
    if "--" not in argv:
        raise SystemExit(__doc__)
    k = argv.index("--")
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--factor-mc", type=float, required=True)
    ap.add_argument("--factor-data", type=float, required=True)
    ap.add_argument("--window", choices=("scaled", "stored"), required=True)
    a = ap.parse_args(argv[:k])
    if not all(1 < f < 3 for f in (a.factor_mc, a.factor_data)):
        raise SystemExit("STOP a factor outside 1 to 3")
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parent)]
    import noatime139

    noatime139.install()
    import s5n_pseudo
    import s5p_numerics

    calls = install(s5n_pseudo, a.factor_mc, a.factor_data, a.window)
    rc = s5p_numerics.main(argv[k + 1:])
    if rc == 0 and calls != ["build_data", "write_product"]:
        raise SystemExit(f"STOP the driver went another way: {calls}")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
