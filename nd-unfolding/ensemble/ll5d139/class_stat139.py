#!/usr/bin/env python3
"""The check of the new statistical replicas (stat139.py), and their class verdict.

    class_stat139.py --run DIR --table F:SHA --list F:SHA --main-class F:SHA --main-run DIR --out NEW.json --flat NEW_DIR

DIR/stat/ holds the folders trial-0, all-0 to all-11, and rest-0, rest-1, ... if some calls had to be made afterwards. Each has rows.jsonl, where the node's driver
wrote one line for every call that ended; so a part that was cut off keeps the calls that had ended. A call is checked as a member of the main run is
(class139.check_member), but it holds several products. Beyond that:
  8 controls    replicas 1 to 4 of either tune equal the main run's bit for bit, product and side file, but for the job's own fields. If one differs, the old
                and the new replicas are not mixed, and nothing here is used (DECLARATION JOINT205-139, section 1)
  3,900 others  numbers 51 to 2,000 of either tune, each once, each with the seeds that LL5D's rule gives its number, all made by the main run's code
The verdict lists the 3,900 new products. The 50 old ones per tune stay the main run's.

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
import stat139  # noqa: E402
import table139 as t139  # noqa: E402

SCHEMA = "ll5d139-stat-class/1"
need = t139.need


def calls_of(s: dict, step: str, k: int) -> list[dict]:
    """One node's calls: the trial's, or task k's."""
    return s["trial"] if step == "trial" else s["tasks"][k]


def rows_of(root: Path, step: str, k: int, t_sha: str, s_sha: str) -> tuple[dict, dict]:
    """(the folder's first line, {call: its line}) of rows.jsonl. A last line that was cut short is no line. No file: the part was cut off before its first."""
    f = root / "rows.jsonl"
    lines = [json.loads(x) for x in f.read_text().split("\n")[:-1]] if f.is_file() else []
    if not lines:
        return {}, {}
    h = lines[0]
    need((h.get("schema"), h.get("pass"), h.get("index"), h.get("table_sha256"), h.get("list_sha256")) == (c139.SCHEMA_RUN, f"stat-{step}", k, t_sha, s_sha),
         "its record is another one's")
    rows = {x["name"]: x for x in lines[1:]}
    need(len(rows) == len(lines) - 1, "a call is written down twice")
    return h, rows


def rest_of(stat: Path, s: dict, t_sha: str, s_sha: str) -> list[dict]:
    """The calls that have not passed in the trial or in `all`, in the list's order: never started, cut off, or crashed after every check had passed. Raises if a
    call failed in any other way."""
    passed, broken = set(), []
    for step, k in [("trial", 0), *(("all", k) for k in range(len(s["tasks"])))]:
        for n, x in rows_of(stat / f"{step}-{k}", step, k, t_sha, s_sha)[1].items():
            if x["verdict"] == "PASS":
                passed.add(n)
            elif not x.get("may_run_again"):
                broken.append(n)
    need(not broken, f"{len(broken)} calls failed, and may not run again: {broken[:5]}. Stop and ask the director")
    return [c for x in (s["trial"], *s["tasks"]) for c in x if c["name"] not in passed]


def is_control(c: dict) -> bool:
    return c["items"] == list(stat139.CONTROLS)


def reads(t: dict) -> list[str]:
    """Every file of the main run's folder that the controls are compared with, relative to it."""
    out = set()
    for tune in stat139.TUNES:
        for m in stat139.members(stat139.call(tune, stat139.CONTROLS)):
            k, n = next(i for i, ns in enumerate(t["tasks"]) if m["name"] in ns), m["name"]
            out |= {f"main/task-{k}/launch-run.json", f"main/task-{k}/{n}/{n}.npz", f"main/task-{k}/{n}/ensemble-union/{n}.union.npz"}
    return sorted(out)


