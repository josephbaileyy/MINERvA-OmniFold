#!/usr/bin/env python3
"""ENSEMBLE (B): the ``pv-ladder/pvl_unfold.py`` wrapper (F0 row 3, the closure at NuWro and its floor, 2 products;
the model spread, C_model's 6 generator unfolds; schema ``pvl-unfold/1``). DRAFT against ENSEMBLE-DECLARATION.md
@ f792d67f (§1 B: "need a capture variant on ``onc.omnifold_loop`` alone"), and ibu-chi's answers of 2026-12-07.
Binds nothing.

``pvl_unfold`` never calls ``s5c_unfold.unfold``: its own module-level ``unfold(d, cols, seed, threads, iters)`` runs
``onc.omnifold_loop`` and histograms ``wpush * d["w_truth"][pass_truth]`` on the full grid (``pvl_unfold.py:48-80``, histogram at ``:72``;
``--features`` restricts only what the classifiers see). So the capture's hooks here are:
* unfold: ``pvl_unfold.unfold``, with ``pvl_unfold.onc.omnifold_loop`` replaced for the call (``main`` resolves
  ``unfold`` at call time, ``:182``);
* truth: ``pvl_lib.closure_inputs(inputs, r) -> (exp, x_true)``, whose numerator is ``w_truth * r`` over the
  ``pass_truth`` rows (``pvl_lib.py:261-263``); ``main`` calls it as ``L.closure_inputs`` (``:163``);
* write: ``s5n_pseudo.write_product`` (``:201``; ``main`` imports ``s5n_pseudo`` at ``:157``, the same module object).

Products: the one file ``--out``, which must not exist (the writer refuses it too) and must have no side or STOP
file. ``xtrue_flat`` (so ``union_xtrue``) exactly when ``--closure`` is given.

**Input path in C-RERUN** (ENSEMBLE-DECLARATION.md §5 C-BIND (ii), decl @ 2f11303e). The meta records
``"ratio_file": str(a.ratio)`` beside ``ratio_sha256`` (``:146``, ``:190``); ``rerun-check`` excludes exactly
``ratio_file``, and only where the reference meta records ``ratio_sha256``, which is then compared. The python, numpy
and lightgbm versions (``:188``) and every other meta field stay strict (the director's ruling of 2026-12-07).

Subcommands: ``run [--code-reference F]... -- <pvl_unfold argv>``; ``rerun-check --remade DIR --saved DIR --manifest TSV --out JSON``.

MEASURES, when run: one product, its side file, a run record. CANNOT AUTHORIZE: any job, any change to
``pvl_unfold`` or a reported number.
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
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402

WRITER = "pvl_unfold"
RC_STOP = 9


def parse_writer_argv(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--out", required=True)
    p.add_argument("--closure", action="store_true")
    for name in ("npz", "bkg", "ratio"):                 # C-INPUT's reads
        p.add_argument(f"--{name}", type=Path)
    a, _ = p.parse_known_args(argv)
    return a


def load_modules(producer_repo: Path, pinned: dict | None = None) -> dict:
    dirs = cap.producer_first(producer_repo, ("nd-unfolding/pv-ladder", "nd-unfolding"))
    import omnifold_nn_core
    import pvl_lib
    import pvl_unfold
    import s5c_unfold
    import s5e_trace
    import s5n_pseudo
    if pvl_unfold.onc is not omnifold_nn_core or pvl_unfold.L is not pvl_lib or pvl_unfold.s5c_unfold is not s5c_unfold:
        raise ec.Refused("pvl_unfold imports another omnifold_nn_core / pvl_lib / s5c_unfold module object")
    if s5e_trace.s5n_pseudo is not s5n_pseudo:
        raise ec.Refused("s5e_trace imports another s5n_pseudo module object")
    mods = {"writer": pvl_unfold, "pvl_lib": pvl_lib, "s5n_pseudo": s5n_pseudo, "s5c_unfold": s5c_unfold,
            "omnifold_nn_core": omnifold_nn_core, "s5e_trace": s5e_trace, "flat_index": s5e_trace.flat_index}
    mods["_module_origins"] = cap.check_module_origins(dirs, mods, pinned=pinned, root=dirs.root)
    mods["_producer_dirs"] = dirs
    mods["_producer_root"] = dirs.root
    return mods


def preflight(argv: list[str], mode: cap.RunMode, producer_repo: Path) -> dict | None:
    """``mode.guard`` with run()'s own arguments, before any producer module is imported (read 1, B2b)."""
    out = Path(parse_writer_argv(argv).out)
    return mode.guard(producer_repo, cap.code_digests({"ens_pvl_unfold.py": Path(__file__).resolve()}), argv,
                      [out.name])


