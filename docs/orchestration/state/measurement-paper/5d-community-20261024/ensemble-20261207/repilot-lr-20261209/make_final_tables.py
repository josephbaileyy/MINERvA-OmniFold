"""limitation-resolver's member table for the FINAL same-code pilot (the director, 2026-12-09): five attempts, every
one with ``--class``, generated from the pilot's committed member table by exact, asserted changes.

    python3 -I make_final_tables.py [--check]

Source: ``../pilot-20261208/tables/lr-members.json`` (m5 ``s5p_nullexp``, m6 ``s5n_pseudo``, m7 ``pvl_unfold``). It is
first re-derived by the pilot's own converter (``make_lr_tables.convert``) from its committed rows at its recorded
commit and must be equal, so nothing here starts from a hand-edited table.

The changes:
* ``--class`` before the first ``--`` of every attempt (``ens_capture.split_run_args``; the reference-free revision
  checks it against ``B_CLASSES`` and ``samecode_guard`` matches it, one class per validation):
  m5, m6, m7 ``closure and coverage (F0, 8,545)``; m7b and m7g ``model spread``;
* m7b: m7's closure again (pv-ladder ``tasks.tsv:31``), its own attempt name, ``--class "model spread"``. The model
  spread's two closures have the same digests as F0 row 3, and a validation carries one class;
* m7g: the model spread's data-prior validation, ``L-5D-PV_e_genie_mec`` (``tasks.tsv:27``, role data), derived from
  m7: data mode (no ``--closure``), the ``genie_mec.json`` ratio with its ``prep-SHA256SUMS`` digest, the product,
  record and STOP names, and its reference in ``pvl_products.tar``, whose digest and size come from the referee-
  sensitivity archive's committed manifests. It is the J5 vertex step that finished first: the three vertex steps
  shared one job and one start (pv-ladder ``RUN.md``), and the committed stat receipt
  (``fd/receipts-ref-g1/atime/stat-all-20261105T154245Z.txt``) gives genie_mec the earliest mtime;
* waves: m5-m7 wave 2, m7b and m7g wave 3 (``run_pilot.load_tables`` allows at most LANES = 4 per wave).

Every changed token is counted. Every new read and the new tar are tested against the pilot's fence. ``--check``
writes nothing and exits 1 on drift. This table authorizes nothing: the final pilot runs at the reference-free
revision's code, under its own GO.
"""
import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "pilot-20261208"
REPO = HERE.parents[6]
sys.path[:0] = [str(PILOT)]
import make_lr_tables as mlt  # noqa: E402
import make_pilot_tables as mpt  # noqa: E402

B = "docs/orchestration/state/measurement-paper/5d-community-20261024"
SOURCE = PILOT / "tables/lr-members.json"
OUT = HERE / "tables/final-members.json"
F0 = "closure and coverage (F0, 8,545)"
MS = "model spread"
CLASSES = {"m5": F0, "m6": F0, "m7": F0, "m7b": MS, "m7g": MS}
WAVES = {"m5": 2, "m6": 2, "m7": 2, "m7b": 3, "m7g": 3}
CLOSURE, DATA = "L-5D-PV_e_closure_nuwro", "L-5D-PV_e_genie_mec"
RATIO_OLD, RATIO_NEW = "/L-5D-PV/nuwro.json", "/L-5D-PV/genie_mec.json"
PREP_SUMS = "nd-unfolding/pv-ladder/prep-SHA256SUMS"
ARCHIVE = f"{B}/fd/referee-sensitivity-20261111/hpss/run-20261112"
PVL_TAR = "/home/j/josephrb/mnv-rsn-inputs-20261111/pvl_products.tar"
PRODUCTS = "/pscratch/sd/j/josephrb/pv-ladder-20261024/products/"


class Refused(Exception):
    pass


def count(tokens, old):
    return sum(t.count(old) for t in tokens)


def with_class(cmd, klass):
    k = cmd.index("--")
    if "--class" in cmd[:k]:
        raise Refused("the attempt already names --class")
    return cmd[:k] + ["--class", klass] + cmd[k:]


def sums(text, sep):
    out = {}
    for line in text.splitlines():
        if line.strip():
            parts = line.split(sep)
            out[parts[-1]] = parts[0]
    return out


def source():
    raw = SOURCE.read_bytes()
    table = json.loads(raw)
    again = mlt.convert(REPO, table["commit"], table["rows"])
    if again != table:
        raise Refused("the pilot's lr-members.json is not what make_lr_tables makes from its committed rows")
    if [a["attempt"] for a in table["attempts"]] != ["m5", "m6", "m7"]:
        raise Refused("the pilot's table is not m5, m6, m7")
    return table, hashlib.sha256(raw).hexdigest()


