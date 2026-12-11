#!/usr/bin/env python3
"""ENSEMBLE (B): the ``ll5d_b`` wrapper. DRAFT against ENSEMBLE-DECLARATION.md @ f792d67f (§1 B, §3, §5),
LL5D-AMENDMENT-A2-STAT2000.md (DRAFT, tier3-design @ e1bb5d99) and tier3-design's roles-and-seeds note. Binds nothing.

``run`` executes ``ll5d_b.main(<the writer's own argv>)`` unchanged, with ens_capture's union capture installed, and
writes beside every product its union-grid side file (``union_xsec`` for every role; ``union_xtrue`` for the roles
whose product holds ``xtrue_flat``: central, seed, block, toy, clipmean). ``ll5d_b.py`` is never edited: its sha256
is in every product's ``code_sha256`` (``ll5d_b.py:333-340``), so an edit would break C-RERUN.

A2 (ids above 50): only for ``--role stat`` at ``g18`` or ``ar23``, and only for the duration of the writer's call,
the module attribute ``ll5d_b.STAT_REPLICAS`` is set to ids 1..2,000 (A2 §2). For any id above 50 the writer argv must
equal the same tune's id-1 stat task argv (``--stat-reference-argv``, a JSON list) except for the values of
``--items`` and ``--out`` (A2 §3). Every other role and truth runs with the attribute untouched.

Traps handled (roles note §5):
* an existing product is skipped silently (``ll5d_b.py:310-311``): the out directory must be new or empty;
* a moved atime gives rc 8 with good products (``ll5d.ATIME_RC``): the rc is recorded with its bit, never read alone;
  completeness is checked on the files;
* threads and numpy_version: compared by ``rerun-check`` like every other meta field (this draft's choice);
* toys carry extra arrays: ``rerun-check`` compares every member (``ensemble_common.check_rerun``).

Subcommands:
* ``run --definition {135,139} --producer-repo DIR [--stat-reference-argv F] [--code-reference F]... -- unfold
  <ll5d_b's argv>`` (``--producer-repo``: the CODE_PIN producer clone the writer modules are imported from, never
  the wrapper's own checkout, declaration rev 4 deploy rule; ``--code-reference``: a
  reference product whose meta ``code_sha256`` the deploy must reproduce before the writer runs; A2's new ids pass
  the class's id-1 reference, so the class stays one code version)
* ``rerun-check --remade DIR --saved DIR --manifest TSV --out JSON --pins-old SHA --pins-new SHA
  --relocation-verdict V``: C-RERUN for every remade product that has a saved reference (manifest rows: file name,
  sha256), the reference hashed before use, with A3 rev 4.1 §6's symmetric per-run keys and bound pins pair.

MEASURES, when run: the writer's products, their side files, a run record. CANNOT AUTHORIZE: any job (each run is
under its own package, binding and GO), any change to ``ll5d_b`` or a reported number.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402

WRITER = "ll5d_b"
A2_TRUTHS = ("g18", "ar23")
A2_IDS = tuple(range(1, 2001))
LL5D_IDS = tuple(range(1, 51))
XTRUE_ROLES = ("central", "seed", "block", "toy", "clipmean")     # roles note §1; stat and control write none
RC_STOP = 9
READ_FILES = ("npz", "bkg", "pins", "flux-constraint", "flux-table", "manifest", "clip-prep")
READ_DIRS = ("bank", "detector-dir", "prep")         # --prep is F1's prep DIRECTORY (fd_1b_toys.py:466; LR's review)
READ_ARGS = READ_FILES + READ_DIRS


def parse_writer_argv(argv: list[str]) -> argparse.Namespace:
    """The four fields the wrapper needs, read from the writer's argv; everything else passes through untouched."""
    if not argv or argv[0] != "unfold":
        raise ec.Refused("the wrapper runs ll5d_b's unfold subcommand only")
    p = argparse.ArgumentParser(add_help=False)
    for k in ("--truth", "--role", "--items", "--out"):
        p.add_argument(k, required=True)
    for k in READ_ARGS:                                  # C-INPUT's reads (ll5d_b.py _world_args, --clip-prep)
        p.add_argument(f"--{k}", type=Path)
    a, _ = p.parse_known_args(argv[1:])
    a.item_list = a.items.split(",")
    if len(set(a.item_list)) != len(a.item_list):
        raise ec.Refused("an item appears twice in --items")
    return a


def strip_values(argv: list[str], flags=("--items", "--out")) -> list[str]:
    """The argv with the named flags and their values removed (both ``--f v`` and ``--f=v`` forms)."""
    out, skip = [], False
    for x in argv:
        if skip:
            skip = False
            continue
        if x in flags:
            skip = True
            continue
        if any(x.startswith(f + "=") for f in flags):
            continue
        out.append(x)
    return out


