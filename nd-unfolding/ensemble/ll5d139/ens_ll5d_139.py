#!/usr/bin/env python3
"""LL5D-139's unfolds: ``ens_ll5d_b.run`` unchanged, with the 139 constants installed (bind139.py) and its own run mode.

    ens_ll5d_139.py run --producer-repo M' --pins F --expect-pins-sha256 H --input-manifest F --expect-input-manifest-sha256 H
        --roster F --expect-roster-sha256 H --dir-census F --expect-dir-census-sha256 H -- unfold <ll5d_b's argv>
    ens_ll5d_139.py proof --producer-repo M'

THE ROUTE is the one the member's kind took at 135 (``ens_ll5d_cbind.fix_reaches``): a pseudo-experiment, a statistical
replica and the control setA_b1 run inside the completeness fix's swap (``fixval_core.forwarding``); a central, a seed
check, a block, a clipmean and the other three controls run plain. One call holds one route only.

THE PROOF OF THE CODE (approved by tier3-design, 2026-12-23). There is no 135 reference at 139, so the unfolding code is
proven by LL5D's own class verdicts, which covered every kind this run has. ``class_proof`` refuses unless:
* both committed verdicts are the pinned bytes, PASS, at producer commit M', with one and the same set of code digests;
* every file they record, and ens_ll5d_cbind.py, is that digest in this checkout;
* the producer checkout is M', clean (``ens_ll5d_cbind.deploy_delta``), and every module loaded from it, before and after
  the writer, is M's own (``loaded_delta``). The verdicts don't name the unfolding modules themselves; this check does.

MEASURES, when run: one invocation's products, side files and run record. CANNOT AUTHORIZE: a job, a grade, a coverage
statement.
"""
from __future__ import annotations

