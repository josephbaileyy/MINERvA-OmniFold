#!/usr/bin/env python3
"""The check of the runs that explain the coverage test at 139.57 MeV (why139.py), and their class verdict.

    class_why139.py --run DIR --name RUN --table F:SHA --list F:SHA --main-class F:SHA --main-run DIR --out NEW.json

RUN is one of the list's: D, A, C, or a second round such as A-g18-more. DIR/why/ holds a folder per node, RUN-0, RUN-1, ..., and RUN-rest-0, ... if some calls had
to be made afterwards. Each has rows.jsonl, one line for every call that ended. A call is checked as a member of the main run is (class139.check_member), but it can
hold several products, and its header must say what was changed. Beyond that:
  4 controls    D's calls in which nothing was changed equal the main run's bit for bit, product and side file, but for the job's own fields. They are checked with
                every RUN. If one differs, nothing of these runs is used
  the others    each product of RUN once, with the kind, the iterations and the seed of the list, and made by the main run's code

CANNOT AUTHORIZE: a reading or a statement about coverage. It prints no value of a product. Exit: 0 PASS, 1 FAIL, 2 refused.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import class139 as c139  # noqa: E402
import class_own139 as co  # noqa: E402
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402
import table139 as t139  # noqa: E402
import why139  # noqa: E402

SCHEMA = "ll5d139-why-class/1"
need = t139.need


def calls_in(s: dict, name: str) -> list[dict]:
    need(name in s["runs"], f"the list has no run {name}")
    return [c for part in s["runs"][name] for c in part]


def controls(s: dict) -> list[dict]:
    return [c for c in calls_in(s, "D") if c["kind"] == "same"]


def rows_of(root: Path, name: str, k: int, t_sha: str, s_sha: str) -> tuple[dict, dict]:
    """(the folder's first line, {call: its line}) of rows.jsonl. A last line that was cut short is no line. No file: the part was cut off before its first."""
    f = root / "rows.jsonl"
    lines = [json.loads(x) for x in f.read_text().split("\n")[:-1]] if f.is_file() else []
    if not lines:
        return {}, {}
    h = lines[0]
    need((h.get("schema"), h.get("pass"), h.get("index"), h.get("table_sha256"), h.get("list_sha256")) == (c139.SCHEMA_RUN, f"why-{name}", k, t_sha, s_sha),
         f"{root.name}: its record is another one's")
    rows = {x["name"]: x for x in lines[1:]}
    need(len(rows) == len(lines) - 1, f"{root.name}: a call is written down twice")
    return h, rows


def folders(why: Path, s: dict, name: str) -> list[tuple[Path, str, int]]:
    """The folders of a run that are there: (folder, the pass's name, its number)."""
    n = len(s["runs"][name])
    return [(why / f"{x}-{k}", x, k) for x in (name, f"{name}-rest") for k in range(n) if (why / f"{x}-{k}").exists()]


def rest_of(why: Path, s: dict, name: str, t_sha: str, s_sha: str) -> list[dict]:
    """The run's calls that did not pass in its own parts: never started, cut off, or crashed after every check had passed. Raises if a call failed in any other
    way. The folders of --rest don't count here, so that its parts share out the same list whenever they start."""
    passed, broken = set(), []
    for root, x, k in [f for f in folders(why, s, name) if f[1] == name]:
        for n, row in rows_of(root, x, k, t_sha, s_sha)[1].items():
            if row["verdict"] == "PASS":
                passed.add(n)
            elif not row.get("may_run_again"):
                broken.append(n)
    need(not broken, f"{len(broken)} calls failed, and may not run again: {broken[:5]}. Stop and ask the director")
    return [c for c in calls_in(s, name) if c["name"] not in passed]


def reads(t: dict, s: dict) -> list[str]:
    """Every file of the main run's folder that the controls are compared with, relative to it."""
    out = set()
    for m in (m for c in controls(s) for m in why139.members(c)):
        k, n = next(i for i, ns in enumerate(t["tasks"]) if m["name"] in ns), m["name"]
        out |= {f"main/task-{k}/launch-run.json", f"main/task-{k}/{n}/{n}.npz", f"main/task-{k}/{n}/ensemble-union/{n}.union.npz"}
    return sorted(out)


def header_of(c: dict) -> dict:
    """What the change must have left in each product's header."""
    out = {"iters": int(c["kind"]) if c["kind"].isdigit() else why139.ITERATIONS, "why139": None if c["kind"] == "same" else c["kind"]}
    return out | ({"draw": None, "universes": []} if c["kind"] == "A" else {})


def check_call(out: Path, c: dict, t: dict, s: dict, t_sha: str, main_run: Path) -> dict:
    """One call's folder: every product and side file, the run record and the markers, each at the digest the others name. Raises on the first thing wrong."""
    ms, tt = why139.members(c), why139.table_for(t, s)
    done_f = c139.only(out.glob("RUN-*.done"), "done markers")
    done, stem = json.loads(done_f.read_text()), done_f.name[:-len(".done")]
    union = {m["name"]: f"ensemble-union/{m['name']}.union.npz" for m in ms}
    record = f"ensemble-union/{stem}.json"
    need(done.get("verdict") == "PASS" and set(done.get("products", {})) == {*(m["product"] for m in ms), *union.values(), record} and done.get("run_record") == record,
         "the done marker names other files")
    for rel, want in done["products"].items():
        need(ec.sha256_file(out / rel) == want, f"{rel} is not at the done marker's sha256")
    need({p.name for p in out.glob("*.npz")} == {m["product"] for m in ms} and
         {f"ensemble-union/{p.name}" for p in (out / "ensemble-union").glob("*.npz")} == set(union.values()), "another product or side file is there")
    after, mine = (json.loads((out / f"{stem}.{x}.json").read_text()) for x in ("l139-after", "why139"))
    need(after.get("pass") is True and after.get("done_sha256") == ec.sha256_file(done_f), "the check of the loaded modules after the run is missing or failed")
    r = json.loads((out / record).read_text())
    need(r.get("verdict") == "PASS" and r.get("definition") == "139" and r.get("refused", "x") is None and r.get("writer_rc") == 0, "the run record is not a PASS at 139")
    b = r.get("binding") or {}
    need((b.get("definition"), b.get("pins_file_sha256"), b.get("declaration_sha256")) == ("139", t["pins"]["sha256"], bind139.DECLARATION_SHA256), "the run had other constants")
    need(r.get("route") == c["route"], f"the run took the route {r.get('route')}, not {c['route']}")
    need(cap.argv_sha256(r["writer_argv"]) == cap.argv_sha256(t139.writer_argv(t["world"], why139.as_member(c), "/out")), "the run had another command than the list's")
    need((r.get("roster_sha256"), r.get("input_manifest_sha256")) == (tt["roster_sha256"], t["world"]["inputs"]["sha256"]), "the run had another roster or input manifest")
    want = {"schema": why139.SCHEMA_RUN, "done": done_f.name, "done_sha256": ec.sha256_file(done_f), "kind": c["kind"], "items": c["items"]}
    wrong = [k for k, x in want.items() if mine.get(k) != x]
    need(not wrong, f"the call's own record has other values of {wrong}")
    products, unions = {}, {}
    for m in ms:
        side = [x for x in r.get("side_files") or [] if x.get("product") == m["product"]]
        need(len(side) == 1 and all((side[0]["controls"].get(k) or {}).get("pass") is True for k in (*c139.RESULT, *c139.TRUTH)),
             f"{m['name']}: a control of the side file is missing or failed")
        _, p = ec.read_npz_hashed(out / m["product"])
        _, u = ec.read_npz_hashed(out / union[m["name"]])
        pm, um = json.loads(str(p["meta"])), json.loads(str(u["meta"]))
        head = {**c139.expected_meta(m), **header_of(c), "input_npz_sha256": t["input_npz_sha256"], "pins_sha256": t["world"]["pins"]["sha256"]}
        wrong = [k for k, x in head.items() if pm.get(k) != x]
        need(not wrong, f"{m['name']}: the product's header has other values of {wrong}")
        need(um.get("definition") == "139", f"{m['name']}: the side file is not at 139")
        ec.check_product_link(um, p)
        if c["kind"] == "same":
            need(c139.compared(co.original(main_run, t, t_sha, m["name"])[0], out, m) is True, f"STOP: the control {m['name']} differs from the main run")
        products[m["product"]], unions[m["product"]] = done["products"][m["product"]], done["products"][union[m["name"]]]
    return {"products": products, "unions": unions, "node": r.get("node"), "slurm_job": r.get("slurm_job"), "why139_sha256": mine.get("why139_sha256"),
            "code": {"code_sha256": r["code_sha256"], "ll5d139_code_sha256": r["ll5d139_code_sha256"], "fixval_code_sha256": r.get("fixval_code_sha256")}}


def verify(run: Path, name: str, main_run: Path, t: dict, t_sha: str, s: dict, s_sha: str, code: dict) -> tuple[dict, list[str]]:
    """Every call of the run, and D's controls."""
    todo = {c["name"]: c for c in [*controls(s), *calls_in(s, name)]}
    done, failed = {}, []
    for root, x, k in {str(f[0]): f for n in ("D", name) for f in folders(run / "why", s, n)}.values():
        try:
            rec, rows = rows_of(root, x, k, t_sha, s_sha)
        except c139.BROKEN as exc:
            failed.append(f"{type(exc).__name__}: {exc}"[:400])
            continue
        for n, row in rows.items():
            if n not in todo:
                if name != "D" and x.startswith("D"):
                    continue                                        # D's other calls are checked with D
                failed.append(f"{root.name} {n}: it isn't one of the calls")
                continue
            if row["verdict"] != "PASS":
                if not row.get("may_run_again"):
                    failed.append(f"{root.name} {n}: {row.get('why')}"[:400])
                continue
            try:
                need(n not in done, "it passed twice")
                got = check_call(root / n, todo[n], t, s, t_sha, main_run)
                need((got["node"], got["slurm_job"]) == (rec["node"], rec["slurm_job"]), "it ran on another node or in another job than its record says")
                need(got["code"] == code, "it ran with other code than the main run")
                need((got["products"], got["unions"]) == (row["products"], row["unions"]), "its files are not the ones checked on the node")
                done[n] = {**got, "folder": f"why/{root.name}/{n}"}
            except c139.BROKEN as exc:
                failed.append(f"{root.name} {n}: {type(exc).__name__}: {exc}"[:400])
    if missing := [n for n in todo if n not in done]:
        failed.append(f"{len(missing)} calls have not passed: {missing[:5]}")
    if len({x["why139_sha256"] for x in done.values()}) > 1:
        failed.append("the calls had different versions of why139.py")
    return done, failed


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    named = lambda x: (Path(x.rpartition(":")[0]), x.rpartition(":")[2])  # noqa: E731
    for k in ("table", "list", "main-class"):
        p.add_argument(f"--{k}", type=named, required=True)
    for k in ("run", "main-run", "out"):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--name", required=True)
    a = p.parse_args(argv)
    try:
        t = c139.load_table(*a.table)
        c139.declared(t)
        s = why139.read_list(*a.list, t, a.table[1])
        calls_in(s, a.name)
        raw = a.main_class[0].read_bytes()
        old = json.loads(raw)
        need(ec.sha256_bytes(raw) == a.main_class[1] and (old.get("schema"), old.get("verdict"), old.get("table_sha256"), "own_weights" in old) ==
             (c139.SCHEMA, "PASS", a.table[1], False), "the class verdict given is not the main run's PASS")
        need(not a.out.exists(), f"{a.out} exists")
    except c139.BROKEN as exc:
        print(json.dumps({"class_why139": "STOP", "refused": str(exc)}))
        return 2
    done, failed = verify(a.run, a.name, a.main_run, t, a.table[1], s, a.list[1], old["code"])
    kinds = {c["name"]: c for c in [*controls(s), *calls_in(s, a.name)]}
    v = {"schema": SCHEMA, "definition": "139", "run": a.name, "verdict": "FAIL" if failed else "PASS", "failed": failed, "table_sha256": a.table[1], "list_sha256": a.list[1],
         "main_class_sha256": a.main_class[1], "code": old["code"], "verifier_sha256": ec.sha256_file(Path(__file__)),
         "calls": {n: {"kind": kinds[n]["kind"], "truth": kinds[n]["truth"], "folder": x["folder"], "products": x["products"], "unions": x["unions"]} for n, x in done.items()},
         "controls_equal": sum(kinds[n]["kind"] == "same" for n in done)}
    with open(a.out, "x") as fh:
        fh.write(json.dumps(v, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"class_why139": v["verdict"], "run": a.name, "products": sum(len(x["products"]) for n, x in done.items() if kinds[n]["kind"] != "same"),
                      "controls_equal": v["controls_equal"], "failed": len(failed), "sha256": ec.sha256_file(a.out)}))
    return 0 if v["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