def data_member(m7, commit):
    prep = sums((REPO / PREP_SUMS).read_text(), "  ")
    ratio_old = [p for p in m7["reads"] if p.endswith(RATIO_OLD)]
    if len(ratio_old) != 1 or m7["reads"][ratio_old[0]] != prep[f"./ratios{RATIO_OLD}"]:
        raise Refused("m7's ratio read is not the one prep-SHA256SUMS pins")
    ratio_old = ratio_old[0]
    ratio_new, ratio_sha = ratio_old.replace(RATIO_OLD, RATIO_NEW), prep[f"./ratios{RATIO_NEW}"]
    cmd = list(m7["cmd"])
    for old, n in ((CLOSURE, 2), (ratio_old, 1), (m7["reads"][ratio_old], 1)):
        if count(cmd, old) != n:
            raise Refused(f"m7's cmd names {old} {count(cmd, old)} times, not {n}")
    if cmd.count("--closure") != 1:
        raise Refused("m7 is not a closure")
    cmd.remove("--closure")
    cmd = [t.replace(CLOSURE, DATA).replace(ratio_old, ratio_new).replace(m7["reads"][ratio_old], ratio_sha)
           for t in cmd]
    manifests = REPO / ARCHIVE / "manifests"
    digest = sums((manifests / "SHA256SUMS.pvl_products").read_text(), "  ")[PRODUCTS + DATA + ".npz"]
    size = int(sums((manifests / "stat.pvl_products.tsv").read_text(), "\t")[PRODUCTS + DATA + ".npz"])
    if f"HTAR Create complete for {PVL_TAR}." not in (REPO / ARCHIVE / "cluster/logs/htar-pvl_products.log.txt").read_text():
        raise Refused(f"the archive log does not name {PVL_TAR}")
    roots = mpt.fence(REPO, commit)
    for path in (ratio_new, PVL_TAR):
        if mpt.fenced(path, roots):
            raise Refused(f"{path} lies under a cov2d protected path")
    g = copy.deepcopy(m7)
    g.update(attempt="m7g", member="7g", cmd=cmd, product=f"{DATA}.npz",
             reads={(ratio_new if p == ratio_old else p): (ratio_sha if p == ratio_old else s) for p, s in m7["reads"].items()},
             reference_tape={"hpss_tar": PVL_TAR, "member": (PRODUCTS + DATA + ".npz").lstrip("/"), "sha256": digest,
                             "bytes": size},
             stop_file=m7["stop_file"].replace(CLOSURE, DATA),
             repeat={"record": m7["repeat"]["record"].replace(CLOSURE, DATA), "products": [f"{DATA}.npz"],
                     "bitwise": m7["repeat"]["bitwise"]},
             note=("The model spread's data-prior validation (the director, 2026-12-09): pv-ladder tasks.tsv:27 "
                   f"{DATA}, role data, from m7 by make_final_tables.py (no --closure; ratio {RATIO_NEW} at its "
                   f"{PREP_SUMS} digest; reference {PVL_TAR}, digest and size from {ARCHIVE}/manifests). Same deploy as "
                   "m7: one J5 job."))
    return g


def build():
    table, table_sha = source()
    by = {a["attempt"]: a for a in table["attempts"]}
    m7b = copy.deepcopy(by["m7"])
    m7b.update(attempt="m7b", note="m7's closure again with --class 'model spread' (the director, 2026-12-09): the "
                                   "model spread's closures have F0 row 3's digests; one class per validation. "
                                   + by["m7"]["note"])
    attempts = [copy.deepcopy(by["m5"]), copy.deepcopy(by["m6"]), copy.deepcopy(by["m7"]), m7b,
                data_member(by["m7"], table["commit"])]
    for a in attempts:
        a["cmd"] = with_class(a["cmd"], CLASSES[a["attempt"]])
        a["wave"] = WAVES[a["attempt"]]
    doc = {"schema": table["schema"], "commit": table["commit"], "rows": table["rows"],
           "rows_sha256": table["rows_sha256"], "table": None, "attempts": attempts,
           "from": {"path": SOURCE.relative_to(REPO).as_posix(), "sha256": table_sha},
           "classes": CLASSES,
           "note": "limitation-resolver's members of the FINAL same-code pilot (the director, 2026-12-09), generated by "
                   "make_final_tables.py. It runs at the reference-free revision's code (--class), under its own GO."}
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        data = build()
    except (Refused, mpt.Refused) as exc:
        print(f"REFUSED: {exc}")
        return 2
    same = OUT.exists() and OUT.read_bytes() == data
    if a.check:
        print("final tables: " + ("OK" if same else "DRIFT"))
        return 0 if same else 1
    OUT.write_bytes(data)
    print(f"{hashlib.sha256(data).hexdigest()}  {OUT.relative_to(HERE).as_posix()}  attempts=5")
    return 0


if __name__ == "__main__":
    sys.exit(main())
