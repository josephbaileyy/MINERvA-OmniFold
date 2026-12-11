"""The second reader's positive control on real data: manifests of the pilot-c submit's 8 main-pass attempts, built
only from the committed fetch receipt (``pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out``), whose sha256
listing gives every product, side file, column, done marker and run record with its digest.

It writes the ``ensemble-class-manifest/2`` form that second_reader.py reads, one per kind: control-manifest-A.tsv
(the 5 data attempts, with columns) and control-manifest-B.tsv (the 3 capture attempts, side-only). Each (B) row names
its done marker, which the reader follows to the run record for the writer's attested C-UNION (b). The columns the
reader does not use (reference, attempt, rejected_attempts, rerun, and done for (A)) are ``-``: these are control
manifests for the reader, not class manifests for the class verifier.

It also writes the fetch list: every file the reader will open (the manifests' files, the (B) run records and the one
table), with its sha256, relative to the pass root.

    python3 -I -B make_control_manifest.py RECEIPT OUT_DIR
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = "/pscratch/sd/j/josephrb/ensemble-pilot-c-20261209/main/"
COLUMNS = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side",
           "side_sha256", "column", "column_sha256", "attempt", "rejected_attempts", "rerun_sha256")
ATTEMPTS = ("m1-float32", "m1-float64", "m2-float32", "m3-float32", "m4-float32", "m5", "m6", "m7")
TABLE = "table/of_inputs_5d.table.npz"
LINE = re.compile(r"^([0-9a-f]{64})  " + re.escape(ROOT) + r"(\S+)$")


def listing(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        m = LINE.match(line)
        if m:
            sha, rel = m.groups()
            if out.get(rel, sha) != sha:
                raise SystemExit(f"{rel} is listed with two digests")
            out[rel] = sha
    return out


def rows(files: dict) -> tuple[dict, dict]:
    lines, fetch = {"A": [], "B": []}, {TABLE: files[TABLE]}
    for a in ATTEMPTS:
        base = f"{a}/product/" if a[:2] in ("m1", "m2", "m3", "m4") else f"{a}/"     # data members write under product/
        sides = [k for k in files if k.startswith(base + "ensemble-union/") and k.endswith(".union.npz")]
        if len(sides) != 1:
            raise SystemExit(f"{a}: {len(sides)} side files")
        stem = sides[0].rsplit("/", 1)[1][:-len(".union.npz")]
        product, column = base + stem + ".npz", base + "ensemble-columns/" + stem + ".w.npz"
        if product not in files:
            raise SystemExit(f"{a}: no product {product}")
        has_column = column in files
        if has_column != (base != f"{a}/"):
            raise SystemExit(f"{a}: a column {'without' if has_column else 'missing for'} a data member")
        done = "-"
        if not has_column:          # (B): the done marker and its run record carry the writer's C-UNION (b) verdict
            dones = [k for k in files if k.startswith(f"{a}/RUN-") and k.endswith(".done") and k.count("/") == 1]
            records = [k for k in files if k.startswith(f"{a}/ensemble-union/RUN-") and k.endswith(".json")]
            if len(dones) != 1 or len(records) != 1:
                raise SystemExit(f"{a}: {len(dones)} done markers and {len(records)} run records")
            done = dones[0]
            fetch.update({done: files[done], records[0]: files[records[0]]})
        cells = [a, "-", done, files[done] if done != "-" else "-", product, files[product], sides[0], files[sides[0]],
                 column if has_column else "-", files[column] if has_column else "-", "-", "-", "-"]
        lines["A" if has_column else "B"].append("\t".join(cells))
        fetch.update({product: files[product], sides[0]: files[sides[0]]})
        if has_column:
            fetch[column] = files[column]
    return lines, fetch


def main(argv) -> int:
    receipt, out = Path(argv[1]), Path(argv[2])
    lines, fetch = rows(listing(receipt.read_text(encoding="utf-8", errors="replace")))
    for kind, rows_k in sorted(lines.items()):
        (out / f"control-manifest-{kind}.tsv").write_text("# ensemble-class-manifest/2\n" + "\t".join(COLUMNS) + "\n"
                                                          + "".join(x + "\n" for x in rows_k))
    (out / "control-fetch.sha256").write_text("".join(f"{s}  {k}\n" for k, s in sorted(fetch.items())))
    print(f"{len(lines['A'])} A + {len(lines['B'])} B members, {len(fetch)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