def check_call(out: Path, c: dict, t: dict, s: dict, t_sha: str, main_run: Path) -> dict:
    """One call's folder: every replica's product and side file, the run record and the markers, each at the digest the others name. Raises on the first
    thing wrong."""
    ms, tt = stat139.members(c), stat139.table_for(t, s)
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
    after, mine = (json.loads((out / f"{stem}.{x}.json").read_text()) for x in ("l139-after", "stat139"))
    need(after.get("pass") is True and after.get("done_sha256") == ec.sha256_file(done_f), "the check of the loaded modules after the run is missing or failed")
    r = json.loads((out / record).read_text())
    need(r.get("verdict") == "PASS" and r.get("definition") == "139" and r.get("refused", "x") is None and r.get("writer_rc") == 0, "the run record is not a PASS at 139")
    b = r.get("binding") or {}
    need((b.get("definition"), b.get("pins_file_sha256"), b.get("declaration_sha256")) == ("139", t["pins"]["sha256"], bind139.DECLARATION_SHA256), "the run had other constants")
    need(r.get("route") == c["route"], f"the run took the route {r.get('route')}, not {c['route']}")
    need(cap.argv_sha256(r["writer_argv"]) == cap.argv_sha256(t139.writer_argv(t["world"], stat139.as_member(c), "/out")), "the run had another command than the list's")
    need((r.get("roster_sha256"), r.get("input_manifest_sha256")) == (tt["roster_sha256"], t["world"]["inputs"]["sha256"]), "the run had another roster or input manifest")
    need((r.get("a2") or {}).get("override") is (not is_control(c)) and (r.get("stat_meta") or {}).get("pass") is True, "the replicas' numbers or seeds didn't pass in the run")
    first = {"truth": c["truth"], "role": "stat", "item": "1"}
    want = {"schema": stat139.SCHEMA_RUN, "done": done_f.name, "done_sha256": ec.sha256_file(done_f), "items": c["items"], "base_roster_sha256": t["roster_sha256"],
            "reference_argv_sha256": cap.argv_sha256(t139.writer_argv(t["world"], first, "/out"))}
    wrong = [k for k, x in want.items() if mine.get(k) != x]
    need(not wrong, f"the call's own record has other values of {wrong}")
    products, unions = {}, {}
    for m in ms:
        side = [x for x in r.get("side_files") or [] if x.get("product") == m["product"]]
        need(len(side) == 1 and all((side[0]["controls"].get(k) or {}).get("pass") is True for k in c139.RESULT), f"{m['name']}: a control of the side file is missing or failed")
        _, p = ec.read_npz_hashed(out / m["product"])
        _, u = ec.read_npz_hashed(out / union[m["name"]])
        pm, um = json.loads(str(p["meta"])), json.loads(str(u["meta"]))
        wrong = [k for k, x in {**c139.expected_meta(m), "input_npz_sha256": t["input_npz_sha256"], "pins_sha256": t["world"]["pins"]["sha256"]}.items() if pm.get(k) != x]
        need(not wrong, f"{m['name']}: the product's header has other values of {wrong}")
        need(um.get("definition") == "139", f"{m['name']}: the side file is not at 139")
        ec.check_product_link(um, p)
        if is_control(c):
            need(c139.compared(co.original(main_run, t, t_sha, m["name"])[0], out, m) is True, f"STOP: the control {m['name']} differs from the main run")
        products[m["product"]], unions[m["product"]] = done["products"][m["product"]], done["products"][union[m["name"]]]
    return {"products": products, "unions": unions, "node": r.get("node"), "slurm_job": r.get("slurm_job"), "stat139_sha256": mine.get("stat139_sha256"),
            "code": {"code_sha256": r["code_sha256"], "ll5d139_code_sha256": r["ll5d139_code_sha256"], "fixval_code_sha256": r.get("fixval_code_sha256")}}


