"""Mutation harness for second_reader.py. Each mutant is applied to a COPY of the reader and its tests in a fresh
temporary directory (the package files are never edited), and the tests must fail on every mutant and pass on the
unmutated copy. Each pattern must occur exactly once in the reader.

Run: python3 -I -B mutants_second_reader.py   (exit 0 iff the baseline passes and every mutant is killed)"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
READER, TESTS = "second_reader.py", "test_second_reader.py"
EXPECTED_TESTS = 57

MUTANTS = (
    ("last edge not inside", "    i[x == e[-1]] = e.size - 2\n", ""),
    ("bins closed on the left edge", 'i = np.searchsorted(e, x, side="right") - 1', 'i = np.searchsorted(e, x, side="left") - 1'),
    ("outside rows kept", "    i[(x < e[0]) | (x > e[-1]) | ~np.isfinite(x)] = -1\n", ""),
    ("phi without the fine volume", "phi[carry] = xs[carry] * vol_f[carry] / S[carry]", "phi[carry] = xs[carry] / S[carry]"),
    ("rows without their weight", "weights=w[inside] * phi[fi[inside]]", "weights=phi[fi[inside]]"),
    ("union not divided by its volume", "return H.reshape(ushape) / cell_volume(union)\n",
     "return H.reshape(ushape)\n"),
    ("no refusal of a value without weight", "    if np.any(carry & (S == 0)):\n", "    if False:\n"),
    ("U16 without volume", "weights=(values_flat * vol_flat)[keep]", "weights=values_flat[keep]"),
    ("definition sha unchecked", "    if hashlib.sha256(raw).hexdigest() != DEFINITION_SHA256:\n", "    if False:\n"),
    ("map digest unchecked", '    if got != d["fine_map_sha256_int32le"]:\n', "    if False:\n"),
    ("box upper edge inclusive", "(centres[k] < hi)", "(centres[k] <= hi + 1.0)"),
    ("union pT edges unchecked", "    if not np.array_equal(union[0], np.asarray(UNION_PT)):\n", "    if False:\n"),
    ("edge digests unchecked", "        if got != side_meta.get(f\"{name}_edges_sha256\"):\n", "        if False:\n"),
    ("edge digest without the length", '        h.update(np.asarray([a.size], dtype="<i8").tobytes())\n', ""),
    ("published bins by the left side", 'which = np.searchsorted(pub, union[0][:-1], side="right") - 1\n    out = np.zeros((pub.size - 1, integral',
     'which = np.searchsorted(pub, union[0][:-1], side="left") - 1\n    out = np.zeros((pub.size - 1, integral'),
    ("published 2D per union pT width", "return out / np.outer(np.diff(pub), np.diff(union[1]))",
     "return out / np.outer(np.diff(pub), np.ones(len(union[1]) - 1))"),
    ("published 5D not divided", "return out / cell_volume([pub] + list(union[1:]))", "return out"),
    ("column without table allowed", "    if column is not None and not tables:\n", "    if False:\n"),
    ("entry digest as uint64", '"entry_sha256": hashlib.sha256(entry.astype("<u4").tobytes())',
     '"entry_sha256": hashlib.sha256(entry.astype("<u8").tobytes())'),
    ("n_rows unchecked", '"n_rows": rows["n_rows"] == int(c_meta.get("n_rows", -1)) == int(w.size),', '"n_rows": True,'),
    ("fine-index of the table ignored", '"fine_index": {"rows": int(fi.size), "differ": differ, "pass": differ == 0}}',
     '"fine_index": {"rows": int(fi.size), "differ": differ, "pass": True}}'),
    ("fine-index check not recorded", '        rec["checks"]["FINE-INDEX"] = rows["fine_index"]\n', ""),
    ("a table under the wrong key used", '        raise Refused(f"no table given has the column\'s table_sha256 {c_meta.get(\'table_sha256\')}")\n',
     '        rows = next(iter(tables.values()))\n'),
    ("manifest digest unchecked", "    if got != expect_sha:\n", "    if False:\n"),
    ("symlinks followed", "        if p.is_symlink():\n", "        if False:\n"),
    ("dot-dot allowed", 'if rel.startswith("/") or any(x in ("", ".", "..") for x in parts):',
     'if rel.startswith("/") or any(x in ("", ".") for x in parts):'),
    ("a member listed twice", "        if row[\"member\"] in seen:\n", "        if False:\n"),
    ("an empty manifest", "    if not rows:\n", "    if False:\n"),
    ("the manifest header unchecked", '    if lines[1] != "\\t".join(MANIFEST_COLUMNS):\n', "    if False:\n"),
    ("a failing member passes the class", '    rec["pass"] = not rec["failed"]\n', '    rec["pass"] = True\n'),
    ("dtype unchecked", '"dtype": str(w.dtype) == c_meta.get("dtype"),', '"dtype": True,'),
    ("column read at float32", 'w = np.asarray(c_arr["w"], np.float64)', 'w = np.asarray(c_arr["w"], np.float32)'),
    ("side-vs-product 16 cells dropped", '    rec["checks"]["CELLS-16 side vs product"] = compare(c_side, c_prod)\n', ""),
    ("xtrue pair dropped", '    if "xtrue_flat" in p_arr or "union_xtrue" in s_arr:\n', "    if False:\n"),
    ("rows-vs-side union dropped", '        rec["checks"]["UNION-ROWS rows vs side"] = compare(H, U)\n', ""),
    ("published 2D compared with itself", 'rec["checks"]["PUBLISHED-2D rows vs side"] = compare(p_side, p_rows)',
     'rec["checks"]["PUBLISHED-2D rows vs side"] = compare(p_side, p_side)'),
    ("verdicts-only keeps the values", "                    rec[\"members\"][row[\"member\"]].pop(key)\n",
     "                    pass\n"),
    ("compare ten times looser", '"pass": bool(not stray and worst <= rtol)}', '"pass": bool(not stray and worst <= 10 * rtol)}'),
    ("compare ignores stray values", '"pass": bool(not stray and worst <= rtol)}', '"pass": bool(worst <= rtol)}'),
    ("compare symmetric", "worst = float(np.max(np.abs(x[nz] / ref[nz] - 1))) if nz.any() else 0.0",
     "worst = float(np.max(np.abs(x[nz] - ref[nz]) / np.maximum(np.abs(x[nz]), np.abs(ref[nz])))) if nz.any() else 0.0"),
    ("compare ignores a shape change", '        return {"pass": False, "why": f"shapes {x.shape} and {ref.shape}"}\n',
     '        return {"pass": True, "why": ""}\n'),
    ("pinned digest unchecked", "    if expect_sha256 is not None and sha != expect_sha256:\n", "    if False:\n"),
    ("pins not passed", "under_root(root, row[\"product\"]), definition, column, by_sha, pins)",
     "under_root(root, row[\"product\"]), definition, column, by_sha, None)"),
    ("definition unchecked", '"definition": c_meta.get("definition") in DEFINITIONS and c_meta.get("definition") == t_meta.get("definition"),',
     '"definition": c_meta.get("definition") == t_meta.get("definition"),'),
    ("input npz absent passes", '"input_npz_sha256": (is_hex64(c_meta.get("input_npz_sha256"))\n',
     '"input_npz_sha256": (True\n'),
    ("input npz unchecked", '                             and c_meta.get("input_npz_sha256") == t_meta.get("input_npz_sha256")),',
     '                             or True),'),
    ("column identity against the side's claim", '"product_identity_sha256": c_meta.get("product_identity_sha256") == identity,',
     '"product_identity_sha256": True,'),
    ("C-LINK side unchecked", '"pass": s_meta.get("product_identity_sha256") == identity}', '"pass": True}'),
    ("identity keeps per-run fields", "        for f in PER_RUN:\n            drop_dotted(meta, f)\n", ""),
    ("identity drops nested fields wrongly", "        elif isinstance(meta[head], dict):\n            drop_dotted(meta[head], rest)\n",
     "        else:\n            del meta[head]\n"),
    ("identity without the array header", "h.update(json.dumps([name, a.dtype.str, list(a.shape), len(raw)]).encode() + b\"\\0\" + raw)",
     "h.update(raw)"),
    ("extra column arrays allowed", '    if set(c_arr) != {"w", "meta"}:\n', "    if False:\n"),
    ("fine axes unpinned", "        if not np.array_equal(union[k], np.asarray(want)):\n", "        if False:\n"),
    ("kind unbound", "        if (row[\"column\"] != \"-\") != (kind == \"A\"):\n", "        if False:\n"),
    ("duplicate files allowed", "                if named[1] != \"-\" and named in files:\n", "                if False:\n"),
    ("side-only scope not recorded", '           "scope": "rows" if column is not None else "side-only"}', '           "scope": "rows"}'),
    ("verdicts-only ignored", "a.tables, a.kind, a.verdicts_only)", "a.tables, a.kind, False)"),
    ("B attestation not run", '            if kind == "B":\n', "            if False:\n"),
    ("B member pass not recomputed", '                member["pass"] = all(c["pass"] for c in member["checks"].values())\n', ""),
    ("done sha absent allowed", '    if not is_hex64(row["done_sha256"]):\n', "    if False:\n"),
    ("done sha unchecked", '    if out["done_sha256"] != row["done_sha256"]:\n', "    if False:\n"),
    ("run record sha unchecked", '    if out["run_record_sha256"] != done["products"].get(rr):\n', "    if False:\n"),
    ("done schema unchecked", 'done.get("schema") == DONE_SCHEMA_B and ', ""),
    ("run schema unchecked", '    if not isinstance(record, dict) or record.get("schema") != RUN_SCHEMA:\n', "    if False:\n"),
    ("many entries allowed", "    if len(entries) != 1:\n", "    if len(entries) < 1:\n"),
    ("entry not bound to the side", '               and e.get("side_sha256") == member["inputs"]["side"]["sha256"]]', "]"),
    ("done verdict unchecked", '"done_verdict": done.get("verdict") == "PASS",', '"done_verdict": True,'),
    ("run verdict unchecked", '"run_verdict": record.get("verdict") == "PASS",', '"run_verdict": True,'),
    ("attested identity unchecked", '"product_identity_sha256": e.get("product_identity_sha256") == member["checks"]["C-LINK side"]["product_identity_sha256"],',
     '"product_identity_sha256": True,'),
    ("result union b unchecked", '"result_union_b": (controls.get("result_union_b") or {}).get("pass") is True,', '"result_union_b": True,'),
    ("truth union b unchecked", '"truth_union_b": ((controls.get("truth_union_b") or {}).get("pass") is True) if has_truth',
     '"truth_union_b": True if has_truth'),
    ("stray truth verdict allowed", '                         else "truth_union_b" not in controls,', "                         else True,"),
    ("repeated JSON keys allowed", "        if len(keys) != len(set(keys)):\n", "        if False:\n"),
    ("fine cells unchecked", '    rec["checks"]["FINE-CELLS side vs product"] = compare(\n', '    rec["checks"]["FINE-CELLS side vs product"] = {"pass": True} or compare(\n'),
    ("fine cells without volume", "np.bincount(parent, weights=U.ravel() * vol_u, minlength=n_fine), xs * vol_f)",
     "np.bincount(parent, weights=U.ravel(), minlength=n_fine), xs * vol_f)"),
    ("xtrue fine cells unchecked", '        rec["checks"]["FINE-CELLS xtrue side vs product"] = compare(\n',
     '        rec["checks"]["FINE-CELLS xtrue side vs product"] = {"pass": True} or compare(\n'),
    ("side table unbound", '"side_table_sha256": s_meta.get("table_sha256") == rows["sha256"],', '"side_table_sha256": True,'),
    ("side input unbound", '"side_input_npz_sha256": s_meta.get("input_npz_sha256") == t_meta.get("input_npz_sha256"),',
     '"side_input_npz_sha256": True,'),
    ("side definition unbound", '"side_definition": s_meta.get("definition") == t_meta.get("definition"),', '"side_definition": True,'),
    ("table n_rows unchecked", '"table_n_rows": t_meta.get("n_rows") == rows["n_rows"],', '"table_n_rows": True,'),
    ("table entry unchecked", '"table_entry_sha256": t_meta.get("entry_sha256") == rows["entry_sha256"],', '"table_entry_sha256": True,'),
    ("table edges unchecked", '"table_edges_sha256": t_meta.get("edges_sha256") == digest_edges(fine),', '"table_edges_sha256": True,'),
    ("table found under a wrong key used", '            if rows["sha256"] != c_meta["table_sha256"]:\n', "            if False:\n"),
    ("duplicate identities allowed", "            if ident in identities:\n", "            if False:\n"),
    ("main exits 0 on FAIL", '    return 0 if rec["pass"] else 1\n', "    return 0\n"),
    ("main overwrites an existing out", "    if a.out.exists():\n", "    if False:\n"),
    ("attestation clause printed for an (A) class", 'if rec["scopes"]["side-only"] else ")")', 'if True else ")")'),
    ("attestation clause dropped for a (B) class", 'if rec["scopes"]["side-only"] else ")")', 'if False else ")")'),
)


def run(tmp: Path) -> tuple[int, str]:
    env = {**os.environ, "SECOND_READER_REPO": str(REPO)}
    p = subprocess.run([sys.executable, "-I", "-B", TESTS], cwd=tmp, env=env, capture_output=True, text=True,
                       timeout=600)
    return p.returncode, p.stderr


def trial(text: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        shutil.copy2(HERE / TESTS, tmp / TESTS)
        (tmp / READER).write_text(text)
        return run(tmp)


def main() -> int:
    src = (HERE / READER).read_text()
    rc, err = trial(src)
    ran = [ln for ln in err.splitlines() if ln.startswith("Ran ")]
    if rc != 0 or len(ran) != 1 or not ran[0].startswith(f"Ran {EXPECTED_TESTS} tests "):
        print(f"BASELINE FAIL rc={rc} {ran}")
        return 1
    print(f"baseline: rc=0 {ran[0]}")
    survivors = []
    for name, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"PATTERN {name}: occurs {src.count(old)} times")
            return 1
        rc, _ = trial(src.replace(old, new))
        print(f"{'KILLED ' if rc != 0 else 'SURVIVED'} {name}")
        if rc == 0:
            survivors.append(name)
    print(f"{len(MUTANTS) - len(survivors)} of {len(MUTANTS)} killed")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
