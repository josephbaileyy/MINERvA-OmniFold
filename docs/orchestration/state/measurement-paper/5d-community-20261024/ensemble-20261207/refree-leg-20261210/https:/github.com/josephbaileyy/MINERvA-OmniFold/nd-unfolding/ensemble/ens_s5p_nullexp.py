#!/usr/bin/env python3
"""ENSEMBLE (B): the ``s5p_nullexp`` wrapper (F0 row 4, A7 ``f4``, 80 products in expectation mode; rows 5-6, A7
calibration 7,176 and power 1,147, Poisson; schema ``s5p-null-experiment/1``). DRAFT against ENSEMBLE-DECLARATION.md
@ f792d67f (§1 B, §3, §5) and ibu-chi's answers of 2026-12-07. Binds nothing.

``run`` executes ``s5p_nullexp.main(<the writer's own argv>)`` unchanged with ens_capture's default hooks: the writer
builds each experiment with ``s5n_pseudo.build_pseudo`` (so its truth passes through ``s5n_pseudo.true_xsec``, with
``truth_weight`` temporarily returning the hypothesis weight r_h, ``s5p_nullexp.py:336-340``), unfolds with
``s5p_numerics.unfold_one`` (so ``s5c_unfold.unfold``, ``:341-342``) and writes with ``s5n_pseudo.write_product``
(``:352``). Every product holds ``xtrue_flat``, so every side file holds ``union_xtrue``.

``s5p_truths.install(s5n_pseudo)`` runs inside ``main`` after the hooks are installed; it replaces only
``truth_weight`` and extends ``TRUTHS`` (``s5p_truths.py:271-296``), so it does not displace a hook.

No flag is refused: F0 row 4 is the expectation construction (``--expectation --no-nuisance``), and the development
flags change only the experiment, which the capture reads as built. They are recorded in the run record.

Products: ``<--out>/<--tag>_s<seed>.npz`` for every seed of ``--pseudo-seeds first:last`` (``:308-312``). Existing
targets are skipped silently, so ``--out`` must be new or empty.

**Input paths in C-RERUN** (ENSEMBLE-DECLARATION.md §5 C-BIND (ii), decl @ 2f11303e). The meta records the
hypothesis and alternative PATHS beside their sha256 (``:343-346``); saved metas use three prefixes. ``rerun-check``
excludes exactly ``hypothesis.path`` and ``alternative.path``, and only where the reference meta records the sha256,
which is then compared; every other meta field stays strict. A sha-bound hypothesis JSON keeps its embedded
``rho_npz.path``, which the writer opens and checks: that file must exist at that literal path when the rerun runs.

Subcommands: ``run [--code-reference F]... -- <s5p_nullexp argv>``; ``rerun-check --remade DIR --saved DIR --manifest TSV --out JSON``.

MEASURES, when run: the writer's products, their side files, a run record. CANNOT AUTHORIZE: any job, any change to
``s5p_nullexp`` or a reported number.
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

WRITER = "s5p_nullexp"
RC_STOP = 9
DEV_FLAGS = ("--no-nuisance", "--expectation", "--mc-fraction", "--alternative")


def parse_writer_argv(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--out", required=True)
    p.add_argument("--tag", required=True)
    p.add_argument("--pseudo-seeds", required=True)
    for name in ("npz", "bkg", "bank", "detector-dir", "hypothesis", "alternative"):   # C-INPUT's reads
        p.add_argument(f"--{name}", type=Path)
    a, _ = p.parse_known_args(argv)
    first, last = (int(v) for v in a.pseudo_seeds.split(":"))
    if last < first:
        raise ec.Refused(f"empty range {a.pseudo_seeds}")
    a.names = [f"{a.tag}_s{s}.npz" for s in range(first, last + 1)]
    a.flags = sorted({f for f in DEV_FLAGS for x in argv if x == f or x.startswith(f + "=")})
    return a


def load_modules(producer_repo: Path, pinned: dict | None = None) -> dict:
    dirs = cap.producer_first(producer_repo, ("nd-unfolding",))
    import s5c_unfold
    import s5e_trace
    import s5n_pseudo
    import s5p_nullexp
    import s5p_numerics
    if s5p_nullexp.s5n_pseudo is not s5n_pseudo or s5p_nullexp.s5p_numerics is not s5p_numerics:
        raise ec.Refused("s5p_nullexp imports another s5n_pseudo / s5p_numerics module object")
    for name, mod in (("s5n_pseudo", s5n_pseudo), ("s5p_numerics", s5p_numerics), ("s5p_nullexp", s5p_nullexp)):
        if mod.s5c_unfold is not s5c_unfold:
            raise ec.Refused(f"{name}'s s5c_unfold is another module object")
    if s5p_numerics.s5e_trace is not s5e_trace or s5e_trace.s5n_pseudo is not s5n_pseudo:
        raise ec.Refused("s5p_numerics / s5e_trace import another s5e_trace / s5n_pseudo module object")
    mods = {"writer": s5p_nullexp, "s5n_pseudo": s5n_pseudo, "s5c_unfold": s5c_unfold, "s5p_numerics": s5p_numerics,
            "s5e_trace": s5e_trace, "flat_index": s5e_trace.flat_index}
    mods["_module_origins"] = cap.check_module_origins(dirs, mods, pinned=pinned, root=dirs.root)
    mods["_producer_dirs"] = dirs
    mods["_producer_root"] = dirs.root
    return mods


def preflight(argv: list[str], mode: cap.RunMode, producer_repo: Path) -> dict | None:
    """``mode.guard`` with run()'s own arguments, before any producer module is imported (read 1, B2b)."""
    return mode.guard(producer_repo, cap.code_digests({"ens_s5p_nullexp.py": Path(__file__).resolve()}), argv,
                      parse_writer_argv(argv).names)