def verify(run: Path, main_run: Path, t: dict, t_sha: str, s: dict, s_sha: str, code: dict) -> tuple[dict, list[str]]:
    todo = {c["name"]: c for x in (s["trial"], *s["tasks"]) for c in x}
    done, failed, roots = {}, [], set()
    for step, k in [("trial", 0), *((x, k) for x in ("all", "rest") for k in range(len(s["tasks"])))]:
        root = run / "stat" / f"{step}-{k}"
        if not root.exists():
            continue                                                # its calls are missing then, if no other folder has them
        roots.add(root.name)
        try:
            rec, rows = rows_of(root, step, k, t_sha, s_sha)
            need(step == "rest" or set(rows) <= {c["name"] for c in calls_of(s, step, k)}, "its calls are not this node's")
        except c139.BROKEN as exc:
            failed.append(f"{root.name}: {type(exc).__name__}: {exc}"[:400])
            continue
        for n, x in rows.items():
            if x["verdict"] != "PASS":
                if not x.get("may_run_again"):
                    failed.append(f"{root.name} {n}: {x.get('why')}"[:400])
                continue
            try:
                need(n in todo and n not in done, "it isn't one of the calls, or it passed twice")
                got = check_call(root / n, todo[n], t, s, t_sha, main_run)
                need((got["node"], got["slurm_job"]) == (rec["node"], rec["slurm_job"]), "it ran on another node or in another job than its record says")
                need(got["code"] == code, "it ran with other code than the main run")
                need((got["products"], got["unions"]) == (x["products"], x["unions"]), "its files are not the ones checked on the node")
                done[n] = {**got, "root": root}
            except c139.BROKEN as exc:
                failed.append(f"{root.name} {n}: {type(exc).__name__}: {exc}"[:400])
    if missing := [n for n in todo if n not in done]:
        failed.append(f"{len(missing)} calls have not passed: {missing[:5]}")
    if stray := sorted(p.name for p in (run / "stat").glob("*") if p.name not in roots):
        failed.append(f"folders that this check doesn't know: {stray[:5]}")
    if len({x["stat139_sha256"] for x in done.values()}) > 1:
        failed.append("the calls had different versions of stat139.py")
    return done, failed


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    named = lambda x: (Path(x.rpartition(":")[0]), x.rpartition(":")[2])  # noqa: E731
    for k in ("table", "list", "main-class"):
        p.add_argument(f"--{k}", type=named, required=True)
    for k in ("run", "main-run", "out", "flat"):
        p.add_argument(f"--{k}", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        t = c139.load_table(*a.table)
        c139.declared(t)
        s = stat139.read_list(*a.list, t, a.table[1])
        raw = a.main_class[0].read_bytes()
        old = json.loads(raw)
        need(ec.sha256_bytes(raw) == a.main_class[1] and (old.get("schema"), old.get("verdict"), old.get("table_sha256"), "own_weights" in old) ==
             (c139.SCHEMA, "PASS", a.table[1], False), "the class verdict given is not the main run's PASS")
        need(not a.out.exists() and not a.flat.exists(), f"{a.out} or {a.flat} exists")
    except c139.BROKEN as exc:
        print(json.dumps({"class_stat139": "STOP", "refused": str(exc)}))
        return 2
    done, failed = verify(a.run, a.main_run, t, a.table[1], s, a.list[1], old["code"])
    new = [x for n, x in done.items() if not n.endswith(f"-{stat139.CONTROLS[0]}-{stat139.CONTROLS[-1]}")]
    v = {"schema": SCHEMA, "definition": "139", "verdict": "PASS", "failed": failed, "table_sha256": a.table[1], "list_sha256": a.list[1], "main_class_sha256": a.main_class[1],
         "products": {k: y for x in new for k, y in x["products"].items()}, "unions": {k: y for x in new for k, y in x["unions"].items()}, "code": old["code"],
         "controls_equal": sum(len(x["products"]) for x in done.values()) - sum(len(x["products"]) for x in new), "verifier_sha256": ec.sha256_file(Path(__file__))}
    want = {f"ll5d_{x}_stat_{b}.npz" for x in stat139.TUNES for b in range(stat139.OLD + 1, stat139.LAST + 1)}
    if not failed and (set(v["products"]) != want or set(v["unions"]) != want or v["controls_equal"] != 2 * len(stat139.CONTROLS)):
        failed.append(f"{len(v['products'])} new replicas and {v['controls_equal']} controls, not {len(want)} and {2 * len(stat139.CONTROLS)}")
    if not failed:
        for d in ("unfolds", "unions"):
            (a.flat / d).mkdir(parents=True)
        for n, x in done.items():
            for q in x["products"] if x in new else ():
                stem = q[:-len(".npz")]
                os.link(x["root"] / n / q, a.flat / "unfolds" / q)
                os.link(x["root"] / n / "ensemble-union" / f"{stem}.union.npz", a.flat / "unions" / f"{stem}.union.npz")
    v["verdict"] = "FAIL" if failed else "PASS"
    with open(a.out, "x") as fh:
        fh.write(json.dumps(v, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"class_stat139": v["verdict"], "replicas": len(v["products"]), "controls_equal": v["controls_equal"], "failed": len(failed), "sha256": ec.sha256_file(a.out)}))
    return 0 if v["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
