#!/usr/bin/env python3
"""C_resp of the version-2 result, on the 16 reporting cells, by version 1's own builder.

    python3 v2_cresp.py --inputs INPUTS.json --expect-inputs-sha256 SHA --out-dir NEW_DIRECTORY

``build_cresp.main`` runs unchanged: this program only gives it the version-2 pins, which that file holds as constants.
They come from committed records, and none is typed here:

* each response member's product and its sha256: the class manifest printed in the certified run record;
* each member's two input digests: the class's table (``ensemble-arrays-a/1``);
* the assembly: version 2's, in version 1's file layout. Its meta must name the assembly it was converted from.

INPUTS.json (``v2-cresp-inputs/1``): ``definition``; the pinned files ``h2_definition``, ``assembly``, ``members_table`` and
``record``, each {path, sha256}; ``source_assembly_sha256``; and ``root``, the directory the manifest's paths start from.

NEW_DIRECTORY gets ``cresp.npz`` and ``cresp.json`` (version 1's two outputs, same form), ``CRESP-TABLE.md`` (the percent
table that the data product compares) and ``run.json`` (what was read, by sha256). It appears only when all four are written.

MEASURES: the response blocks on the declared inputs. CANNOT AUTHORIZE: a release, coverage, any claim.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import build_cresp as bc  # noqa: E402
import v2_s1_assemble as va  # noqa: E402
from v2_union_cells import exact_keys, is_sha256, pinned_bytes, refuse, strict_json  # noqa: E402

SCHEMA = "v2-cresp-inputs/1"
KEYS = ("schema", "definition", "h2_definition", "assembly", "source_assembly_sha256", "members_table", "record", "root")
STATUS = "PRELIMINARY"
VARIANTS = ("zero", *(f"{s}_{e}" for s in bc.PRIMARY + bc.VARIANT for e in ("m1", "p1")))
FILE_LINE = re.compile(rb"^== FILE class-manifest\.tsv sha256=([0-9a-f]{64}) bytes=(\d+)\n", re.M)


def stem(variant: str) -> str:
    return bc.product_path(Path(), variant).name.removesuffix(".npz")


def certified_manifest(raw: bytes, klass: str) -> tuple[str, list[dict]]:
    """The class manifest inside a hook record: its bytes at the digest the record states, and the record's certificate
    for every member of this class on that same manifest."""
    hit = list(FILE_LINE.finditer(raw))
    if len(hit) != 1:
        refuse(f"the record prints {len(hit)} class manifests, not one")
    digest, size = hit[0].group(1).decode(), int(hit[0].group(2))
    body = raw[hit[0].end():hit[0].end() + size]
    if hashlib.sha256(body).hexdigest() != digest:
        refuse("the record's class manifest does not hash to the sha256 the record states")
    n, lines = len(VARIANTS), raw[:hit[0].start()].decode("utf-8", "replace").split("\n")
    good = [i for i, ln in enumerate(lines) if ln.startswith(f"CERTIFIED: {klass}, {n} of {n} ")]
    if len(good) != 1 or good[0] == 0 or "== HOOK RC 0" not in lines[good[0]:]:
        refuse(f"the record does not certify {n} of {n} members of {klass}")
    says = strict_json(lines[good[0] - 1].encode(), "the line above the certificate")
    if not isinstance(says, dict) or says.get("members") != n or str(says.get("manifest")).rpartition(":")[2] != digest:
        refuse("the certificate is for another manifest")
    return digest, va.tsv(body, va.MANIFEST_HEADER, va.MANIFEST_COLUMNS, "the class manifest")


def table_pins(raw: bytes, klass: str) -> dict[str, tuple[str, str]]:
    """Each member's (input npz, background dump) digests, from its class's table."""
    t = strict_json(raw, "the members' table")
    if t.get("schema") != "ensemble-arrays-a/1" or t.get("class") != klass:
        refuse(f"the members' table is {t.get('schema')!r} of class {t.get('class')!r}, not {klass}'s")
    out = {}
    for m in t["members"]:
        argv = m["producer_argv"]
        pair = tuple(argv[argv.index(k) + 1] if argv.count(k) == 1 else None
                     for k in ("--expect-npz-sha256", "--expect-bkg-sha256"))
        if m["name"] in out or not all(map(is_sha256, pair)):
            refuse(f"the members' table: {m['name']} is repeated or has no input digests")
        out[m["name"]] = pair
    return out


def check_assembly(d: dict, base: Path) -> None:
    """The pinned assembly is version 2's at this definition, converted to version 1's layout from the one named."""
    with np.load(io.BytesIO(pinned_bytes(d["assembly"], base, "the assembly")), allow_pickle=False) as z:
        m = strict_json(str(z["meta"]).encode(), "the assembly's meta")
    c = m.get("converted_from")
    if (m.get("schema"), m.get("definition")) != ("s1-assembly/1", d["definition"]) or not isinstance(c, dict) \
            or not is_sha256(d["source_assembly_sha256"]) \
            or (c.get("schema"), c.get("npz_sha256")) != ("v2-s1-assembly/1", d["source_assembly_sha256"]):
        refuse(f"the assembly is not definition {d['definition']}'s, converted from source_assembly_sha256")


def table_md(r: dict) -> str:
    """The relative sigma in percent, in the layout that fd_data_product.report_table reads."""
    cols = {**{s: f"C_resp_{s}" for s in bc.PRIMARY}, "C_resp": "C_resp", "xtalk (not summed)": "C_resp_xtalk",
            "C_total": "C_total", "C_total_resp": "C_total_resp"}
    rows = ["| cell | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for i, cell in enumerate(r["cells"]):
        rows.append(f"| {cell} | " + " | ".join(f"{100 * r['relative_sigma'][k][i]:.2f}" for k in cols.values()) + " |")
    return "\n".join([f"# C_resp of the version-2 result, {STATUS}", "", "Relative sigma in percent of the central value.", "", *rows, ""])


def run(inputs: Path, expect_sha256: str, out: Path) -> dict:
    d = strict_json(pinned_bytes({"path": str(inputs.resolve()), "sha256": expect_sha256}, Path("/"), "the inputs file"),
                    "the inputs file")
    exact_keys(d, KEYS, "the inputs file")
    if d["schema"] != SCHEMA or d["definition"] not in ("135", "139"):
        refuse(f"inputs: schema {d['schema']!r}, definition {d['definition']!r}")
    if out.exists() or out.is_symlink():
        refuse(f"{out} exists")
    base = inputs.resolve().parent
    for k in ("h2_definition", "assembly", "members_table", "record"):
        exact_keys(d[k], ("path", "sha256"), f"inputs: {k}")
    if d["h2_definition"]["sha256"] != bc.sa.DEFINITION_SHA256:
        refuse("inputs: h2_definition is not the definition of the 16 cells")
    klass = f"cresp{d['definition']}"
    inputs_of = table_pins(pinned_bytes(d["members_table"], base, "the members' table"), klass)
    manifest_sha, rows = certified_manifest(pinned_bytes(d["record"], base, "the certified record"), klass)
    want = {stem(v): v for v in VARIANTS}
    names = [r["member"].removesuffix(".npz") for r in rows]
    if sorted(names) != sorted(want) or set(inputs_of) != set(want) or any(not r["member"].endswith(".npz") for r in rows):
        refuse(f"the manifest or the table does not hold exactly the {len(want)} response members")
    root = Path(d["root"]) if Path(d["root"]).is_absolute() else base / d["root"]
    paths, pins = {}, {}
    for name, r in zip(names, rows):
        if Path(r["product"]).name != r["member"] or not is_sha256(r["product_sha256"]):
            refuse(f"{name}: the manifest's product row is malformed")
        paths[want[name]] = va.below(root, r["product"], name)
        pins[want[name]] = (r["product_sha256"], *inputs_of[name])
    if len({p[0] for p in pins.values()}) != len(pins) or len({p[1] for p in pins.values()}) != len(pins):
        refuse("two response members have the same product or the same input")

    check_assembly(d, base)

    def full(pin):
        p = Path(pin["path"])
        return p if p.is_absolute() else base / p
    tmp = Path(tempfile.mkdtemp(prefix=".v2-cresp-", dir=out.resolve().parent))
    try:
        with mock.patch.dict(bc.PRODUCTS, pins, clear=True), mock.patch.object(bc, "S1_ASSEMBLY_SHA256", d["assembly"]["sha256"]), \
                mock.patch.object(bc, "product_path", lambda _, variant: paths[variant]), contextlib.redirect_stdout(io.StringIO()):
            bc.main(["--definition", str(full(d["h2_definition"])), "--products-dir", str(root), "--s1-assembly",
                     str(full(d["assembly"])), "--out", str(tmp / "cresp.npz")])
        r = strict_json((tmp / "cresp.json").read_bytes(), "the readout")
        (tmp / "CRESP-TABLE.md").write_text(table_md(r))
        done = {n: hashlib.sha256((tmp / n).read_bytes()).hexdigest() for n in ("cresp.npz", "cresp.json", "CRESP-TABLE.md")}
        (tmp / "run.json").write_text(json.dumps({
            "schema": "v2-cresp-run/1", "status": STATUS, "definition": d["definition"], "inputs_file_sha256": expect_sha256,
            "source_assembly_sha256": d["source_assembly_sha256"], "class": klass, "class_manifest_sha256": manifest_sha,
            "record_sha256": d["record"]["sha256"], "members_table_sha256": d["members_table"]["sha256"], "outputs_sha256": done,
            "code_sha256": {Path(m).name: hashlib.sha256(Path(m).read_bytes()).hexdigest()
                            for m in (__file__, bc.__file__, va.__file__)}}, indent=1, sort_keys=True) + "\n")
        tmp.chmod(0o755)
        tmp.rename(out)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return {"wrote": str(out), "outputs_sha256": done}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--expect-inputs-sha256", required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    a = ap.parse_args(argv)
    print(json.dumps(run(a.inputs, a.expect_inputs_sha256, a.out_dir), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
