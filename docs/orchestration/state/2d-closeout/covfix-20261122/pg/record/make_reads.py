"""make_reads.py -- write record/REPLAY-READS.tsv and record/PG-READS.tsv from ROWS (rounds 16 and 17, RULINGS-A2.md).

Each row's "by" is the code that names it, from read_list.py's closure scan, or "trace:" for a path only the runtime
trace shows (TRACE_ONLY, BY). It prints each list's uncovered and unreached paths (both must be []).
Run: python3 -I -B make_reads.py   (from anywhere)
"""
import importlib.util
import sys
from pathlib import Path

REC = Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("rl", REC / "read_list.py")
RL = importlib.util.module_from_spec(s)
s.loader.exec_module(RL)

H = "/global/homes/j/josephrb"     # $HOME on Perlmutter (the receipts' paths) ...
U = "/global/u2/j/josephrb"        # ... and its real path
CONDA = "/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0"
PS = "/pscratch/sd/j/josephrb"
REPO = f"{PS}/MINERvA-OmniFold"
LAR = "/cvmfs/larsoft.opensciencegrid.org"
# (path, scope, mode, note, drivers); drivers None = both
ROWS = [
    ("/pscratch", "exact", "stat", "the runner's identity check (isdir)", ("pg_replay.sh",)),
    ("/global/common", "exact", "stat", "the runner's identity check (isdir)", ("pg_replay.sh",)),
    (f"{PS}/covfix-pg", "exact", "stat", "REPLAY_PARENT: the replay dir is made under it (the only writes)",
     ("pg_replay.sh",)),
    ("/tmp", "exact", "stat", "named only as <replay>/tmp in the runner's docstring; TMPDIR is under the replay dir",
     ("pg_replay.sh",)),
    (f"{PS}/covfix-pg/products", "tree", "read", "slot 1's private genie_xsec and its UPS files (members-pinned)", None),
    (f"{PS}/s5p-20260926/gen5d_fluxfix", "exact", "stat", "$PHIT, make-flux's --phi-t-dir: the directory itself", None),
    (f"{PS}/s5p-20260926/gen5d_fluxfix/phi_t.npz", "exact", "read",
     "make-flux's phi_t (load_phi_t; pinned PHI_T_SHA256 bbcbade3)", None),
    (f"{PS}/s5p-20260926/gen5d_fluxfix/phi_t.json", "exact", "read", "make-flux's phi_t record (load_phi_t)", None),
    (f"{PS}/s5p-20260926", "exact", "named", "gen5d_flux_reweight.py DEFAULTS (its own CLI only; not used on import)",
     None),
    (f"{PS}/s5p-20260926/gen5d", "exact", "named", "gen5d_flux_reweight.py DEFAULTS (its own CLI only)", None),
    (f"{PS}/s5p-20260926/gen5d/code/tree", "exact", "named", "gen5d_flux_reweight.py DEFAULTS (its own CLI only)", None),
    (REPO, "exact", "named", "gen5d_flux_reweight.py DEFAULTS REPO (its own CLI only)", None),
    (f"{REPO}/2d-unfolding/baseline_flux", "exact", "named",
     "gen5d_flux_reweight.py DEFAULTS (its own CLI only); FLUXU's directory: never opened (round 16)", None),
    (f"{REPO}/3d-unfolding/genie", "exact", "named", "gen5d_flux_reweight.py DEFAULTS (its own CLI only)", None),
    (f"{REPO}/3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job", "exact", "named",
     "gen5d_flux_reweight.py DEFAULTS (its own CLI only)", None),
    (f"{REPO}/MINERvA101/opt/lib", "exact", "named", "gen5d_flux_reweight.py DEFAULTS (its own CLI only)", None),
    (LAR, "tree", "read", "GENIE, genie_xsec, gcc and the UPS setup (manifest- and pin-checked)", None),
    ("/cvmfs/minerva.opensciencegrid.org", "tree", "read",
     "the compat shim's libssl/libcrypto targets (pinned); the revision check", None),
    ("/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/Linux64bit+2.6-2.12-e15/GiBUU/buuinput2019/neutrino/"
     "MINERvA_MEflux.dat", "exact", "named", "gen5d_flux_reweight.py DEFAULTS (its own CLI only)", None),
    (CONDA, "tree", "read", "the conda that activates root_6_28 (setup_salloc_env.sh)", None),
    (f"{H}/.conda/envs/root_6_28", "tree", "read", "the analysis environment, as $HOME names it (setup_salloc_env.sh)",
     None),
    (f"{U}/.conda/envs/root_6_28", "tree", "read", "the analysis environment, at its real path", None),
    (f"{H}/.genie_compatlibs", "tree", "read", "the GENIE compat shim, as $HOME names it (setup_genie_v3.sh)", None),
    (f"{U}/.genie_compatlibs", "tree", "read", "the GENIE compat shim, at its real path (pg_pins.json)", None),
    (f"{H}/.rootrc", "exact", "read", "ROOT's user resource file, if present", None),
    (f"{U}/.rootrc", "exact", "read", "ROOT's user resource file, at its real path", None),
    (f"{H}/.rootmap", "exact", "read", "ROOT's user rootmap probe (seen in the GENIE traces)", None),
    (f"{U}/.rootmap", "exact", "read", "ROOT's user rootmap probe, at its real path", None),
    (f"{H}/.local", "tree", "read", "python's user site (make-flux runs python3 -B, not -s)", None),
    (f"{U}/.local", "tree", "read", "python's user site, at its real path", None),
    ("/global/u1/j/josephrb", "exact", "stat", "the $HOME link chain on the node (B3 run 11: stats only, no read)", None),
    ("/usr", "tree", "read", "system programs and libraries", None),
    ("/bin", "tree", "read", "system programs", None),
    ("/sbin", "tree", "read", "system programs", None),
    ("/lib", "tree", "read", "system libraries", None),
    ("/lib64", "tree", "read", "system libraries and the loader", None),
    ("/etc", "tree", "read", "system configuration (ld.so.cache, nsswitch, localtime)", None),
    ("/opt", "tree", "read", "the node's system software (Cray PE on Perlmutter)", None),
    ("/var/lib/sss", "tree", "read", "the passwd lookup's cache (getpwuid)", None),
    ("/run", "tree", "stat", "runtime sockets and state, looked at only", None),
    ("/proc", "tree", "read", "the kernel's process view (held lexically)", None),
    ("/sys", "tree", "read", "the kernel's device view (held lexically)", None),
    ("/dev", "tree", "read", "devices: null, urandom, the descriptors (held lexically)", None),
]
TRACE_ONLY = {f"{H}/.conda/envs/root_6_28", f"{U}/.conda/envs/root_6_28", f"{H}/.genie_compatlibs", f"{H}/.rootrc",
              f"{U}/.rootrc", f"{H}/.rootmap", f"{U}/.rootmap", f"{H}/.local", f"{U}/.local", "/sbin", "/var/lib/sss",
              "/run", "/opt", "/global/u1/j/josephrb"}
