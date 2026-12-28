#!/usr/bin/env python3
"""The check of LL5D-139's repeated blocks (own139.py), and the class verdict that puts them in the place of the old ones.

    class_own139.py --run DIR --table F:SHA --own F:SHA --old-class F:SHA --old-run DIR --old-flat DIR --out NEW.json --flat NEW_DIR

DIR/own/ holds the folders trial-0 and all-0 to all-3, and again-0 if a run had to be made again. The main run's files are DIR of --old-run and --old-flat.

Every one of the 350 runs is checked as the main run's members were (class139.check_member), and compared with the main run's block of the same name:
  32 controls   16 detector variations, and 2 x 8 whose missed events carry the central weight anyway: product and side file equal to the main run's, bit
                for bit but for the job's own fields. If one differs, nothing is used
  318 others    the product must differ from the main run's: one that equals it didn't get its new weights
Then --out is a class verdict of 1,060 members in class139's own form, so that the grading programs take it unchanged: 334 blocks from here (the 16 with
central weights among them), 726 members from the main run. Its ``own_weights`` says so. The 265 repeats it counts are the main run's.

CANNOT AUTHORIZE: a grade or a statement about coverage. It prints no value of a product. Exit: 0 PASS, 1 FAIL, 2 refused.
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
import ensemble_common as ec  # noqa: E402
import own139  # noqa: E402

PARTS = 4
#: one node, first: both kinds of control and changed weights, at both tunes
TRIAL = [f"ll5d_{t}_block_{u}" for t, us in (("g18", ("Flux_0", "GEANT_Neutron_0", "EtaNCEL_0", "MaRES_0")),
                                             ("ar23", ("Flux_0", "MinosEfficiency_0", "EtaNCEL_0", "2p2h_0"))) for u in us]
need = own139.need


def wanted(t: dict, own: dict) -> dict:
    """The 350 members to be run, by name, in the table's order."""
    out = {m["name"]: m for m in t["members"] if m["role"] == "block"}
    need(len(out) == 350 and {m["item"] for m in out.values()} == set(own["universes"]), "the list's variations are not the table's blocks")
    need(set(TRIAL) <= set(out), "the trial's runs are not among the table's blocks")
    return out


def share(t: dict, own: dict, step: str, k: int) -> list[str]:
    """The runs of one node: ``trial``, or part k of ``all``."""
    names = list(wanted(t, own))
    return list(TRIAL) if step == "trial" else [n for n in names if n not in TRIAL][k::PARTS]


def original(run: Path, t: dict, t_sha: str, name: str) -> tuple[Path, dict]:
    """The main run's folder of this block, with its files at the sums in its task's record."""
    k = next(i for i, ns in enumerate(t["tasks"]) if name in ns)
    root = run / "main" / f"task-{k}"
    rec = c139.record_of(root, t_sha, "main", k)["members"][name]
    d = root / name
    for f, key in ((d / f"{name}.npz", "product_sha256"), (d / "ensemble-union" / f"{name}.union.npz", "union_sha256")):
        need(ec.sha256_file(f) == rec[key], f"the main run's {f.name} is not at its record's sha256")
    return d, rec


def reads(t: dict, own: dict) -> list[str]:
    """Every file of the main run's folder that ``original`` and ``check_run`` open, relative to it."""
    todo, out = wanted(t, own), set()
    for k, names in enumerate(t["tasks"]):
        for n in names:
            if n in todo:
                out |= {f"main/task-{k}/launch-run.json", f"main/task-{k}/{n}/{n}.npz", f"main/task-{k}/{n}/ensemble-union/{n}.union.npz"}
    return sorted(out)


def check_run(out: Path, m: dict, t: dict, own: dict, own_sha: str, old: Path) -> dict:
    """One repeated block. ``old``: the main run's folder of the same block. Raises on the first thing wrong."""
    got = c139.check_member(out, m, t)
    r = json.loads(c139.only(out.glob("RUN-*.own139.json"), "records of the weights").read_text())
    done = c139.only(out.glob("RUN-*.done"), "done markers")
    x = own["universes"][m["item"]]
    want = {"schema": own139.SCHEMA_RUN, "done": done.name, "done_sha256": ec.sha256_file(done), "list_sha256": own_sha, "map_sha256": own["map"]["sha256"],
            "universe": m["item"], **x}
    wrong = [k for k, v in want.items() if r.get(k) != v]
    need(not wrong and (r["changed_events"] > 0) == (x["kind"] == "own"), f"the record of the weights has other values of {wrong or 'changed_events'}")
    equal = c139.compared(old, out, m)
    if x["kind"] == "own":
        need(equal is False, "STOP: the weights changed and the result is the main run's")
    else:
        need(equal is True, "STOP: a control differs from the main run")
    return {**got, "kind": x["kind"], "own139_sha256": r["own139_sha256"]}


