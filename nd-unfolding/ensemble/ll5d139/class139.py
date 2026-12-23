#!/usr/bin/env python3
"""LL5D-139's class check, on the copied files of the production folder: every member, every repeat, and one verdict (``ll5d139-class/1``).

    class139.py --run DIR --table F --expect-table-sha256 H --out V.json --flat NEW_DIR

DIR holds ``main/task-K/`` and ``repeat/job-J/`` as the driver wrote them, product files included. Nothing that a node recorded about a comparison is
trusted: each product and side file is hashed here, and each repeat is compared here with its original, array by array and bit for bit.
On a PASS, ``--flat`` gets hard links: ``unfolds/<product>`` and ``unions/<stem>.union.npz``, the two folders that the null, the readout and the muon bins read.

The table is not taken at its word: its members, tasks and repeats must be the declaration's own, made again here from LL5D's item list. Each member's
run record must hold the command that the table gives for it.

The check opens the arrays to hash and compare them. It computes no count, bias, spread or chi2, and prints none.

Exit: 0 PASS, 1 FAIL (the verdict lists every failure), 2 when the table itself refuses.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
import zlib
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent, _HERE.parents[1]):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import bind139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402
import table139 as t139  # noqa: E402

SCHEMA, SCHEMA_RUN = "ll5d139-class/1", "ll5d139-run/1"
RESULT, TRUTH = ("result_idx", "result_union_a", "result_union_b", "link"), ("truth_idx", "truth_union_a", "truth_union_b")
WITH_TRUTH = ("central", "seed", "block", "toy", "clipmean")
#: what a file that is missing, broken off or of another shape can raise here: each is a failure of the member, never a crash of the check
BROKEN = (bind139.Refusal, ec.Refused, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, EOFError, zipfile.BadZipFile, zlib.error)


def load_table(path: Path, want: str) -> dict:
    raw = Path(path).read_bytes()
    t = json.loads(raw)
    if ec.sha256_bytes(raw) != want or t.get("schema") != "ll5d139-table/1" or t.get("declaration_sha256") != bind139.DECLARATION_SHA256:
        raise bind139.Refusal(f"{path} is not the table given")
    return t


def declared(t: dict) -> None:
    """The table has the declaration's 1,060 members, their tasks of four, and one repeat of every task."""
    members, pilot = t139.all_members()
    names = [m["name"] for m in members]
    tasks = t139.chunks(names)
    want = {"members": members, "tasks": tasks, "repeats": t139.repeats(tasks, {m["name"]: m["truth"] for m in members}), "pilot": t139.chunks([m["name"] for m in pilot])}
    wrong = [k for k, x in want.items() if t.get(k) != x]
    if wrong:
        raise bind139.Refusal(f"the table's {wrong} are not the declaration's")


def expected_meta(m: dict) -> dict:
    """What the product's header must say about which member it is."""
    out = {"schema": "ll5d-b/1", "truth": m["truth"], "role": m["role"], "item": m["item"]}
    if m["role"] == "stat":
        b = int(m["item"])
        out.update(stat_seed=bind139.STAT_SEED[m["truth"]], bootstrap_seed=b, jitter_seed=100 + b)
    if m["role"] == "toy":
        out["reading"] = "all"
    return out


def only(paths, what: str) -> Path:
    hits = sorted(paths)
    if len(hits) != 1:
        raise bind139.Refusal(f"{len(hits)} {what}, not one")
    return hits[0]


