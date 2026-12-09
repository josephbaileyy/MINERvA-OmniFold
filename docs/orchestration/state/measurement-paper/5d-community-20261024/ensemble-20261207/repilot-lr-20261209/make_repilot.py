"""The m5-m7 RE-PILOT (the director's decision (A), 2026-12-09): limitation-resolver's three pilot members (m5
``s5p_nullexp``, m6 ``s5n_pseudo``, m7 ``pvl_unfold``) run again, main pass and repeat pass, on the changed
``ens_capture.py`` (C-UNION (b) in ``side()``). Everything that runs is the merged pilot package's own code, unchanged:
``../pilot-20261208/run_pilot.py``, ``sbatch_pilot.sh``, ``pilot_refs.py``, and its member rows
``tables/lr-members.json``. This generator writes only the parts that must differ, each derived from the pilot's
file by exact substitutions whose counts are asserted:

* ``repilot_login.sh`` from ``pilot_login.sh``: job prefix ``ensrepilot``, PW ``ensemble-repilot-lr-20261209``, roster
  ``m5,m6,m7``, its TABLES block and bound heredoc (filled below), and the start estimate after the release
  (``squeue --start``, ``SQUEUE_START``; the director, 2026-12-09);
* ``repilot_fetch.sh`` from ``pilot_fetch.sh``: the PW;
* ``connect_repilot.sh`` from ``connect_pilot.sh``: the scripts it sends and their pins, the OUT root, and the
  blinding scan, which also covers this package's ``tables/``;
* ``tables/repilot-table.json``: ``pilot-members.json``'s kinematics-table step and fence, with NO attempt.
  ``run_pilot.load_tables`` needs exactly one table entry and one fence across the tables. The table step is the
  pilot's own (ensemble_data ``--make-table``, minutes, about 1.1 GB scratch). No re-pilot member reads it.

Then the pins, as the pilot's ``fill_pins.py`` fills them: the TABLES block (``lr-members.json`` and
``repilot-table.json`` with their sha256s; FLUX_SCHEDULED 0, since member 3 is not in the roster); the bound heredoc
(the pilot's ``fill_pins.bound_files()`` at this checkout, plus ``repilot-table.json``); and the launcher's SL_SHA and
SF_SHA. ``--check`` writes nothing and exits 1 if any file would change.

    python3 -I make_repilot.py [--check]
"""
import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "pilot-20261208"
REPO = HERE.parents[6]
REL, PREL = HERE.relative_to(REPO).as_posix(), PILOT.relative_to(REPO).as_posix()
ROSTER = "m5,m6,m7"
PW = "ensemble-repilot-lr-20261209"
J = "ensrepilot"
OUTROOT = "/Users/josephbailey/lr-data/ensemble-repilot"
TABLE = HERE / "tables/repilot-table.json"
LOGIN, FETCH, LAUNCHER = HERE / "repilot_login.sh", HERE / "repilot_fetch.sh", HERE / "connect_repilot.sh"
LR_ROWS = PILOT / "tables/lr-members.json"
#: The start estimate, right after the release and in the same connect (the director, 2026-12-09: the pilot had none).
#: It goes to stdout, which the launcher keeps as the committed OUT. The jobs are already submitted here, so a failed
#: squeue is reported with its rc, never a STOP (a STOP would scancel two submitted jobs over a missing estimate).
SQUEUE_START = ("# the start estimate, into the OUT (the director, 2026-12-09); the jobs exist now, so a failure is reported, not a STOP\n"
                "sqs=$(squeue -j \"$main,$rep\" --start -o '%i %T %r %S' 2>&1); sqrc=$?\n"
                "echo \"squeue-start rc=$sqrc: [$(printf '%s' \"$sqs\" | tr '\\n' ';')]\"\n")

_spec = importlib.util.spec_from_file_location("pilot_fill_pins", PILOT / "fill_pins.py")
pilot_fill = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pilot_fill)


def sha(path_or_bytes):
    b = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    return hashlib.sha256(b).hexdigest()


def subst(src, pairs, name):
    for old, new, count in pairs:
        n = src.count(old)
        if n != count:
            raise SystemExit(f"REFUSED: {name}: {old!r} occurs {n} times, not {count}")
        src = src.replace(old, new)
    return src


