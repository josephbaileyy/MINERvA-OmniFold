#!/usr/bin/env python3
"""EAVAIL139 binding U1: the wave-1 U job driver. It is binding 3's reviewed driver (eavail139_b3_job.py, imported
unmodified) plus ONE step kind, `rerun`, which runs a historical producer with only its input paths and pins changed.

Usage: eavail139_u1_job.py CONFIG          (the job script checks CONFIG's sha256 first, as binding 3's does)

A `rerun` step (EAVAIL139-BINDING-U1.md section 2) declares:
  tool, tool_cwd     the historical producer, a code file of the config, run as [python, -B, tool] + argv;
  subcommand         optional: the one bare token allowed, first (fd_ct_period_inputs.py unfold);
  argv               then "--flag value" pairs or "--flag=value" tokens (the historical --pairs=-:- form), nothing else;
  flags              the EXACT flag set the argv must carry (a missing or extra flag refuses before the child starts);
  input_flags        flags whose value is a file the tool reads: each must be a file this run verified, staged,
                     copied (copy_dst) or produced (a rerun output), at the identity recorded then;
  input_files        further files the tool reads that no flag names (bank members): the same rule;
  input_dirs         directories whose members are input_files (--bank, --weights-dir): their identity (ino, dev,
                     mtime, ctime) is taken before the child and must be unchanged after it (nothing added or renamed);
  sha_flags          {"--expect-x-sha256": "--x"}: the value must equal the PINNED sha of the file "--x" names (or of
                     a declared input file, when no flag names it); EVERY flag ending in -sha256 must be one of them;
  out_flag, out_dir  the flag naming the output directory, which must be out_dir: new, under cfg["out"] (out_flag
                     None: the producer is given named output files under out_dir, which must not exist before it);
  outputs            the files the tool must write (under out_dir); each is hashed after it and recorded.
Every input is bracketed by its full identity before the child starts and after it ends (as the re-dump is).
"""
import os
import stat as stat_mod
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "binding3"))
import eavail139_b3_job as base  # noqa: E402

Refused, STOP, PREFLIGHT = base.Refused, base.STOP, base.PREFLIGHT
RERUN_KEYS = {"name", "kind", "tool", "tool_cwd", "argv", "subcommand", "flags", "input_flags", "input_files",
              "input_dirs", "aux_dirs", "absent_files", "sha_flags", "out_flag", "out_dir", "outputs", "inputs"}
SHA_FROM_RUN = "__SHA__"      # a sha_flags value filled at run time from the target's pinned or produced sha
IDENT = ("ino", "dev", "size", "mtime_ns", "ctime_ns")