def check_member(out: Path, m: dict, t: dict) -> dict:
    """One member's folder: its product, side file, run record and markers, each at the digest the others name. Raises on the first thing wrong."""
    need = lambda ok, why: None if ok else (_ for _ in ()).throw(bind139.Refusal(why))  # noqa: E731
    done_f = only(out.glob("RUN-*.done"), "done markers")
    done = json.loads(done_f.read_text())
    stem = done_f.name[:-len(".done")]
    union = f"ensemble-union/{m['name']}.union.npz"
    need(done.get("verdict") == "PASS" and set(done.get("products", {})) == {m["product"], union, f"ensemble-union/{stem}.json"}, "the done marker names other files")
    for rel, want in done["products"].items():
        need(ec.sha256_file(out / rel) == want, f"{rel} is not at the done marker's sha256")
    need(sorted(p.name for p in out.glob("*.npz")) == [m["product"]] and len(list((out / "ensemble-union").glob("*.npz"))) == 1, "another product or side file is there")
    after = json.loads((out / f"{stem}.l139-after.json").read_text())
    need(after.get("pass") is True and after.get("done_sha256") == ec.sha256_file(done_f), "the check of the loaded modules after the run is missing or failed")
    need(done.get("run_record") == f"ensemble-union/{stem}.json", "the done marker names another run record")
    r = json.loads((out / done["run_record"]).read_text())
    need(r.get("verdict") == "PASS" and r.get("definition") == "139" and r.get("refused", "x") is None and r.get("writer_rc") == 0, "the run record is not a PASS at 139")
    b = r.get("binding") or {}
    need((b.get("definition"), b.get("pins_file_sha256"), b.get("declaration_sha256")) == ("139", t["pins"]["sha256"], bind139.DECLARATION_SHA256), "the run had other constants")
    need(r.get("route") == m["route"], f"the run took the route {r.get('route')}, not {m['route']}")
    need(cap.argv_sha256(r["writer_argv"]) == cap.argv_sha256(t139.writer_argv(t["world"], m, "/out")), "the run had another command than the table's")
    need((r.get("roster_sha256"), r.get("input_manifest_sha256")) == (t["roster_sha256"], t["world"]["inputs"]["sha256"]), "the run had another roster or input manifest")
    side = [s for s in r.get("side_files") or [] if s.get("product") == m["product"]]
    want = [*RESULT, *(TRUTH if m["role"] in WITH_TRUTH else ())]
    need(len(side) == 1 and all((side[0]["controls"].get(k) or {}).get("pass") is True for k in want), "a control of the side file is missing or failed")
    _, p = ec.read_npz_hashed(out / m["product"])
    _, u = ec.read_npz_hashed(out / union)
    pm, um = json.loads(str(p["meta"])), json.loads(str(u["meta"]))
    wrong = [k for k, x in {**expected_meta(m), "input_npz_sha256": t["input_npz_sha256"], "pins_sha256": t["world"]["pins"]["sha256"]}.items() if pm.get(k) != x]
    need(not wrong, f"the product's header has other values of {wrong}")
    need(um.get("definition") == "139", "the side file is not at 139")
    ec.check_product_link(um, p)
    return {"product_sha256": done["products"][m["product"]], "union_sha256": done["products"][union], "node": r.get("node"), "slurm_job": r.get("slurm_job"),
            "code": {"code_sha256": r["code_sha256"], "ll5d139_code_sha256": r["ll5d139_code_sha256"], "fixval_code_sha256": r.get("fixval_code_sha256")}}


def same(first: Path, again: Path, m: dict) -> None:
    """The repeat's product has the same arrays bit for bit and the same header but for the per-run fields; its side file's arrays and link too."""
    _, a = ec.read_npz_hashed(first / m["product"])
    _, b = ec.read_npz_hashed(again / m["product"])
    res = ec.check_rerun(b, a)
    if not res["pass"] or res["meta_equal_minus_per_run"] is not True:
        raise bind139.Refusal("the repeat's product differs from the original")
    union = f"ensemble-union/{m['name']}.union.npz"
    if ec.sha256_file(first / union) != ec.sha256_file(again / union):
        raise bind139.Refusal("the repeat's side file differs from the original")


def compared(first: Path, again: Path, m: dict) -> bool | None:
    """Is this repeat its original, bit for bit? None: it wrote no whole product, so there is nothing to compare. A member with a done marker that can't be
    compared counts as different."""
    try:
        same(first, again, m)
        return True
    except bind139.Refusal:
        return False
    except BROKEN:
        return False if any(again.glob("RUN-*.done")) else None


def record_of(root: Path, t_sha: str, kind: str, index: int) -> dict:
    rec = json.loads((root / "launch-run.json").read_text())
    if (rec.get("schema"), rec.get("pass"), rec.get("index"), rec.get("table_sha256"), rec.get("verdict")) != (SCHEMA_RUN, kind, index, t_sha, "PASS"):
        raise bind139.Refusal("its record is not a PASS of this table's " + kind)
    if not rec.get("node") or not rec.get("slurm_job"):
        raise bind139.Refusal("its record names no node or no job")
    return rec


