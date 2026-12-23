#!/usr/bin/env python3
"""Fig. 2 of the note (paper_fig_bkg_residual.pdf) at 139.57 MeV: note-q12-fig2-20261212's program with other inputs.

make_fig2_final.py is imported at its pinned sha256 and draws the figure; only its table of numbers is replaced here:
  (a) purity139-20261222/bias-139.json, the nine fits with background (the 135 MeV figure: s5c D1 split_F2);
  (b) closure139-20261222/nominal-153-result-20261223/result.json, the 42 cells, n = 40 (the 135 MeV figure: s5e's nominal point).
Titles, layout, the rule for the color scale and the limit 3.6 are that program's. PRELIMINARY.

  python3 make_fig2_139.py --repo CHECKOUT --outdir DIR
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np

STATE = "docs/orchestration/state/"
OLD = (STATE + "2d-closeout/stageF/methods/note-q12-fig2-20261212/tools/make_fig2_final.py", "5567cb95d43455dd5e4a76d84e0354b8eae84fc8c1b3fb82ca07bd5b9206c437")
INPUTS = {"purity": (STATE + "v2-20261130/purity139-20261222/bias-139.json", "e8af6486bbd78cb8ac424921b05bc47767763af791707da0eebd1fa5a011cd71"),
          "final": (STATE + "v2-20261130/closure139-20261222/nominal-153-result-20261223/result.json", "1517766faaea34ffe52ca658579f130f3704ffe375b7a59a6290c9f35bee1117")}
SCALE = 4.5                                                                   # the 135 MeV figure's; another one goes to the director first


def pinned(repo: Path, rel: str, want: str) -> bytes:
    b = (repo / rel).read_bytes()
    if hashlib.sha256(b).hexdigest() != want:
        raise SystemExit(f"FAIL: {rel}: another sha256")
    return b


def table(repo: Path) -> dict:
    """The numbers in the form of make_fig2_final.load."""
    a, b = (json.loads(pinned(repo, *INPUTS[k])) for k in ("purity", "final"))
    rows, names = b["quantities"], [r["name"] for r in b["quantities"]]
    ew = [f"EW{i}" for i in range(42)]
    assert (a["definition"], a["bkg"]["n"], b["n"], b["limit"], len(names)) == ("139", 9, 40, 3.6, 153)
    assert a["cells"] == ew == names[:42] and len(a["bkg"]["mean_percent"]) == len(a["bkg"]["standard_error_percent"]) == 42
    rest = np.full(153 - 42, np.nan)                                          # the purity file has the 42 cells only, and only they are drawn
    return {"names": names, "t_crit": b["limit"], "ew": list(range(42)),
            "val": {"purity": np.r_[a["bkg"]["mean_percent"], rest], "final": 100 * np.array([r["mean"] for r in rows])},
            "se": {"purity": np.r_[a["bkg"]["standard_error_percent"], rest], "final": 100 * np.array([r["standard_error"] for r in rows])},
            "fail": {"final": np.array([abs(r["t"]) > b["limit"] for r in rows])},
            "receipts": {"purity": INPUTS["purity"][0] + " bkg", "final": INPUTS["final"][0] + " quantities"}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--outdir", type=Path, required=True)
    a = ap.parse_args()
    pinned(a.repo, *OLD)
    spec = importlib.util.spec_from_file_location("make_fig2_final", a.repo / OLD[0])
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    D = table(a.repo)
    assert old.SUBTITLES == {"purity": "9 pseudo-experiments", "final": "40 pseudo-experiments"}
    old.style()
    dump = old.heatmaps(D, a.repo, a.outdir)
    s = dump["heatmap_scale"]
    if (s["vmin"], s["vmax"]) != (-SCALE, SCALE):
        raise SystemExit(f"FAIL: the color scale would be {s}, not +-{SCALE}")
    dump = {"schema": "note-fig2-139/1", "status": "PRELIMINARY", "definition": "139.57 MeV"} | {k: v for k, v in dump.items() if k != "schema"}
    (a.outdir / "fig2_heatmaps_data.json").write_text(json.dumps(dump, indent=1) + "\n")


if __name__ == "__main__":
    main()