def ident(st):
    return (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def dir_ident(st):
    return (st.st_ino, st.st_dev, st.st_mtime_ns, st.st_ctime_ns)


def parse_flags(s):
    """an optional declared subcommand first, then --flag value pairs or --flag=value tokens; a bare value, a repeated
    flag or an empty flag refuses"""
    argv, out, i = s["argv"], {}, 0
    if s.get("subcommand") is not None:
        if argv[:1] != [s["subcommand"]]:
            raise Refused(STOP, f"{s['name']}: argv does not start with its subcommand {s['subcommand']!r}")
        i = 1
    while i < len(argv):
        a = argv[i]
        if not isinstance(a, str) or not a.startswith("--") or len(a) < 3:
            raise Refused(STOP, f"{s['name']}: argv token {a!r} is not a --flag")
        if "=" in a:
            k, v = a.split("=", 1)
            i += 1
        else:
            if i + 1 >= len(argv):
                raise Refused(STOP, f"{s['name']}: {a} has no value")
            k, v = a, argv[i + 1]
            if v.startswith("--"):                    # read u1-r1 (MINOR): a flag is never a value
                raise Refused(STOP, f"{s['name']}: {a} has the flag {v!r} as its value")
            i += 2
        if k in out:
            raise Refused(STOP, f"{s['name']}: {k} is repeated")
        out[k] = v
    if set(out) != set(s["flags"]):
        raise Refused(STOP, f"{s['name']}: argv flags {sorted(out)} are not exactly {sorted(s['flags'])}")
    return out


def known_files(produced):
    """{path: (identity, pinned sha or None, kind)} for every file this run verified, staged, copied or produced"""
    out = {}
    for rec in produced.values():
        if rec.get("verified"):
            out[rec["verified"]] = (tuple(rec[k] for k in IDENT), rec.get("sha256"), "verified")
        if rec.get("staged"):
            out[rec["staged"]] = (tuple(rec[k] for k in IDENT), rec.get("sha256"), "staged")
        if rec.get("copy_dst"):
            out[rec["copy_dst"]] = (tuple(rec["copy_" + k] for k in IDENT), rec.get("copy_sha256"), "copy")
        for p, (idn, sha) in rec.get("rerun_outputs", {}).items():
            out[p] = (tuple(idn), sha, "rerun")
    return out


def check_binding(cfg, s, flags):
    """read u1-r1: the producer is a code-map file inside a pinned tree; every absolute path a flag carries is declared
    (an input, an input or aux directory, the output directory or a path under it); no declared directory is related
    to a protected path; bytecode caches are read from an absent prefix only"""
    tool, cwd = s["tool"], s["tool_cwd"]
    trees = [cfg["deploy"]] + sorted(cfg.get("hist_pins", {}))
    within = lambda x, t: x == t or base.under(x, t)
    if tool not in cfg["code"] or not base.under(tool, cwd) or not any(within(cwd, t) for t in trees):
        raise Refused(STOP, f"{s['name']}: the producer {tool} is not a code-map file inside a pinned tree")
    pre = cfg.get("env", {}).get("PYTHONPYCACHEPREFIX")
    if not (pre and base.under(pre, cfg["stage_dir"]) and not os.path.lexists(pre)):
        raise Refused(STOP, f"{s['name']}: PYTHONPYCACHEPREFIX must name an absent path under {cfg['stage_dir']}")
    for d in list(s.get("input_dirs", [])) + list(s.get("aux_dirs", [])):
        if any(base.related(d, q) for q in cfg["protected"]):
            raise Refused(STOP, f"{s['name']}: the directory {d} is related to a protected path")
    for d in s.get("aux_dirs", []):
        if not any(within(d, t) for t in trees):
            raise Refused(STOP, f"{s['name']}: the aux directory {d} is not inside a pinned tree")
    od = s["out_dir"]
    declared = set(s.get("inputs", [])) | set(s.get("input_dirs", [])) | set(s.get("aux_dirs", []))
    # read u1-r2: paths are compared as strings, so every path is absolute and normalized (no "..", ".", "//", no
    # relative data file a producer would resolve against its working directory)
    data_ext = (".npz", ".npy", ".root", ".json", ".txt", ".tsv")
    for v in list(flags.values()) + sorted(declared) + [od] + list(s.get("outputs", [])) + list(s.get("absent_files", [])):
        if ("/" in v or v.endswith(data_ext)) and not (v.startswith("/") and os.path.normpath(v) == v and "//" not in v):
            raise Refused(STOP, f"{s['name']}: {v!r} is not an absolute, normalized path")
    loose = [v for v in flags.values() if v.startswith("/") and v not in declared and not within(v, od)]
    if loose:
        raise Refused(STOP, f"{s['name']}: the flag paths {loose} are not declared inputs, directories or outputs")
    for d in s.get("input_dirs", []):                # read u1-r2: a directory operand is where verified files live
        if not any(os.path.dirname(f) == d for f in s.get("input_files", [])):
            raise Refused(STOP, f"{s['name']}: the input dir {d} holds none of its verified input files")
        if d not in cfg.get("reused_dirs", []):       # read u1-r3: only a directory the config declares at top level
            raise Refused(STOP, f"{s['name']}: the input dir {d} is not one of the config's reused_dirs")


def step_rerun(cfg, s, produced, log):
    if set(s) - RERUN_KEYS:
        raise Refused(STOP, f"{s['name']}: unknown rerun keys {sorted(set(s) - RERUN_KEYS)}")
    flags = parse_flags(s)
    check_binding(cfg, s, flags)
    known = known_files(produced)
    reads = [flags[f] for f in s.get("input_flags", [])] + list(s.get("input_files", []))
    if sorted(set(reads)) != sorted(set(s.get("inputs", []))):
        raise Refused(STOP, f"{s['name']}: its declared inputs are not exactly its input flags and input files")
    held = {}
    for p in reads:
        st = os.lstat(p) if os.path.lexists(p) else None
        if p not in known or st is None or not stat_mod.S_ISREG(st.st_mode) or ident(st) != known[p][0]:
            raise Refused(STOP, f"{s['name']}: input {p} is not a file this run verified or produced, at its identity")
        held[p] = ident(st)
        if known[p][2] in ("copy", "rerun") and base.sha256_nofollow(p) != known[p][1]:
            raise Refused(STOP, f"{s['name']}: input {p} is not at the sha its producer recorded")   # read u1-r1
    absent = list(s.get("absent_files", []))
    if any(os.path.lexists(q) for q in absent):
        raise Refused(STOP, f"{s['name']}: a must-be-absent file exists: {[q for q in absent if os.path.lexists(q)]}")
    unchecked = [f for f in flags if f.endswith("-sha256") and f not in s.get("sha_flags", {})]
    if unchecked:
        raise Refused(STOP, f"{s['name']}: {unchecked} carry a sha the driver would not check against a pin")
    argv = list(s["argv"])
    for k, src in s.get("sha_flags", {}).items():     # src: an input flag, or a declared input file no flag names
        target = flags.get(src) if src in s.get("input_flags", []) else (src if src in s.get("input_files", []) else None)
        if target is not None and flags.get(k) == SHA_FROM_RUN and base.is_sha(known[target][1]):
            flags[k] = known[target][1]               # filled from the run's own record (binding 3's unit-sha rule)
            argv = [f"{k}={flags[k]}" if t == f"{k}={SHA_FROM_RUN}" else t for t in argv]
            argv = [flags[k] if t == SHA_FROM_RUN and i > 0 and argv[i - 1] == k else t for i, t in enumerate(argv)]
        if target is None or not base.is_sha(flags.get(k)) or known[target][1] != flags[k]:
            raise Refused(STOP, f"{s['name']}: {k} {flags.get(k)!r} is not the pinned sha of {src}")
    dirs = {}
    for d in s.get("input_dirs", []):
        st = os.lstat(d) if os.path.lexists(d) else None
        if st is None or not stat_mod.S_ISDIR(st.st_mode):
            raise Refused(STOP, f"{s['name']}: input dir {d} is not a directory")
        dirs[d] = dir_ident(st)
    od = s["out_dir"]                                 # out_flag None: the producer writes named files into od
    if (s["out_flag"] is not None and flags.get(s["out_flag"]) != od) or not base.under(od, cfg["out"]) \
            or os.path.lexists(od):
        raise Refused(STOP, f"{s['name']}: {s['out_flag']} must be the new directory {od} under {cfg['out']}")
    if not s["outputs"] or any(not base.under(p, od) for p in s["outputs"]):
        raise Refused(STOP, f"{s['name']}: its outputs must lie under {od}")
    try:                                              # read u1-r2: the driver makes the new, empty output directory
        os.mkdir(od, 0o700)                           # itself (exclusively), so a producer that does not is served
    except OSError as e:
        raise Refused(STOP, f"{s['name']}: cannot create the new output directory {od}: {e}") from None
    rc, sout, err = base.run_proc(cfg, s, [cfg["python"], "-B", s["tool"]] + argv, s["tool_cwd"])
    log[-1]["rc"] = rc
    base.signal_stop(s, rc)
    for p, b in held.items():                         # unchanged across the producer's read
        st = os.lstat(p) if os.path.lexists(p) else None
        if st is None or ident(st) != b:
            raise Refused(STOP, f"{s['name']}: input {p} changed while the producer ran")
    for d, b in dirs.items():
        st = os.lstat(d) if os.path.lexists(d) else None
        if st is None or dir_ident(st) != b:
            raise Refused(STOP, f"{s['name']}: input dir {d} changed while the producer ran")
    if any(os.path.lexists(q) for q in absent):
        raise Refused(STOP, f"{s['name']}: a must-be-absent file appeared while the producer ran")
    if rc != 0:
        raise Refused(STOP, f"{s['name']}: the producer exited {rc}: " + " | ".join((err or sout).splitlines()[-3:]))
    outs = {}
    for p in s["outputs"]:
        st = os.lstat(p) if os.path.lexists(p) else None
        if st is None or not stat_mod.S_ISREG(st.st_mode) or st.st_nlink != 1 or os.path.realpath(p) != p:
            raise Refused(STOP, f"{s['name']}: the producer wrote no regular, single-link {p} (at its own real path)")
        sha = base.sha256_nofollow(p)
        if ident(os.lstat(p)) != ident(st):
            raise Refused(STOP, f"{s['name']}: {p} changed while it was hashed")
        outs[p] = (ident(st), sha)
    log[-1]["outputs"] = {p: sha for p, (_, sha) in outs.items()}
    produced[s["name"]] = {"rerun_outputs": outs}
    return {"outputs": log[-1]["outputs"]}


_base_run_step = base.run_step


def run_step(cfg, s, produced, log):
    if s.get("kind") != "rerun":
        return _base_run_step(cfg, s, produced, log)
    log.append({"step": s["name"], "kind": "rerun", "start": base.utc()})
    t0 = time.time()
    body = step_rerun(cfg, s, produced, log)
    log[-1].update({"seconds": round(time.time() - t0, 1), "end": base.utc()})
    return body


_base_step_verify = base.step_verify


def step_verify(cfg, s, produced, log):
    """binding 3's verify, plus the pinned sha kept beside the identity (a rerun's sha_flags compare against it)"""
    body = _base_step_verify(cfg, s, produced, log)
    produced[s["name"]]["sha256"] = s["sha256"]
    return body


base.KINDS = base.KINDS + ("rerun",)
base.run_step = run_step
base.step_verify = step_verify
main = base.main

if __name__ == "__main__":
    sys.exit(main())