def verify(run: Path, t: dict, t_sha: str) -> dict:
    members = {m["name"]: m for m in t["members"]}
    failed, products, unions, codes, nodes = [], {}, {}, {}, {}

    def attempt(label, f):
        try:
            return f()
        except BROKEN as exc:
            failed.append(f"{label}: {type(exc).__name__}: {exc}"[:400])

    def one(root, name, rec):
        got = check_member(root / name, members[name], t)
        if (got["node"], got["slurm_job"]) != (rec["node"], rec["slurm_job"]):
            raise bind139.Refusal("the member ran on another node or in another job than its record says")
        codes[json.dumps(got["code"], sort_keys=True)] = name
        return got
    for k, names in enumerate(t["tasks"]):
        root = run / "main" / f"task-{k}"
        rec = attempt(f"main {k}", lambda: record_of(root, t_sha, "main", k))
        if rec is None:
            continue
        nodes[k] = (rec["node"], rec["slurm_job"])
        for n in names:
            got = attempt(n, lambda: one(root, n, rec))
            if got:
                products[members[n]["product"]], unions[members[n]["product"]] = got["product_sha256"], got["union_sha256"]
    repeated = set()
    for j, tasks in enumerate(t["repeats"]):
        root = run / "repeat" / f"job-{j}"
        rec = attempt(f"repeat {j}", lambda: record_of(root, t_sha, "repeat", j))
        if rec is None:
            continue
        if any(k not in nodes for k in tasks) or rec["node"] in {nodes[k][0] for k in tasks if k in nodes} or rec["slurm_job"] in {nodes[k][1] for k in tasks if k in nodes}:
            failed.append(f"STOP repeat {j}: it ran on a node, or in a job, of one of its originals, or an original is missing")
            continue
        for k in tasks:
            n = t["tasks"][k][0]
            if attempt(f"repeat {n}", lambda: (one(root, n, rec), same(run / "main" / f"task-{k}" / n, root / n, members[n]))):
                repeated.add(k)
    n_repeats = len(repeated)                                      # tasks with a good repeat: the same one twice counts once
    if sorted(k for ks in t["repeats"] for k in ks) != list(range(len(t["tasks"]))):
        failed.append("the table doesn't repeat every task exactly once")
    stray = [str(p.relative_to(run)) for kind, n in (("main", len(t["tasks"])), ("repeat", len(t["repeats"]))) for p in sorted((run / kind).glob("*"))
             if p.name not in {f"{'task' if kind == 'main' else 'job'}-{i}" for i in range(n)}]
    if stray:
        failed.append(f"folders that the table doesn't have: {stray[:5]}")
    if len(codes) != 1:
        failed.append(f"the members ran {len(codes)} different sets of code, not one")
    if len(products) != len(members) or n_repeats != len(t["tasks"]):
        failed.append(f"{len(products)} of {len(members)} members and {n_repeats} of {len(t['tasks'])} repeats passed")
    return {"schema": SCHEMA, "definition": "139", "declaration_sha256": bind139.DECLARATION_SHA256, "verdict": "FAIL" if failed else "PASS", "failed": failed,
            "table_sha256": t_sha, "n_members": len(products), "n_repeats": n_repeats, "products": products, "unions": unions,
            "code": json.loads(next(iter(codes))) if len(codes) == 1 else None, "verifier_sha256": ec.sha256_file(Path(__file__))}


def flatten(run: Path, t: dict, flat: Path) -> None:
    for d in ("unfolds", "unions"):
        (flat / d).mkdir(parents=True)
    for k, names in enumerate(t["tasks"]):
        for n in names:
            src = run / "main" / f"task-{k}" / n
            os.link(src / f"{n}.npz", flat / "unfolds" / f"{n}.npz")
            os.link(src / "ensemble-union" / f"{n}.union.npz", flat / "unions" / f"{n}.union.npz")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    for k in ("run", "table", "out", "flat"):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--expect-table-sha256", required=True)
    a = p.parse_args(argv)
    try:
        t = load_table(a.table, a.expect_table_sha256)
        declared(t)
        if a.out.exists() or a.flat.exists():
            raise bind139.Refusal(f"{a.out} or {a.flat} exists")
    except (bind139.Refusal, OSError, ValueError) as exc:
        print(json.dumps({"class139": "STOP", "refused": str(exc)}))
        return 2
    v = verify(a.run, t, a.expect_table_sha256)
    if v["verdict"] == "PASS":
        flatten(a.run, t, a.flat)
    with open(a.out, "x") as fh:
        fh.write(json.dumps(v, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"class139": v["verdict"], "members": v["n_members"], "repeats": v["n_repeats"], "failed": len(v["failed"]), "sha256": ec.sha256_file(a.out)}))
    return 0 if v["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