def verify(run: Path, old_run: Path, t: dict, t_sha: str, own: dict, own_sha: str, code: dict) -> tuple[dict, list[str]]:
    todo, done, failed, roots = wanted(t, own), {}, [], {}
    for step, k in [("trial", 0), *(("all", k) for k in range(PARTS)), ("again", 0)]:
        root = run / "own" / f"{step}-{k}"
        if step == "again" and not root.exists():
            continue
        roots[root.name] = root
        try:
            rec = json.loads((root / "launch-run.json").read_text())
            need((rec.get("schema"), rec.get("pass"), rec.get("index"), rec.get("table_sha256"), rec.get("own_sha256")) ==
                 (c139.SCHEMA_RUN, f"own-{step}", k, t_sha, own_sha), "its record is another one's")
            names = list(rec["members"])
            need(step == "again" or sorted(names) == sorted(share(t, own, step, k)), "its runs are not this part's")
        except c139.BROKEN as exc:
            failed.append(f"{root.name}: {type(exc).__name__}: {exc}"[:400])
            continue
        for n in names:
            x = rec["members"][n]
            if x["verdict"] != "PASS":
                if step == "again" or not x.get("may_run_again"):
                    failed.append(f"{root.name} {n}: {x.get('why')}"[:400])
                continue
            try:
                need(n in todo and n not in done, "it isn't one of the blocks, or it passed twice")
                got = check_run(root / n, todo[n], t, own, own_sha, original(old_run, t, t_sha, n)[0])
                need((got["node"], got["slurm_job"]) == (rec["node"], rec["slurm_job"]), "it ran on another node or in another job than its record says")
                need(got["code"] == code, "it ran with other code than the main run")
                need((got["product_sha256"], got["union_sha256"]) == (x["product_sha256"], x["union_sha256"]), "its files are not the ones checked on the node")
                done[n] = {**got, "root": root}
            except c139.BROKEN as exc:
                failed.append(f"{root.name} {n}: {type(exc).__name__}: {exc}"[:400])
    if missing := [n for n in todo if n not in done]:
        failed.append(f"{len(missing)} blocks have no passed run: {missing[:5]}")
    if stray := sorted(p.name for p in (run / "own").glob("*") if p.name not in roots):
        failed.append(f"folders that this check doesn't know: {stray[:5]}")
    if len({x["own139_sha256"] for x in done.values()}) > 1:
        failed.append("the runs had different versions of own139.py")
    return done, failed


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    named = lambda s: (Path(s.rpartition(":")[0]), s.rpartition(":")[2])  # noqa: E731
    for k in ("table", "own", "old-class"):
        p.add_argument(f"--{k}", type=named, required=True)
    for k in ("run", "old-run", "old-flat", "out", "flat"):
        p.add_argument(f"--{k}", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        t = c139.load_table(*a.table)
        c139.declared(t)
        own = own139.read_list(a.own[0].read_bytes(), a.own[1])
        raw = a.old_class[0].read_bytes()
        old = json.loads(raw)
        need(ec.sha256_bytes(raw) == a.old_class[1] and (old.get("schema"), old.get("verdict"), old.get("table_sha256"), old.get("n_members"), "own_weights" in old) ==
             (c139.SCHEMA, "PASS", a.table[1], len(t["members"]), False), "the old class verdict is not the main run's PASS")
        need(not a.out.exists() and not a.flat.exists(), f"{a.out} or {a.flat} exists")
    except c139.BROKEN as exc:
        print(json.dumps({"class_own139": "STOP", "refused": str(exc)}))
        return 2
    done, failed = verify(a.run, a.old_run, t, a.table[1], own, a.own[1], old["code"])
    new = {n: x for n, x in done.items() if x["kind"] != "detector"}
    if not failed and len(new) != 334:
        failed.append(f"{len(new)} new blocks, not 334")
    v = {**old, "verdict": "FAIL" if failed else "PASS", "failed": failed, "own_weights": {
        "old_class_sha256": a.old_class[1], "list_sha256": a.own[1], "map_sha256": own["map"]["sha256"], "replaced": len(new),
        "controls_equal": sum(x["kind"] != "own" for x in done.values()), "repeats": "the main run's; no repeated block has a repeat of its own",
        "verifier_sha256": ec.sha256_file(Path(__file__))}}
    if not failed:
        v["products"] = {**old["products"], **{f"{n}.npz": x["product_sha256"] for n, x in new.items()}}
        v["unions"] = {**old["unions"], **{f"{n}.npz": x["union_sha256"] for n, x in new.items()}}
        for d in ("unfolds", "unions"):
            (a.flat / d).mkdir(parents=True)
        for m in t["members"]:
            n = m["name"]
            src = (new[n]["root"] / n / f"{n}.npz", new[n]["root"] / n / "ensemble-union" / f"{n}.union.npz") if n in new else \
                (a.old_flat / "unfolds" / f"{n}.npz", a.old_flat / "unions" / f"{n}.union.npz")
            os.link(src[0], a.flat / "unfolds" / f"{n}.npz")
            os.link(src[1], a.flat / "unions" / f"{n}.union.npz")
        bad = [n for d, k, end in (("unfolds", "products", ".npz"), ("unions", "unions", ".union.npz")) for n in v[k]
               if ec.sha256_file(a.flat / d / (n[:-len(".npz")] + end)) != v[k][n]]
        if bad:
            v.update(verdict="FAIL", failed=[f"{len(bad)} files in the new folder are not at their sha256: {bad[:3]}"])
    with open(a.out, "x") as fh:
        fh.write(json.dumps(v, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"class_own139": v["verdict"], "replaced": len(new), "controls_equal": v["own_weights"]["controls_equal"], "failed": len(v["failed"]),
                      "sha256": ec.sha256_file(a.out)}))
    return 0 if v["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