def run(argv: list[str], mods: dict, code_refs: list[Path] | None = None, producer_repo: Path | None = None, *,
        definition: str, mode: cap.RunMode | None = None) -> int:
    a = parse_writer_argv(argv)
    out = Path(a.out)
    if out.exists() or cap.side_path(out).exists() or cap.stop_path(out).exists():
        raise ec.Refused(f"{out} or its side / STOP file exists")
    dry = cap.dry_run_switch(out.parent)
    mode = mode or cap.RunMode({"definition": definition}, code_refs, writer=WRITER, role=role_of(a))
    extra = {"ens_pvl_unfold.py": Path(__file__).resolve()}
    guard = mode.guard(producer_repo, cap.code_digests(extra), argv, [out.name])
    inputs = mode.check_inputs(files={a.npz: "npz", a.bkg: "bkg", a.ratio: "ratio"})
    mode.expect_recorded({"input_npz_sha256": a.npz, "bkg_dump_sha256": a.bkg, "ratio_sha256": a.ratio})
    w = mods["writer"]
    norm = cap.normalization(a.npz, mode)      # the --npz's data_pot, n_nucleons, flux: read once
    c = cap.UnionCapture(mods["s5c_unfold"], mods["s5n_pseudo"], mods["flat_index"], WRITER, extra,
                         unfold_target=(w, "unfold"), onc=w.onc,
                         truth_target=(mods["pvl_lib"], "closure_inputs", cap.rows_closure_inputs),
                         definition=definition, side_meta_extra=mode.side_meta_extra(), normalization=norm,
                         dry_run=dry, s5e_trace=mods.get("s5e_trace"))
    record = {"schema": "ensemble-run/1", "writer": WRITER, "writer_argv": argv, "definition": definition,
              "producer_repo": str(producer_repo) if producer_repo else None,
              "module_origins": mods.get("_module_origins"),
              "slurm_job": os.environ.get("SLURM_JOB_ID"), **cap.attempt_node(), "code_sha256": cap.code_digests(c.extra_code), "code_guard": guard,
              **mode.record(), "input_check": inputs, "normalization": norm}
    before = cap.npz_listing(out.parent)          # complete() fails a new npz it does not expect
    rc, refused, step = cap.call_writer(c, w.main, argv)
    if dry:                                       # ENS_DRY_RUN: nothing after the stop runs, nothing is written
        return cap.dry_run_end("ens_pvl_unfold", WRITER, mode.role, out.name, argv, producer_repo,
                               record["code_sha256"], rc, refused, step, RC_STOP)
    record.update(writer_rc=rc, refused=refused, side_files=c.written,
                  complete=cap.complete(out.parent, [out.name], {out.name: a.closure}, definition,
                                        written=c.written, mode=mode, before=before, normalization=norm, writer=WRITER))
    if "_producer_dirs" in mods:                    # lazy imports inside the writer: checked again after it ran
        record["module_origins_after"] = cap.origins_after(mods["_producer_dirs"], mode.pinned_code(),
                                                          root=mods.get("_producer_root"))
    record["inputs_after"] = mode.recheck_inputs()  # C-INPUT again after the writer's own opens (delta read)
    rec_name = f"RUN-{WRITER}-{out.stem}-{os.environ.get('SLURM_JOB_ID', 'local')}-{os.getpid()}.json"
    ok = (refused is None and rc == 0 and record["complete"]["pass"]
          and record.get("module_origins_after", {"pass": True})["pass"] and record["inputs_after"]["pass"])
    ok = cap.finish_run(out.parent, rec_name, record, ok, [out.name])
    print(json.dumps({"ens_pvl_unfold": "PASS" if ok else "STOP", "writer_rc": rc,
                      "complete": f"{record['complete']['n_pass']}/{record['complete']['n_expected']}",
                      "refused": refused}), flush=True)
    return 0 if ok else RC_STOP


def role_of(a: argparse.Namespace) -> str:
    return "closure" if a.closure else "data"


PATH_FIELDS = (("ratio_file", "ratio_sha256"),)   # ENSEMBLE-DECLARATION.md §5 C-BIND (ii), exactly these


def rerun_check_dir(remade: Path, saved: Path, manifest: Path) -> dict:
    want = {}
    for line in Path(manifest).read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            name, sha = line.split("\t")[:2]
            want[name] = sha
    rows, ok = [], True
    names, member_set = cap.rerun_member_set(remade, want)      # exactly the manifest's products (A3 §6)
    for name in names:
        p = Path(remade) / name
        res = cap.rerun_check(p, Path(saved) / p.name, want[p.name], PATH_FIELDS)
        rows.append({"product": p.name, **res})
        ok &= res["pass"]
    return {"schema": "ensemble-rerun/1", "pass": bool(ok and rows and not member_set["missing"]
                                                     and not member_set["extra"]),
            "n_checked": len(rows), "member_set": member_set, "rows": rows}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["run"]:
        try:
            refs, wargv, opts = cap.split_run_args(argv[1:])
        except ValueError as exc:
            print(f"{exc}\nrun {cap.RUN_USAGE} -- <pvl_unfold argv>", file=sys.stderr)
            return 2
        try:
            cap.dry_run_switch(Path(parse_writer_argv(wargv).out).parent)   # before any producer import
            mode = cap.RunMode(opts, refs, writer=WRITER, role=role_of(parse_writer_argv(wargv)))
            preflight(wargv, mode, opts["producer_repo"])
            mods = load_modules(opts["producer_repo"], pinned=mode.pinned_code())
            return run(wargv, mods, refs, opts["producer_repo"], definition=opts["definition"], mode=mode)
        except cap.STOP_ERRORS as exc:
            print(json.dumps({"ens_pvl_unfold": "STOP", "refused": cap.refusal(exc)}), flush=True)
            return RC_STOP
    p = argparse.ArgumentParser(prog="ens_pvl_unfold")
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("rerun-check")
    for k in ("remade", "saved", "manifest", "out"):
        q.add_argument(f"--{k}", type=Path, required=True)
    o = p.parse_args(argv)
    if o.out.exists():
        print(f"refusing to overwrite {o.out}", file=sys.stderr)
        return 3
    res = rerun_check_dir(o.remade, o.saved, o.manifest)
    ec.write_json_atomic(o.out, res)
    print(json.dumps({"rerun": "PASS" if res["pass"] else "FAIL", "n_checked": res["n_checked"]}))
    return 0 if res["pass"] else RC_STOP


if __name__ == "__main__":
    sys.exit(main())