BY = {"/global/u1/j/josephrb": "trace: the $HOME link chain",
      f"{PS}/s5p-20260926/gen5d_fluxfix/phi_t.npz": "trace: genie/gen5d_flux_reweight.py:346 (joined to $PHIT)",
      f"{PS}/s5p-20260926/gen5d_fluxfix/phi_t.json": "trace: genie/gen5d_flux_reweight.py:348 (joined to $PHIT)"}
TITLE = {"pg_replay.sh": "# REPLAY-READS.tsv: every path B3's replay (pg-replay-g2111a.py, pg_replay.sh, all they run) opens,",
         "pg_generate.sh": "# PG-READS.tsv: every path the sealed generation (pg_generate.sh and all it runs) opens,"}


def write(driver, out):
    found = RL.literals(driver)
    rows, lines = [], []
    for path, scope, mode, note, drivers in ROWS:
        if drivers and driver not in drivers:
            continue
        where = sorted({w for p, ws in found.items() if p == path or (scope == "tree" and RL._under(p, path))
                        for w in ws})
        if path in BY:
            by = BY[path]
        elif path in TRACE_ONLY and not where:
            by = "trace: only the runtime trace shows it"
        elif where:
            by = " ".join(w.replace("docs/orchestration/state/2d-closeout/covfix-20261122/pg/", "pg/")
                          .replace("3d-unfolding/genie/", "genie/") for w in where[:3]) \
                + (f" (+{len(where) - 3})" if len(where) > 3 else "")
        else:
            raise SystemExit(f"{path}: no literal reaches it and it is not trace-only")
        rows.append((path, scope, mode, by, note))
    hdr = [TITLE[driver],
           "# executes or looks at outside the run's own directory (round 16, RULINGS-A2.md). Its writes stay in that",
           "# directory (W for pg_generate.sh, the new replay dir for the replay). scope: exact = the path itself,",
           "# tree = it and everything under it. mode: read = opened read-only, executed or looked at; stat = looked",
           "# at only (stat, access, readlink, chdir, an O_PATH open); named = named by the code, never touched. A",
           "# stat of a directory above a read or stat row is allowed too (resolving a path looks at each directory",
           "# on it); nothing else above or beside a row is. by: the code that names it (file:line; genie/ =",
           "# 3d-unfolding/genie/, pg/ = this lane), or trace: a path only the runtime trace shows. Checked",
           "# statically by test_replay_read_list (record/read_list.py) and, for make-flux, at run time by",
           "# pg_verify.py reads-check.",
           "path\tscope\tmode\tby\tnote"]
    lines = hdr + ["\t".join(r) for r in rows]
    (REC / out).write_text("\n".join(lines) + "\n")
    unc, unr = RL.check([(r[0], r[1], r[2], r[3]) for r in rows], found)
    print(out, "rows", len(rows), "uncovered", unc, "unreached", unr)


write("pg_replay.sh", "REPLAY-READS.tsv")
write("pg_generate.sh", "PG-READS.tsv")