def a2_plan(a: argparse.Namespace, argv: list[str], reference_argv: list[str] | None) -> dict:
    """Whether the A2 override applies to this job, with its checks (A2 §2-§3)."""
    if a.role != "stat":
        return {"override": False}
    ids = []
    for it in a.item_list:
        if not it.isdigit():
            raise ec.Refused(f"stat item {it!r} is not an id")
        ids.append(int(it))
    above = [b for b in ids if b > max(LL5D_IDS)]
    if not above:
        return {"override": False, "ids": ids}
    if a.truth not in A2_TRUTHS:
        raise ec.Refused(f"ids above 50 are declared only at {A2_TRUTHS} (A2), not {a.truth}")
    if any(b not in A2_IDS for b in ids):
        raise ec.Refused("a stat id is outside 1..2,000 (A2 §3)")
    if reference_argv is None:
        raise ec.Refused("ids above 50 need --stat-reference-argv: the same tune's id-1 stat task argv (A2 §3)")
    ref = parse_writer_argv(reference_argv)
    if (ref.truth, ref.role, ref.item_list) != (a.truth, "stat", ["1"]):
        raise ec.Refused(f"the reference argv is not {a.truth}'s id-1 stat task: {ref.truth} {ref.role} {ref.items}")
    if strip_values(argv) != strip_values(reference_argv):
        raise ec.Refused("the argv differs from the id-1 task's beyond --items and --out (A2 §3)")
    return {"override": True, "ids": ids, "above_50": len(above)}


@contextmanager
def a2_override(ll5d_b_mod, plan: dict):
    """Set ll5d_b.STAT_REPLICAS to ids 1..2,000 for the call only, and restore it whatever happens."""
    if not plan.get("override"):
        yield
        return
    before = ll5d_b_mod.STAT_REPLICAS
    if tuple(before) != LL5D_IDS:
        raise ec.Refused(f"ll5d_b.STAT_REPLICAS is not ids 1..50 before the override: {before!r}")
    ll5d_b_mod.STAT_REPLICAS = A2_IDS
    try:
        yield
    finally:
        ll5d_b_mod.STAT_REPLICAS = before


def stat_meta_checks(out: Path, a, ll5d_mod, jitter_offset: int) -> dict:
    """A2 §4 on the files: stat_seed, bootstrap_seed = b, jitter_seed = offset + b; one code_sha256 in the job."""
    rows, codes, ok = [], set(), True
    for it in a.item_list:
        p = out / f"ll5d_{a.truth}_stat_{it}.npz"
        if not p.exists():
            rows.append({"item": it, "pass": False, "why": "no product"})
            ok = False
            continue
        _, arr = ec.read_npz_hashed(p)
        m = json.loads(str(arr["meta"]))
        b = int(it)
        good = (m.get("stat_seed") == ll5d_mod.STAT_SEED[a.truth] and m.get("bootstrap_seed") == b
                and m.get("jitter_seed") == jitter_offset + b and m.get("truth") == a.truth and m.get("role") == "stat")
        codes.add(json.dumps(m.get("code_sha256"), sort_keys=True))
        rows.append({"item": it, "pass": bool(good)})
        ok &= bool(good)
    one_code = len(codes) <= 1
    return {"pass": bool(ok and one_code), "one_code_sha256": one_code, "rows": rows}


def load_modules(producer_repo: Path, pinned: dict | None = None) -> dict:
    """The real writer modules FROM THE PRODUCER CHECKOUT (rev 4 deploy rule), with the identity checks the capture
    relies on (as ess_capture's) and the module-origin check."""
    dirs = cap.producer_first(producer_repo, ("nd-unfolding",))
    import fd_1b_mc
    import ll5d
    import ll5d_b
    import s5c_unfold
    import s5e_trace
    import s5n_pseudo
    import s5p_numerics
    for name, mod in (("s5n_pseudo", s5n_pseudo), ("s5p_numerics", s5p_numerics)):
        if mod.s5c_unfold is not s5c_unfold:
            raise ec.Refused(f"{name}'s s5c_unfold is another module object")
    if ll5d_b.s5n_pseudo is not s5n_pseudo or fd_1b_mc.s5n_pseudo is not s5n_pseudo:
        raise ec.Refused("ll5d_b / fd_1b_mc import another s5n_pseudo module object")
    if s5p_numerics.s5e_trace is not s5e_trace or s5e_trace.s5n_pseudo is not s5n_pseudo:
        raise ec.Refused("s5p_numerics / s5e_trace import another s5e_trace / s5n_pseudo module object")
    mods = {"ll5d_b": ll5d_b, "ll5d": ll5d, "mc": fd_1b_mc, "s5c_unfold": s5c_unfold, "s5n_pseudo": s5n_pseudo,
            "s5p_numerics": s5p_numerics, "s5e_trace": s5e_trace, "flat_index": s5e_trace.flat_index}
    mods["_module_origins"] = cap.check_module_origins(dirs, mods, pinned=pinned, root=dirs.root)
    mods["_producer_dirs"] = dirs
    mods["_producer_root"] = dirs.root
    return mods


