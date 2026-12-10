#!/usr/bin/env python3
"""ENSEMBLE (B): the ``s5n_pseudo`` wrapper (F0 rows 1-2: the s5e assessment, 120 products, and Stage 0c GiBUU,
20 products; schema ``s5n-unfold/1``, ``negweight-refined``, FD-F0-DECLARATION.md:225). DRAFT against
ENSEMBLE-DECLARATION.md @ f792d67f (§1 B, §3, §5). Binds nothing.

``run`` executes ``s5e_candidate.main(<the task's own argv>)`` unchanged, ``--candidate R -- <s5n_pseudo argv>``, with
ens_capture's union capture installed: a side file beside every product, ``union_xsec`` always and ``union_xtrue`` for
every product with ``xtrue_flat``. Both F0 rows run through that entry (ENSEMBLE-DECLARATION.md §2: "``s5e_candidate.main``,
which installs R and calls ``s5n_pseudo.main`` in-process"; ``state/s5e/cand-assess-tasks.tsv``,
``stage0/tasks-0c.tsv``). ``s5e_candidate.install`` replaces ``refine_params`` and ``code_digests`` (the candidate's
refinement and its code digests in the meta) and, via ``s5e_deform.install_ratio_truth``, ``truth_weight`` and
``TRUTHS``; none of these is a hook. A task without ``--candidate`` is refused: run as bare ``s5n_pseudo.main``, the
product would miss candidate R and differ from its reference. Neither writer file is edited.

Scope, refused otherwise:
* ``--bkg-mode negweight-refined`` only. The purity baseline's truth comes from ``s5c_pseudo.build_experiment``,
  which the capture does not hook; no F0 product uses it.
* the development flags (``--no-background``, ``--prior-matches-truth``, ``--permute-seed``) are refused: no declared
  ENSEMBLE product uses them.

Products and their expected names, for C-COMPLETE (``s5n_pseudo.py:358-497``):
* ``--data`` or ``--pseudo-seed S``: the one file ``--out``;
* with ``--bootstrap-seeds F:L``: ``--out`` is a directory of ``boot_b<b>.npz``;
* ``--pseudo-seeds F:L``: ``--out`` is a directory of ``<truth>_a<amplitude:g>_s<seed>.npz``.
``xtrue_flat`` (so ``union_xtrue``) is expected for every pseudo-experiment product and never for ``--data``.

An existing product is skipped silently by the seeds and bootstrap loops, so a directory ``--out`` must be new or
empty; a file ``--out`` must not exist (the writer also refuses it) and its side file must not exist.

Subcommands: ``run [--code-reference F]... -- --candidate R -- <s5n_pseudo argv>``; ``rerun-check --remade DIR --saved DIR --manifest TSV --out JSON``.

MEASURES, when run: the writer's products, their side files, a run record. CANNOT AUTHORIZE: any job, any change to
``s5n_pseudo`` or a reported number.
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

WRITER = "s5n_pseudo"
RC_STOP = 9
REFUSED_FLAGS = ("--no-background", "--prior-matches-truth", "--permute-seed")


def split_candidate(argv: list[str]) -> list[str]:
    """``--candidate <C> -- <s5n_pseudo argv>`` -> the s5n_pseudo argv (``s5e_candidate.py:56``'s shape)."""
    if len(argv) < 3 or argv[0] != "--candidate" or argv[2] != "--":
        raise ec.Refused("the task must be s5e_candidate's: --candidate <C> -- <s5n_pseudo argv>")
    return argv[3:]


def parse_writer_argv(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--bkg-mode", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--truth", default="nominal")
    p.add_argument("--amplitude", type=float, default=0.0)
    p.add_argument("--data", action="store_true")
    p.add_argument("--pseudo-seed", type=int, default=None)
    p.add_argument("--pseudo-seeds", default=None)
    p.add_argument("--bootstrap-seeds", default=None)
    for name in ("npz", "bkg", "eavail-ratio"):          # C-INPUT's reads
        p.add_argument(f"--{name}", type=Path)
    a, _ = p.parse_known_args(argv)
    for f in REFUSED_FLAGS:
        if any(x == f or x.startswith(f + "=") for x in argv):
            raise ec.Refused(f"{f} is a development flag; no declared ENSEMBLE product uses it")
    if a.bkg_mode != "negweight-refined":
        raise ec.Refused("only --bkg-mode negweight-refined is wrapped (the purity truth is not captured)")
    if sum(x is not None for x in (a.pseudo_seed, a.pseudo_seeds)) + int(a.data) != 1:
        raise ec.Refused("exactly one of --data, --pseudo-seed, --pseudo-seeds")
    if a.pseudo_seeds and a.bootstrap_seeds:
        raise ec.Refused("a bootstrap takes one experiment")
    return a


def _range(text: str) -> range:
    first, last = (int(v) for v in text.split(":"))
    if last < first:
        raise ec.Refused(f"empty range {text}")
    return range(first, last + 1)


def expected(a: argparse.Namespace) -> tuple[Path, list[str], bool]:
    """(the directory the products land in, their names, whether each holds xtrue_flat)."""
    out = Path(a.out)
    xtrue = not a.data
    if a.bootstrap_seeds is not None:
        return out, [f"boot_b{b}.npz" for b in _range(a.bootstrap_seeds)], xtrue
    if a.pseudo_seeds is not None:
        return out, [f"{a.truth}_a{a.amplitude:g}_s{s}.npz" for s in _range(a.pseudo_seeds)], True
    return out.parent, [out.name], xtrue


# The fields of a bootstrap product's meta that name the one experiment, and so the one truth, its replicas come from
# (s5n_pseudo.py @ abdc88c5: main's truth_meta and pseudo_seed/split_key, one()'s experiment): equal for every
# boot_b<b>.npz of a run, which differ only in bootstrap_seed and the per-run fields.
BOOTSTRAP_TRUTH_FIELDS = ("truth", "amplitude", "no_background", "prior_matches_truth", "permute_seed", "pseudo_seed",
                          "split_key", "experiment")


def bootstrap_truth_key(meta: dict) -> dict:
    missing = [k for k in BOOTSTRAP_TRUTH_FIELDS if k not in meta]
    if missing:
        raise ec.Refused(f"a bootstrap product's meta lacks {missing}: its truth cannot be named")
    return {k: meta[k] for k in BOOTSTRAP_TRUTH_FIELDS}


def require_new(a: argparse.Namespace) -> None:
    out = Path(a.out)
    if a.bootstrap_seeds is not None or a.pseudo_seeds is not None:
        cap.require_new_out(out)
        return
    if out.exists():
        raise ec.Refused(f"{out} exists")
    if cap.side_path(out).exists() or cap.stop_path(out).exists():
        raise ec.Refused(f"{out.name} already has a side or STOP file")


def load_modules(producer_repo: Path, pinned: dict | None = None) -> dict:
    dirs = cap.producer_first(producer_repo, ("nd-unfolding",))
    import s5c_unfold
    import s5e_candidate
    import s5e_trace
    import s5n_pseudo
    if s5n_pseudo.s5c_unfold is not s5c_unfold or s5e_candidate.s5n_pseudo is not s5n_pseudo:
        raise ec.Refused("s5n_pseudo / s5e_candidate import another s5c_unfold / s5n_pseudo module object")
    if s5e_trace.s5n_pseudo is not s5n_pseudo:
        raise ec.Refused("s5e_trace imports another s5n_pseudo module object")
    mods = {"s5e_candidate": s5e_candidate, "s5n_pseudo": s5n_pseudo, "s5c_unfold": s5c_unfold,
            "s5e_trace": s5e_trace, "flat_index": s5e_trace.flat_index}
    mods["_module_origins"] = cap.check_module_origins(dirs, mods, pinned=pinned, root=dirs.root)
    mods["_producer_dirs"] = dirs
    mods["_producer_root"] = dirs.root
    return mods


def role_of(a: argparse.Namespace) -> str:
    return "bootstrap" if a.bootstrap_seeds is not None else "data" if a.data else "pseudo"


def preflight(argv: list[str], mode: cap.RunMode, producer_repo: Path) -> dict | None:
    """``mode.guard`` with run()'s own arguments, before any producer module is imported (read 1, B2b)."""
    _, names, _ = expected(parse_writer_argv(split_candidate(argv)))
    return mode.guard(producer_repo, cap.code_digests({"ens_s5n_pseudo.py": Path(__file__).resolve()}), argv, names)


def run(argv: list[str], mods: dict, code_refs: list[Path] | None = None, producer_repo: Path | None = None, *,
        definition: str, mode: cap.RunMode | None = None) -> int:
    a = parse_writer_argv(split_candidate(argv))
    require_new(a)
    where, names, xtrue = expected(a)
    dry = cap.dry_run_switch(where)
    mode = mode or cap.RunMode({"definition": definition}, code_refs, writer=WRITER, role=role_of(a))
    extra = {"ens_s5n_pseudo.py": Path(__file__).resolve()}
    guard = mode.guard(producer_repo, cap.code_digests(extra), argv, names)
    inputs = mode.check_inputs(files={a.npz: "npz", a.bkg: "bkg", a.eavail_ratio: "eavail-ratio"})
    mode.expect_recorded({"input_npz_sha256": a.npz, "bkg_dump_sha256": a.bkg})
    norm = cap.normalization(a.npz, mode)      # the --npz's data_pot, n_nucleons, flux: read once
    c = cap.UnionCapture(mods["s5c_unfold"], mods["s5n_pseudo"], mods["flat_index"], WRITER, extra,
                         definition=definition, side_meta_extra=mode.side_meta_extra(), normalization=norm,
                         truth_reuse_key=bootstrap_truth_key if a.bootstrap_seeds is not None else None,
                         dry_run=dry, s5e_trace=mods.get("s5e_trace"))
    record = {"schema": "ensemble-run/1", "writer": WRITER, "writer_argv": argv, "definition": definition,
              "producer_repo": str(producer_repo) if producer_repo else None,
              "module_origins": mods.get("_module_origins"),
              "slurm_job": os.environ.get("SLURM_JOB_ID"), **cap.attempt_node(), "code_sha256": cap.code_digests(c.extra_code), "code_guard": guard,
              **mode.record(), "input_check": inputs, "normalization": norm}
    before = cap.npz_listing(where)          # complete() fails a new npz it does not expect
    rc, refused, step = cap.call_writer(c, mods["s5e_candidate"].main, argv)
    if dry:                                       # ENS_DRY_RUN: nothing after the stop runs, nothing is written
        return cap.dry_run_end("ens_s5n_pseudo", WRITER, mode.role, names[0], argv, producer_repo,
                               record["code_sha256"], rc, refused, step, RC_STOP)
    record.update(writer_rc=rc, refused=refused, side_files=c.written,
                  complete=cap.complete(where, names, {n: xtrue for n in names}, definition, written=c.written,
                                        mode=mode, before=before, normalization=norm, writer=WRITER))
    if "_producer_dirs" in mods:                    # lazy imports inside the writer: checked again after it ran
        record["module_origins_after"] = cap.origins_after(mods["_producer_dirs"], mode.pinned_code(),
                                                          root=mods.get("_producer_root"))
    record["inputs_after"] = mode.recheck_inputs()  # C-INPUT again after the writer's own opens (delta read)
    rec_name = f"RUN-{WRITER}-{os.environ.get('SLURM_JOB_ID', 'local')}-{os.getpid()}.json"
    ok = (refused is None and rc == 0 and record["complete"]["pass"]
          and record.get("module_origins_after", {"pass": True})["pass"] and record["inputs_after"]["pass"])
    ok = cap.finish_run(where, rec_name, record, ok, names)
    print(json.dumps({"ens_s5n_pseudo": "PASS" if ok else "STOP", "writer_rc": rc,
                      "complete": f"{record['complete']['n_pass']}/{record['complete']['n_expected']}",
                      "refused": refused}), flush=True)
    return 0 if ok else RC_STOP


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
        res = cap.rerun_check(p, Path(saved) / p.name, want[p.name])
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
            print(f"{exc}\nrun {cap.RUN_USAGE} -- --candidate R -- <s5n_pseudo argv>", file=sys.stderr)
            return 2
        try:
            cap.dry_run_switch(expected(parse_writer_argv(split_candidate(wargv)))[0])   # before any producer import
            mode = cap.RunMode(opts, refs, writer=WRITER, role=role_of(parse_writer_argv(split_candidate(wargv))))
            preflight(wargv, mode, opts["producer_repo"])
            mods = load_modules(opts["producer_repo"], pinned=mode.pinned_code())
            return run(wargv, mods, refs, opts["producer_repo"], definition=opts["definition"], mode=mode)
        except cap.STOP_ERRORS as exc:
            print(json.dumps({"ens_s5n_pseudo": "STOP", "refused": cap.refusal(exc)}), flush=True)
            return RC_STOP
    p = argparse.ArgumentParser(prog="ens_s5n_pseudo")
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
