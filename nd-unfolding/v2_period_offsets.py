#!/usr/bin/env python3
"""The 2D run-period offsets projected onto the 16 reporting cells for the version-2 result: version 1's 5A readout at 139.

    python3 v2_period_offsets.py --inputs INPUTS.json --expect-inputs-sha256 SHA --out NEW.json

The reader is version 1's, ``fd_ct_readers.py period``, byte-unchanged. This program sets its pins, and the input digests that
``s1_assemble.check_meta`` compares, to version 2's files, and adds what was run to the readout.

The 2D offsets are version 1's own file (director's ruling, 2026-12-22): it comes from the purity-subtracted 2D result, and
its digests are fixed here. The readout says so.

INPUTS.json (``v2-period-offsets-inputs/1``): ``definition``; ``source_assembly_sha256``, the version-2 file that ``assembly`` was
converted from; ``central_made_from``, {input_npz_sha256, bkg_dump_sha256} of the central value; and {path, sha256} of
``h2_definition``, ``assembly`` (version 1's layout), ``cresp``, ``central``, ``prior`` (the MC truth on the fine grid),
``playlist_npz`` and ``playlist_json``. The central value and the prior stay tied to the assembly by the reader's own controls.

No value is printed. MEASURES: arithmetic on the declared products. CANNOT AUTHORIZE: a release, a covariance component, a claim.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fd_ct_readers as ct  # noqa: E402
import v2_cresp as vc  # noqa: E402
import v2_s1_assemble as va  # noqa: E402
from v2_union_cells import exact_keys, is_sha256, pinned_bytes, refuse, strict_json  # noqa: E402

sa = ct.sa
SCHEMA = "v2-period-offsets-inputs/1"
FILES = ("h2_definition", "assembly", "cresp", "central", "prior", "playlist_npz", "playlist_json")
KEYS = ("schema", "definition", "source_assembly_sha256", "central_made_from", *FILES)
STATUS = "PRELIMINARY"
# version 1's run-period term of the 2D result with purity-subtracted background, not the term dbb067aa made later
PLAYLIST = {k: ct.PINS[k] for k in ("playlist_npz", "playlist_json")}
OFFSETS_FROM = ("the 2D run-period offsets are those of the 2D result with purity-subtracted background (playlist_term.npz "
                f"{PLAYLIST['playlist_npz'][:8]}), as in version 1. A sentence that quotes a comparison of 5A and 5B offsets must "
                "name that 2D result, or the comparison is redone with dbb067aa")


def check_prior(raw: bytes, central_npz: str) -> dict:
    """The MC truth made by this checkout's tool. Returns the digest of its own input, and says if it is not the central's."""
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        m = strict_json(str(z["meta_json"]).encode(), "the prior: meta_json")
    if m.get("schema") != "s5p-mc-truth-pred/1" or not is_sha256(m.get("npz_sha256")):
        refuse("the prior is not an MC truth prediction with its input's digest")
    if m.get("code_sha256") != sa.sha256(_ND / "s5p_mc_truth_pred.py"):
        refuse("the prior was not made by this checkout's s5p_mc_truth_pred.py")
    return {"input_npz_sha256": m["npz_sha256"], "is_the_centrals": m["npz_sha256"] == central_npz}


def run(inputs: Path, expect_sha256: str, out: Path) -> dict:
    d = strict_json(pinned_bytes({"path": str(inputs.resolve()), "sha256": expect_sha256}, Path("/"), "the inputs file"),
                    "the inputs file")
    exact_keys(d, KEYS, "the inputs file")
    if d["schema"] != SCHEMA or d["definition"] != "139":
        refuse(f"inputs: schema {d['schema']!r}, definition {d['definition']!r}")
    if out.exists() or out.is_symlink():
        refuse(f"{out} exists")
    base = inputs.resolve().parent
    for k in FILES:
        exact_keys(d[k], ("path", "sha256"), f"inputs: {k}")
    made = d["central_made_from"]
    exact_keys(made, ("input_npz_sha256", "bkg_dump_sha256"), "inputs: central_made_from")
    if not all(map(is_sha256, made.values())) or made["input_npz_sha256"] == sa.INPUT_NPZ_SHA256:
        refuse("inputs: central_made_from is malformed or names version 1's input")
    if d["h2_definition"]["sha256"] != sa.DEFINITION_SHA256:
        refuse("inputs: h2_definition is not the definition of the 16 cells")
    if {k: d[k]["sha256"] for k in PLAYLIST} != PLAYLIST:
        refuse("inputs: the 2D run-period offsets are not version 1's")
    vc.check_assembly(d, base)
    prior = check_prior(pinned_bytes(d["prior"], base, "the prior"), made["input_npz_sha256"])
    pins = {"s1_npz": d["assembly"]["sha256"], **{k: d[k]["sha256"] for k in ("cresp", "central", "prior")}}
    said, why = io.StringIO(), io.StringIO()
    with tempfile.TemporaryDirectory(prefix=".v2-5a-", dir=out.resolve().parent) as tmp:
        made_at = Path(tmp) / "readout.json"
        argv = ["period", "--out-json", str(made_at)]
        for flag, k in (("--definition", "h2_definition"), ("--s1-npz", "assembly"), ("--cresp", "cresp"), ("--central", "central"),
                        ("--prior", "prior"), ("--playlist-npz", "playlist_npz"), ("--playlist-json", "playlist_json")):
            argv += [flag, str(base / d[k]["path"])]
        with mock.patch.dict(ct.PINS, pins), mock.patch.object(sa, "INPUT_NPZ_SHA256", made["input_npz_sha256"]), \
                mock.patch.object(sa, "BKG_SHA256", made["bkg_dump_sha256"]), \
                contextlib.redirect_stdout(said), contextlib.redirect_stderr(why):
            rc = ct.main(argv)
        if rc != 0 or not made_at.is_file():
            refuse(f"fd_ct_readers.py period gave rc {rc}: {why.getvalue().strip()}")
        doc = strict_json(made_at.read_bytes(), "the readout")
    doc.pop("argv")
    doc["labels"]["offsets_from"] = OFFSETS_FROM
    doc["inputs_sha256"].update(inputs_file=expect_sha256, source_assembly=d["source_assembly_sha256"], central_made_from=made,
                                prior_made_from=prior)
    doc["code_sha256"].update({Path(m).name: sa.sha256(Path(m).resolve()) for m in (__file__, vc.__file__, va.__file__)})
    doc.update(status=STATUS, definition=d["definition"])
    raw = (json.dumps(doc, indent=1, sort_keys=True, allow_nan=False) + "\n").encode()
    va.write_new(out, raw)
    return {"wrote": str(out), "sha256": hashlib.sha256(raw).hexdigest()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--expect-inputs-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    print(json.dumps(run(a.inputs, a.expect_inputs_sha256, a.out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