def preflight(argv: list[str], mode: cap.RunMode, producer_repo: Path) -> dict | None:
    """``mode.guard`` with run()'s own arguments, before any producer module is imported (read 1, B2b)."""
    a = parse_writer_argv(argv)
    names = [f"ll5d_{a.truth}_{a.role}_{it}.npz" for it in a.item_list]
    return mode.guard(producer_repo, cap.code_digests({"ens_ll5d_b.py": Path(__file__).resolve()}), argv, names)


def run(argv: list[str], reference_argv: list[str] | None, mods: dict, code_refs: list[Path] | None = None,
        producer_repo: Path | None = None, *, definition: str, mode: cap.RunMode | None = None) -> int:
    a = parse_writer_argv(argv)
    out = Path(a.out)
    cap.require_new_out(out)
    dry = cap.dry_run_switch(out)
    plan = a2_plan(a, argv, reference_argv)
    names = [f"ll5d_{a.truth}_{a.role}_{it}.npz" for it in a.item_list]
    mode = mode or cap.RunMode({"definition": definition}, code_refs, writer=WRITER, role=a.role)
    extra = {"ens_ll5d_b.py": Path(__file__).resolve()}
    guard = mode.guard(producer_repo, cap.code_digests(extra), argv, names)
    inputs = mode.check_inputs(files={getattr(a, k.replace("-", "_")): k for k in READ_FILES},
                               dirs={getattr(a, k.replace("-", "_")): k for k in READ_DIRS})
    mode.expect_recorded({"input_npz_sha256": a.npz, "bkg_dump_sha256": a.bkg})
    norm = cap.normalization(a.npz, mode)      # the --npz's data_pot, n_nucleons, flux: read once
    c = cap.UnionCapture(mods["s5c_unfold"], mods["s5n_pseudo"], mods["flat_index"], WRITER, extra,
                         definition=definition, side_meta_extra=mode.side_meta_extra(), normalization=norm,
                         dry_run=dry, s5e_trace=mods.get("s5e_trace"))
    record = {"schema": "ensemble-run/1", "writer": WRITER, "writer_argv": argv, "a2": plan, "definition": definition,
              "producer_repo": str(producer_repo) if producer_repo else None,
              "module_origins": mods.get("_module_origins"),
              "slurm_job": os.environ.get("SLURM_JOB_ID"), **cap.attempt_node(), "code_sha256": cap.code_digests(c.extra_code), "code_guard": guard,
              **mode.record(), "input_check": inputs, "normalization": norm}
    before = cap.npz_listing(out)          # complete() fails a new npz it does not expect
    rc, refused, step = cap.call_writer(c, mods["ll5d_b"].main, argv, (a2_override(mods["ll5d_b"], plan),))
    if dry:                                       # ENS_DRY_RUN: nothing after the stop runs, nothing is written
        return cap.dry_run_end("ens_ll5d_b", WRITER, mode.role, names[0], argv, producer_repo,
                               record["code_sha256"], rc, refused, step, RC_STOP)
    atime_rc = getattr(mods["ll5d"], "ATIME_RC", 8)
    record.update(writer_rc=rc, atime_moved=bool(rc is not None and rc & atime_rc), refused=refused,
                  side_files=c.written,
                  stat_replicas_after=list(mods["ll5d_b"].STAT_REPLICAS)[-1:])
    record["complete"] = cap.complete(out, names, {n: a.role in XTRUE_ROLES for n in names}, definition,
                                      written=c.written, mode=mode, before=before, normalization=norm, writer=WRITER)
    if "_producer_dirs" in mods:                    # lazy imports inside the writer: checked again after it ran
        record["module_origins_after"] = cap.origins_after(mods["_producer_dirs"], mode.pinned_code(),
                                                          root=mods.get("_producer_root"))
    record["inputs_after"] = mode.recheck_inputs()  # C-INPUT again after the writer's own opens (delta read)
    if a.role == "stat" and a.truth != "data":       # never reopens a product complete() failed (delta read)
        if not record["complete"]["pass"]:
            record["stat_meta"] = {"pass": False, "skipped": "complete() failed"}
        else:
            try:
                record["stat_meta"] = stat_meta_checks(out, a, mods["ll5d"], mods["mc"].JITTER_OFFSET)
            except Exception as exc:
                record["stat_meta"] = {"pass": False, "error": f"{type(exc).__name__}: {exc}"}
    rec_name = f"RUN-{a.truth}-{a.role}-{os.environ.get('SLURM_JOB_ID', 'local')}-{os.getpid()}.json"
    ok = (refused is None and rc is not None and (rc & ~atime_rc) == 0 and record["complete"]["pass"]
          and record.get("stat_meta", {"pass": True})["pass"]
          and record.get("module_origins_after", {"pass": True})["pass"] and record["inputs_after"]["pass"])
    ok = cap.finish_run(out, rec_name, record, ok, names)
    print(json.dumps({"ens_ll5d_b": "PASS" if ok else "STOP", "writer_rc": rc, "atime_moved": record["atime_moved"],
                      "complete": f"{record['complete']['n_pass']}/{record['complete']['n_expected']}",
                      "refused": refused}), flush=True)
    if not ok:
        return RC_STOP
    return atime_rc if record["atime_moved"] else 0