def run(argv: list[str], mods: dict, code_refs: list[Path] | None = None, producer_repo: Path | None = None, *,
        definition: str, mode: cap.RunMode | None = None) -> int:
    a = parse_writer_argv(argv)
    out = Path(a.out)
    cap.require_new_out(out)
    dry = cap.dry_run_switch(out)
    role = "expectation" if "--expectation" in a.flags else "null"
    mode = mode or cap.RunMode({"definition": definition}, code_refs, writer=WRITER, role=role)
    extra = {"ens_s5p_nullexp.py": Path(__file__).resolve()}
    guard = mode.guard(producer_repo, cap.code_digests(extra), argv, a.names)
    inputs = mode.check_inputs(files={a.npz: "npz", a.bkg: "bkg"},
                               dirs={a.bank: "bank", a.detector_dir: "detector-dir"},
                               ratios={a.hypothesis: "hypothesis", a.alternative: "alternative"})
    mode.expect_recorded({"input_npz_sha256": a.npz, "bkg_dump_sha256": a.bkg, "hypothesis.sha256": a.hypothesis,
                          "alternative.sha256": a.alternative})
    norm = cap.normalization(a.npz, mode)      # the --npz's data_pot, n_nucleons, flux: read once
    c = cap.UnionCapture(mods["s5c_unfold"], mods["s5n_pseudo"], mods["flat_index"], WRITER, extra,
                         definition=definition, side_meta_extra=mode.side_meta_extra(), normalization=norm,
                         dry_run=dry, s5e_trace=mods.get("s5e_trace"))
    record = {"schema": "ensemble-run/1", "writer": WRITER, "writer_argv": argv, "development_flags": a.flags,
              "definition": definition, "producer_repo": str(producer_repo) if producer_repo else None,
              "module_origins": mods.get("_module_origins"),
              "slurm_job": os.environ.get("SLURM_JOB_ID"), **cap.attempt_node(), "code_sha256": cap.code_digests(c.extra_code), "code_guard": guard,
              **mode.record(), "input_check": inputs, "normalization": norm}
    before = cap.npz_listing(out)          # complete() fails a new npz it does not expect
    rc, refused, step = cap.call_writer(c, mods["writer"].main, argv)
    if dry:                                       # ENS_DRY_RUN: nothing after the stop runs, nothing is written
        return cap.dry_run_end("ens_s5p_nullexp", WRITER, mode.role, a.names[0], argv, producer_repo,
                               record["code_sha256"], rc, refused, step, RC_STOP)
    record.update(writer_rc=rc, refused=refused, side_files=c.written,
                  complete=cap.complete(out, a.names, {n: True for n in a.names}, definition, written=c.written,
                                        mode=mode, before=before, normalization=norm, writer=WRITER))
    if "_producer_dirs" in mods:                    # lazy imports inside the writer: checked again after it ran
        record["module_origins_after"] = cap.origins_after(mods["_producer_dirs"], mode.pinned_code(),
                                                          root=mods.get("_producer_root"))
    record["inputs_after"] = mode.recheck_inputs()  # C-INPUT again after the writer's own opens (delta read)
    rec_name = f"RUN-{WRITER}-{os.environ.get('SLURM_JOB_ID', 'local')}-{os.getpid()}.json"
    ok = (refused is None and rc == 0 and record["complete"]["pass"]
          and record.get("module_origins_after", {"pass": True})["pass"] and record["inputs_after"]["pass"])
    ok = cap.finish_run(out, rec_name, record, ok, a.names)
    print(json.dumps({"ens_s5p_nullexp": "PASS" if ok else "STOP", "writer_rc": rc,
                      "complete": f"{record['complete']['n_pass']}/{record['complete']['n_expected']}",
                      "refused": refused}), flush=True)
    return 0 if ok else RC_STOP


def run_mode(opts: dict, refs: list[Path], wargv: list[str]) -> cap.RunMode:
    flags = parse_writer_argv(wargv).flags
    return cap.RunMode(opts, refs, writer=WRITER, role="expectation" if "--expectation" in flags else "null")


PATH_FIELDS = (("hypothesis.path", "hypothesis.sha256"), ("alternative.path", "alternative.sha256"))   # ENSEMBLE-DECLARATION.md §5 C-BIND (ii), exactly these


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
            print(f"{exc}\nrun {cap.RUN_USAGE} -- <s5p_nullexp argv>", file=sys.stderr)
            return 2
        try:
            cap.dry_run_switch(Path(parse_writer_argv(wargv).out))      # before any producer import
            mode = run_mode(opts, refs, wargv)
            preflight(wargv, mode, opts["producer_repo"])
            mods = load_modules(opts["producer_repo"], pinned=mode.pinned_code())
            return run(wargv, mods, refs, opts["producer_repo"], definition=opts["definition"], mode=mode)
        except cap.STOP_ERRORS as exc:
            print(json.dumps({"ens_s5p_nullexp": "STOP", "refused": cap.refusal(exc)}), flush=True)
            return RC_STOP
    p = argparse.ArgumentParser(prog="ens_s5p_nullexp")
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