import contextlib
import json
import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ENS = _HERE.parent
for _p in (_HERE, _ENS / "fixval", _ENS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import bind139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ens_ll5d_b as eb  # noqa: E402
import ens_ll5d_cbind as cb  # noqa: E402
import ensemble_common as ec  # noqa: E402
import fixval_core as fv  # noqa: E402

RC_STOP = eb.RC_STOP
MODE = "ll5d-139"
SCHEMA_AFTER = "ll5d139-after/1"
REPO = _HERE.parents[2]
_E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
#: the two class verdicts: 5 + 1,657 members, LL5D's whole item list
VERDICTS = {
    "validation": (f"{_E}/ll5d-launch-run-20261213/class-verdict.json", 5),
    "rerun": (f"{_E}/ll5d-launch-run-20261217/class-verdict.json", 1657),
}
VERDICT_SHA256 = {
    "validation": "646450bee75c33cc6dbaf1bc2e6c086a5c0b87b2646eac3746171b089cf08f12",
    "rerun": "a2bfeb1f48ae477cf97cf3a07a596228715f6d82bd1300b6481d22b1b7867762",
}
CBIND = "nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py"
N_CODE = 11
OPTS = ("--producer-repo", "--pins", "--expect-pins-sha256", "--input-manifest", "--expect-input-manifest-sha256",
        "--roster", "--expect-roster-sha256", "--dir-census", "--expect-dir-census-sha256")
USAGE = "run " + " ".join(f"{o} V" for o in OPTS) + " -- unfold <ll5d_b argv> | proof --producer-repo DIR"
STOPS = (*cap.STOP_ERRORS, bind139.Refusal)


# ------------------------------------------------------------------------------------------ the proof of the code


def verdicts(repo: Path = REPO) -> dict:
    """The two committed class verdicts, and the wrapper's files at the digests they record."""
    docs = {}
    for name, (rel, n) in VERDICTS.items():
        raw = (Path(repo) / rel).read_bytes()
        if ec.sha256_bytes(raw) != VERDICT_SHA256[name]:
            raise ec.Refused(f"the {name} class verdict {rel} is not the pinned bytes")
        v = json.loads(raw)
        if (v.get("schema"), v.get("set"), v.get("verdict"), v.get("n_members")) != ("ensemble-ll5d-class/1", name, "PASS", n) \
                or v.get("failed"):
            raise ec.Refused(f"the {name} class verdict is not a PASS of its {n} members")
        if v.get("producer_commit") != bind139.MPRIME:
            raise ec.Refused(f"the {name} class verdict is at {v.get('producer_commit')}, not M' {bind139.MPRIME}")
        docs[name] = v
    a, b = docs["validation"], docs["rerun"]
    if a["code"] != b["code"] or a["cbind_sha256"] != b["cbind_sha256"] or len(a["code"]) != N_CODE \
            or len(a["cbind_sha256"]) != 1:
        raise ec.Refused(f"the two class verdicts do not record one and the same {N_CODE} code digests and cbind digest")
    want = {**a["code"], CBIND: a["cbind_sha256"][0]}
    differ = {rel: ec.sha256_file(Path(repo) / rel) for rel in want}
    differ = {rel: h for rel, h in differ.items() if h != want[rel]}
    if differ:
        raise ec.Refused(f"this checkout's code is not what the class verdicts proved: {json.dumps(differ, sort_keys=True)}")
    return {"verdicts": dict(VERDICT_SHA256), "producer_commit": bind139.MPRIME, "code": want}


def class_proof(producer_repo: Path, repo: Path = REPO) -> dict:
    out = verdicts(repo)
    if cb.MPRIME != bind139.MPRIME:
        raise ec.Refused("ens_ll5d_cbind's M' is not this test's")
    return {"pass": True, "mode": MODE, **out, "deploy": cb.deploy_delta(Path(producer_repo))}


# -------------------------------------------------------------------------------------------------- the run mode


class Mode139(cap.RunMode):
    """``ens_capture.RunMode``'s reference-free mode at 139, with ``class_proof`` in place of C-SAMECODE."""

    def __init__(self, opts: dict, *, role: str):
        super().__init__(dict(opts, reference_free=True, definition="139"), [], writer=eb.WRITER, role=role)
        self.loaded = self.bound = self.route = None

    def _guard(self, deploy_root, code_sha256, writer_argv, expected):
        cap.check_product_names(expected)
        a = eb.parse_writer_argv(writer_argv)
        if a.role != self.role:
            raise ec.Refused(f"the writer's --role {a.role!r} is not the mode's {self.role!r}")
        self.route = route_of(a.role, a.item_list)
        raw = cap._pinned(self.opts["roster"], self.opts["expect_roster_sha256"], "the frozen roster")
        sha = cap.argv_sha256(writer_argv)
        self.rows = [ec.roster_row(raw, "139", self.writer, n[:-len(".npz")], sha) for n in expected]
        classes = {r["class"] for r in self.rows}
        if len(classes) != 1:
            raise ec.Refused(f"one invocation's products are rostered in {len(classes)} classes")
        self.klass = classes.pop()
        cap.check_class(self.klass, self.writer)
        return class_proof(deploy_root)

    def pinned_code(self) -> dict:
        """No per-file pins from a reference: every loaded module is held to M' by ``loaded``."""
        return {}

    def record(self) -> dict:
        rec = super().record()
        rec.update(mode=MODE, route=self.route, binding=self.bound, loaded_delta=self.loaded,
                   fixval_code_sha256=fv.fixval_code_digests(),
                   completeness_forwarding=fv.FORWARDING if self.route == "fix" else None)
        rec["ll5d139_code_sha256"] = code_digests()
        return rec


def code_digests() -> dict:
    return {p.name: ec.sha256_file(p) for p in (Path(__file__).resolve(), Path(bind139.__file__).resolve())}


def route_of(role: str, items: list[str]) -> str:
    """``fix`` or ``plain``: the 135 split of the kinds. A call that mixes the two is refused."""
    routes = {"fix" if cb.fix_reaches(role, it) else "plain" for it in items}
    if len(routes) != 1:
        raise ec.Refused(f"{role} {items}: one call holds members of one route only")
    return routes.pop()


def split_args(rest: list[str]) -> tuple[dict, list[str]]:
    if "--" not in rest:
        raise ValueError("no --")
    k = rest.index("--")
    head, wargv, opts = rest[:k], rest[k + 1:], {}
    if len(head) % 2:
        raise ValueError("an option has no value")
    for o, v in zip(head[::2], head[1::2]):
        if o not in OPTS:
            raise ValueError(f"unknown run option {o}")
        if o in opts:
            raise ValueError(f"{o} given twice")
        opts[o] = v
    missing = [o for o in OPTS if o not in opts]
    if missing:
        raise ValueError(f"missing {' '.join(missing)}")
    return {o.lstrip("-").replace("-", "_"): v for o, v in opts.items()}, wargv


def loaded(mods: dict) -> dict:
    """Every module loaded by now that has a producer module's name is the producer checkout's, at M's own bytes."""
    o = cap.module_origins(mods["_producer_dirs"], {})
    rec = cb.loaded_delta(mods["_producer_root"], o["origins"])
    rec["not_from_producer"] = o["not_from_producer"]
    rec["pass"] = bool(rec["pass"] and o["pass"])
    return rec


def load(producer_repo: Path) -> tuple[dict, dict]:
    """The writer modules from the producer checkout, and ``loaded``'s record of them."""
    mods = eb.load_modules(Path(producer_repo), pinned={})
    import ll5d_ctl  # noqa: F401  (bind139 sets its references; loaded here so that ``loaded`` covers it)
    rec = loaded(mods)
    if not rec["pass"]:
        raise ec.Refused(f"loaded modules: {json.dumps(rec)[:1500]}")
    return mods, rec


def write_after(out: Path, after: dict) -> None:
    """Beside this process's done marker: the check of the loaded modules, repeated after the writer."""
    for done in sorted(out.glob(f"RUN-*-{os.getpid()}.done")):
        ec.write_json_atomic(done.with_name(done.name[:-len(".done")] + ".l139-after.json"),
                             {"schema": SCHEMA_AFTER, "done": done.name, "done_sha256": ec.sha256_file(done),
                              "pass": bool(after["pass"]), "loaded_delta_after": after})


def execute(mode: Mode139, wargv: list[str], pins: dict, mods: dict, producer_repo: Path) -> int:
    """The writer, inside the 139 constants and, for the members the fix reaches, inside its swap."""
    a = eb.parse_writer_argv(wargv)
    step = "unfold-control" if a.role == "control" else "unfold"
    with bind139.bound(step, pins) as rec:
        mode.bound = rec
        with (fv.forwarding(mods) if mode.route == "fix" else contextlib.nullcontext()):
            return eb.run(wargv, None, mods, [], producer_repo, definition="139", mode=mode)


def run_main(rest: list[str]) -> int:
    try:
        opts, wargv = split_args(rest)
    except ValueError as exc:
        print(f"{exc}\nusage: {USAGE}", file=sys.stderr)
        return 2
    try:
        a = eb.parse_writer_argv(wargv)
        cap.require_new_out(Path(a.out))            # the writer skips an existing product silently
        cap.dry_run_switch(Path(a.out))             # before any producer import
        cap._pinned(opts["pins"], opts["expect_pins_sha256"], "the pins file")
        pins = bind139.read_pins(Path(opts["pins"]))
        bind139.require(pins, bind139.NEEDS["unfold-control" if a.role == "control" else "unfold"])
        producer = Path(opts["producer_repo"])
        mode = Mode139(opts, role=a.role)
        eb.preflight(wargv, mode, producer)
        mods, mode.loaded = load(producer)
        rc = execute(mode, wargv, pins, mods, producer)
        after = loaded(mods)
        write_after(Path(a.out), after)
    except STOPS as exc:
        print(json.dumps({"ens_ll5d_139": "STOP", "refused": cap.refusal(exc)}), flush=True)
        return RC_STOP
    except SystemExit as exc:                       # a producer module's import, or the writer, exiting
        print(json.dumps({"ens_ll5d_139": "STOP", "refused": f"SystemExit({exc.code!r})"}), flush=True)
        return RC_STOP
    if not after["pass"]:
        print(json.dumps({"ens_ll5d_139": "STOP", "loaded_delta_after": after}), flush=True)
        return RC_STOP
    return rc


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["run"]:
        return run_main(argv[1:])
    if argv[:2] == ["proof", "--producer-repo"] and len(argv) == 3:
        try:
            print(json.dumps(class_proof(Path(argv[2])), sort_keys=True))
            return 0
        except STOPS as exc:
            print(json.dumps({"ens_ll5d_139": "STOP", "refused": cap.refusal(exc)}))
            return RC_STOP
    print(f"usage: {USAGE}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