def table_doc():
    pm = json.loads((PILOT / "tables/pilot-members.json").read_text())
    if pm.get("schema") != "ensemble-pilot-tables/1" or not pm.get("table") or not pm.get("fence"):
        raise SystemExit("REFUSED: pilot-members.json has no table entry or fence")
    rows = json.loads(LR_ROWS.read_text())
    if sorted(a["attempt"] for a in rows["attempts"]) != ROSTER.split(","):
        raise SystemExit(f"REFUSED: lr-members.json's attempts are not {ROSTER}")
    if rows.get("table") is not None or rows.get("fence"):
        raise SystemExit("REFUSED: lr-members.json carries a table entry or a fence")
    doc = {"schema": "ensemble-pilot-tables/1", "attempts": [], "table": pm["table"], "fence": pm["fence"],
           "from": {"path": f"{PREL}/tables/pilot-members.json", "sha256": sha(PILOT / "tables/pilot-members.json")},
           "note": "The pilot's kinematics-table step and fence only: run_pilot.load_tables needs exactly one table "
                   "entry and one fence. The m5-m7 re-pilot (decision (A), 2026-12-09) runs no member from this file."}
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def login_src(table_bytes):
    src = (PILOT / "pilot_login.sh").read_text()
    src = subst(src, [
        ("# The ENSEMBLE pilot's login step (saul), sent on stdin by connect_pilot.sh as `bash -s <M> submit`.",
         "# The m5-m7 RE-PILOT's login step (saul), sent on stdin by connect_repilot.sh as `bash -s <M> submit`.\n"
         "# GENERATED by repilot-lr-20261209/make_repilot.py from pilot-20261208/pilot_login.sh (decision (A),\n"
         "# 2026-12-09): only the job prefix, PW, roster, TABLES block, bound heredoc and start estimate differ.", 1),
        ("no enspilot_ job is queued", f"no {J}_ job is queued", 1),
        ("\nJ=enspilot\n", f"\nJ={J}\n", 1),
        ("\nPW=$P/ensemble-pilot-20261208\n", f"\nPW=$P/{PW}\n", 1),
        ("\nROSTER=m1-float32,m1-float64,m2-float32,m3-float32,m4-float32,m5,m6,m7   # declaration §6: members 1-7\n",
         f"\nROSTER={ROSTER}   # the re-pilot of limitation-resolver's members 5-7 (decision (A), 2026-12-09)\n", 1),
        ('\necho "SUBMITTED main=$main repeat=$rep"\n', "\n" + SQUEUE_START + 'echo "SUBMITTED main=$main repeat=$rep"\n', 1),
    ], "pilot_login.sh")
    tables = (f'TABLES="{PREL}/tables/lr-members.json:{sha(LR_ROWS)} '
              f'{REL}/tables/repilot-table.json:{sha(table_bytes)}"\nFLUX_SCHEDULED=0\n')
    src, n = re.subn(r"(# --- TABLES[^\n]*\n).*?(# --- end TABLES\n)", lambda m: m[1] + tables + m[2], src,
                     count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no TABLES block")
    files = sorted(set(pilot_fill.bound_files()) | {f"{REL}/tables/repilot-table.json"})
    sums = "".join(f"{sha(table_bytes) if f == REL + '/tables/repilot-table.json' else sha(REPO / f)}  {f}\n"
                   for f in files)
    src, n = re.subn(r"(<<'SUMS'\n).*?(\nSUMS\n)", lambda m: m[1] + sums.rstrip("\n") + m[2], src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no SUMS heredoc")
    return src


def fetch_src():
    return subst((PILOT / "pilot_fetch.sh").read_text(), [
        ("# The ENSEMBLE pilot's fetch (saul), sent on stdin by connect_pilot.sh as `bash -s fetch`.",
         "# The m5-m7 RE-PILOT's fetch (saul), sent on stdin by connect_repilot.sh as `bash -s fetch`. GENERATED by\n"
         "# repilot-lr-20261209/make_repilot.py from pilot-20261208/pilot_fetch.sh: only the PW differs.", 1),
        ("\nPW=/pscratch/sd/j/josephrb/ensemble-pilot-20261208\n", f"\nPW=/pscratch/sd/j/josephrb/{PW}\n", 1),
    ], "pilot_fetch.sh")


def launcher_src(login_sha, fetch_sha):
    src = subst((PILOT / "connect_pilot.sh").read_text(), [
        ("# The ENSEMBLE pilot's laptop launcher: ONE attached connect to saul per call.",
         "# The m5-m7 RE-PILOT's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         "# repilot-lr-20261209/make_repilot.py from pilot-20261208/connect_pilot.sh: only the scripts sent and their\n"
         "# pins, the OUT root and the blinding scan's table directories differ.", 1),
        ("#   connect_pilot.sh <sha256", "#   connect_repilot.sh <sha256", 2),
        ("# submit sends pilot_login.sh", "# submit sends repilot_login.sh", 1),
        ("# pilot_fetch.sh as `bash -s fetch`", "# repilot_fetch.sh as `bash -s fetch`", 1),
        ("\nOUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-pilot\n", f"\nOUTROOT={OUTROOT}\n", 1),
        ("\nSL=$HERE/pilot_login.sh\nSF=$HERE/pilot_fetch.sh\n", "\nSL=$HERE/repilot_login.sh\nSF=$HERE/repilot_fetch.sh\n", 1),
        ('on && (index($2, "/pilot-20261208/tables/") || index($2, "/pilot-20261208/lr/"))',
         'on && (index($2, "/pilot-20261208/tables/") || index($2, "/pilot-20261208/lr/") || index($2, "/repilot-lr-20261209/tables/"))', 1),
    ], "connect_pilot.sh")
    for key, value in (("SL_SHA", login_sha), ("SF_SHA", fetch_sha)):
        src, n = re.subn(rf"^{key}=.*$", f"{key}={value}", src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"REFUSED: no {key}= line")
    return src


def build():
    table = table_doc()
    login = login_src(table).encode()
    fetch = fetch_src().encode()
    launcher = launcher_src(sha(login), sha(fetch)).encode()
    return {TABLE: table, LOGIN: login, FETCH: fetch, LAUNCHER: launcher}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    out = build()
    drift = [p.relative_to(HERE).as_posix() for p, b in out.items() if not p.exists() or p.read_bytes() != b]
    if a.check:
        print("repilot: " + ("DRIFT in " + ", ".join(drift) if drift else "OK"))
        return 1 if drift else 0
    for p, b in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        if p.suffix == ".sh":
            p.chmod(0o755)
    for p in out:
        print(f"{sha(p)}  {p.relative_to(HERE).as_posix()}")
    print(f"changed: {', '.join(drift) or 'nothing'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