def rerun_check_dir(remade: Path, saved: Path, manifest: Path, pins_pair: tuple[str, str],
                    relocation_verdict: str) -> dict:
    """C-RERUN for every remade product named in the manifest (tab-separated: file name, sha256), with A3 rev 4.1 §6's
    two comparator rules (``ens_capture.rerun_check``): per-run keys present on both sides or neither, and the bound
    ``pins_sha256`` pair (old -> new; every ll5d_b rerun under A3 reads the staged copies under new pins), accepted
    only with the relocation verdict PASS."""
    want = {}
    for line in Path(manifest).read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, sha = line.split("\t")[:2]
        want[name] = sha
    rows, ok = [], True
    names, member_set = cap.rerun_member_set(remade, want, "ll5d_*.npz")   # exactly the manifest's products (A3 §6)
    for name in names:
        p = Path(remade) / name
        res = cap.rerun_check(p, Path(saved) / p.name, want[p.name], per_run_symmetric=True,
                              pins_pair=pins_pair, relocation_verdict=relocation_verdict)
        rows.append({"product": p.name, **res})
        ok &= res["pass"]
    return {"schema": "ensemble-rerun/1", "pass": bool(ok and rows and not member_set["missing"]
                                                     and not member_set["extra"]),
            "n_checked": len(rows), "member_set": member_set, "rows": rows}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["run"]:
        rest = argv[1:]
        if "--" not in rest:
            print(f"run {cap.RUN_USAGE} [--stat-reference-argv F] -- unfold <ll5d_b argv>", file=sys.stderr)
            return 2
        try:
            refs, wargv, opts = cap.split_run_args(rest, extra=("--stat-reference-argv",))
        except ValueError as exc:
            print(f"{exc}\nrun {cap.RUN_USAGE} [--stat-reference-argv F] -- unfold <ll5d_b argv>", file=sys.stderr)
            return 2
        try:
            sra = opts.get("stat_reference_argv")
            ref = json.loads(Path(sra).read_text()) if sra else None
            cap.dry_run_switch(Path(parse_writer_argv(wargv).out))      # before any producer import
            mode = cap.RunMode(opts, refs, writer=WRITER, role=parse_writer_argv(wargv).role)
            preflight(wargv, mode, opts["producer_repo"])
            mods = load_modules(opts["producer_repo"], pinned=mode.pinned_code())
            return run(wargv, ref, mods, refs, opts["producer_repo"], definition=opts["definition"], mode=mode)
        except cap.STOP_ERRORS as exc:
            print(json.dumps({"ens_ll5d_b": "STOP", "refused": cap.refusal(exc)}), flush=True)
            return RC_STOP
    p = argparse.ArgumentParser(prog="ens_ll5d_b")
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("rerun-check")
    for k in ("remade", "saved", "manifest", "out"):
        q.add_argument(f"--{k}", type=Path, required=True)
    q.add_argument("--pins-old", required=True, help="the references' pins_sha256 (A3: 5adcd576...)")
    q.add_argument("--pins-new", required=True, help="the bound new pins_sha256")
    q.add_argument("--relocation-verdict", required=True, help="the relocation receipt's verdict (PASS to accept)")
    o = p.parse_args(argv)
    if o.out.exists():
        print(f"refusing to overwrite {o.out}", file=sys.stderr)
        return 3
    try:
        res = rerun_check_dir(o.remade, o.saved, o.manifest, (o.pins_old, o.pins_new), o.relocation_verdict)
    except ec.Refused as exc:
        print(json.dumps({"rerun": "STOP", "refused": str(exc)}))
        return RC_STOP
    ec.write_json_atomic(o.out, res)
    print(json.dumps({"rerun": "PASS" if res["pass"] else "FAIL", "n_checked": res["n_checked"]}))
    return 0 if res["pass"] else RC_STOP


if __name__ == "__main__":
    sys.exit(main())
