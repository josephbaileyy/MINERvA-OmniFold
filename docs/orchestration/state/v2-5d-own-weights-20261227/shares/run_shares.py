"""The four regional shares with version 2's uncertainties with the missed events' own weights: nd-unfolding/v2_regional_shares.py, unchanged, on the new projection.

    run_shares.py FOLDER OUT      FOLDER holds projection.npz (not committed; its sha256 is in ../projection/projection/controls.json) and projection.json

Only the two input checksums are replaced. MEASURES: the shares, their uncertainties and z. CANNOT AUTHORIZE: a statement on their coverage."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "nd-unfolding"))
import v2_regional_shares as s  # noqa: E402

assert hashlib.sha256((ROOT / "nd-unfolding/v2_regional_shares.py").read_bytes()).hexdigest() == "46a9a944e2ef60a4251cd64cef6da184c010b22b643cc195af338278da453bef"
new = HERE.parent / "projection/projection"
s.PINS = {"projection.npz": json.loads((new / "controls.json").read_text())["outputs_sha256"]["projection.npz"],
          "projection.json": hashlib.sha256((new / "projection.json").read_bytes()).hexdigest()}
s.RECORD = "."
sys.exit(s.main(sys.argv[1:3]))
