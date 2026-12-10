"""The LL5D pilot part's generator (ens-build, 2026-12-10; DESIGN.md is the spec and its rulings).

Every file this package derives is written here, from committed sources, by exact substitutions whose counts are
asserted (pilot-c's ``make_pilot_c.py`` precedent). The substitution lists ARE the allowlist of change classes: the
test re-derives each file and refuses any other byte. Nothing below types a digest or a member name that a committed
file already states; each one is parsed from its source and the source is named.

STEP 1. Two outputs are REGENERATED, never committed, exactly as the LL5D launch package treats its
class table (its README, "The class table is regenerated, not committed"): they name member products by file name,
which the receipt-artifact gate reads as bare citations of missing files, and the toy's ``--items`` token, which
test_ll5d Seeds refuses in a tracked file. Only their sha256 is committed (``tables/SHA256SUMS``); the login
regenerates them with ``--out`` and refuses other bytes. The generator is deterministic.


* ``tables/central/argv.json``: the data central's producer argv. It is pilot-20261208's m1-float32 argv.json with
  ONE substitution, ``--pairs=1:101`` -> ``--pairs=-:-``. That is ``s2-num-tasks.tsv:2``'s task ``n1_data_ctrl``
  pair ``-:-`` (``data_b-_j-``), moved onto the staged inputs exactly as m1 was moved from line 6. The re-derivation
  from the TSV line is the test's.
* ``tables/endpoints.json``: §8 run 3's ten endpoint side files. Each path and sha256 is parsed from the committed
  final fetch (``lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out``) with its line number. The job reads
  them IN PLACE and refuses on a mismatch (the director, ruling 1).
* ``tables/pilot-part-members.json``: the four attempts, all in wave 1. The first three are rows of the LL5D class
  table (``make_launch_tables.build`` at the login's pinned COMMIT and PRODUCER, checked against
  ``ll5d-launch-20261209/tables/SHA256SUMS``). Their commands come from ``run_ll5d_launch.step_cmd``, the production
  builder. pilot-c's table step and fence are carried unchanged.
  - member 8: the toy row named at ENSEMBLE-DECLARATION.md §6, row 8;
  - member 9: ``ll5d_ar23_central_T`` (§6 row 9);
  - the clipmean extra ``ll5d_ar23_clipmean_all`` (LR, 2026-12-10), unnamed in the launch gate;
  - the data central, from pilot-c's m1-float32 row (stage --input-root pairs included) with the central's argv and
    its tape reference (``RELEASE-MANIFEST.tsv:52``), unnamed in the launch gate.

STEP 2. ``run_pilot_part.py`` (committed): pilot-c's ``run_pilot_c.py`` with DESIGN.md's step-2 change classes
S1-S6 and S8, each one substitution in ``run_src()`` with its asserted count; S7 (C-LAT/C-SURR) waits on tier3's
grader sha. The allowlist test re-derives it and refuses any other byte.

STEP 3. ``sbatch_part.sh``, ``login_part.sh``, ``fetch_part.sh`` and ``connect_part.sh`` (committed): pilot-c's
generated scripts with substitutions (asserted counts) for the names, the tables regenerated at the login and passed
by absolute PATH:SHA, the driver's three options, and the sealed directory ``<PW>.sealed`` outside PW. The login's
bound heredoc is written from this checkout.

``--check`` writes nothing and exits 1 if a committed file (argv.json, the driver, the four scripts, SHA256SUMS)
would change. ``--out DIR`` writes
the two regenerated tables into DIR (refusing existing files) after checking them against SHA256SUMS.

    python3 -I -B make_pilot_part.py [--check | --write | --out DIR]
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
PILOT, PILOT_C, LAUNCH = ENS / "pilot-20261208", ENS / "pilot-c-20261209", ENS / "ll5d-launch-20261209"
LATREDUMP = ENS / "lateral-redump-20261209"
DECLARATION = ENS / "ENSEMBLE-DECLARATION.md"
RELEASE = HERE.parents[1] / "release-finegrid-20261207/RELEASE-MANIFEST.tsv"
S2_TASKS = REPO / "docs/orchestration/state/s5p/s2-num-tasks.tsv"
FETCH = LATREDUMP / "run3-fetch-20261210T204139Z/s.out"
PW_LAT = "/pscratch/sd/j/josephrb/ensemble-latredump-20261210b"
EXTRA = "ll5d_ar23_clipmean_all"            # LR, 2026-12-10 (DESIGN.md): "all" bounds "minus2" within the tune
CENTRAL = "data_b-_j-"
N_ENDPOINTS = 10


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def sha(b):
    return hashlib.sha256(b).hexdigest()


def subst(src, pairs, name):
    for old, new, count in pairs:
        n = src.count(old)
        if n != count:
            raise SystemExit(f"REFUSED: {name}: {old!r} occurs {n} times, not {count}")
        src = src.replace(old, new)
    return src


def dump(doc):
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def login_pins():
    """COMMIT and PRODUCER as the LL5D launch login pins them (ll5d_login.sh), never typed here."""
    text = (LAUNCH / "ll5d_login.sh").read_text()
    out = {}
    for key in ("COMMIT", "PRODUCER"):
        found = re.findall(rf"^{key}=([0-9a-f]{{40}})\s", text, re.M)
        if len(found) != 1:
            raise SystemExit(f"REFUSED: ll5d_login.sh pins {key} {len(found)} times, not once")
        out[key] = found[0]
    return out


def class_table():
    """The LL5D class table, built in process by the launch package's own generator and checked against its
    committed SHA256SUMS (the bytes ``make_launch_tables.main`` writes)."""
    mlt = load("make_launch_tables", LAUNCH / "make_launch_tables.py")
    pins = login_pins()
    table, _manifest = mlt.build(REPO, pins["COMMIT"], pins["PRODUCER"])
    raw = (json.dumps(table, indent=1, sort_keys=True) + "\n").encode()
    sums = dict(reversed(line.split()) for line in (LAUNCH / "tables/SHA256SUMS").read_text().splitlines() if line)
    if sums.get("ll5d-launch.json") != sha(raw):
        raise SystemExit(f"REFUSED: the regenerated class table is {sha(raw)}, not SHA256SUMS' "
                         f"{sums.get('ll5d-launch.json')}")
    return table, sha(raw), pins


def declared_member(n):
    """The member name of ENSEMBLE §6's row n, parsed from the declaration's roster table."""
    rows = re.findall(rf"^\| {n} \| `ll5d_b` \| `(ll5d_[A-Za-z0-9_]+)` \|", DECLARATION.read_text(), re.M)
    if len(rows) != 1:
        raise SystemExit(f"REFUSED: ENSEMBLE §6 has {len(rows)} ll5d_b rows numbered {n}, not 1")
    return rows[0]


def central_argv():
    src = (PILOT / "tables/attempts/m1-float32/argv.json").read_text()
    return subst(src, [('"--pairs=1:101"', '"--pairs=-:-"', 1)], "m1-float32/argv.json").encode()


def central_reference():
    """RELEASE-MANIFEST.tsv's central row (line 52): its sha256, bytes and tape location."""
    lines = RELEASE.read_text().splitlines()
    head = lines[0].split("\t")
    row = dict(zip(head, lines[51].split("\t")))
    if row.get("file_name") != f"{CENTRAL}.npz" or row.get("set") != "central":
        raise SystemExit(f"REFUSED: RELEASE-MANIFEST.tsv:52 is not the central {CENTRAL}.npz row")
    tar, sep, member = row["location"].removeprefix("hpss:").partition("#")
    if not sep or not tar.endswith(".tar"):
        raise SystemExit(f"REFUSED: RELEASE-MANIFEST.tsv:52's location {row['location']!r} is not tar#member")
    return {"bytes": int(row["bytes"]), "hpss_tar": tar, "member": member, "sha256": row["sha256"]}


def endpoints():
    """§8 run 3's ten main side files, each with its sha256 and line in the committed final fetch."""
    pat = re.compile(rf"^([0-9a-f]{{64}})  ({re.escape(PW_LAT)}/main/([A-Za-z_]+_[01])/product/ensemble-union/"
                     r"lat_\3_b-_j-\.union\.npz)$")
    rows = []
    for i, line in enumerate(FETCH.read_text().splitlines(), 1):
        m = pat.match(line)
        if m:
            rows.append({"endpoint": m.group(3), "path": m.group(2), "sha256": m.group(1), "line": i})
    if len(rows) != N_ENDPOINTS or len({r["endpoint"] for r in rows}) != N_ENDPOINTS:
        raise SystemExit(f"REFUSED: the fetch lists {len(rows)} main side files, not {N_ENDPOINTS} distinct")
    return {"schema": "ensemble-ll5d-pilot-part-endpoints/1",
            "source": {"path": FETCH.relative_to(REPO).as_posix(), "sha256": sha(FETCH.read_bytes())},
            "note": f"GENERATED by {REL}/make_pilot_part.py: §8 run 3's main side files, read IN PLACE by the job; "
                    "each read re-hashes and refuses a mismatch (the director, 2026-12-10).",
            "endpoints": sorted(rows, key=lambda r: r["endpoint"])}


def ll5d_rows(table, rll):
    by_name = {m["name"]: m for m in table["members"]}
    picks = [(8, declared_member(8)), (9, declared_member(9)), ("clipmean-extra", EXTRA)]
    rows = []
    for member, name in picks:
        m = by_name.get(name)
        if m is None or m["set"] != "rerun":
            raise SystemExit(f"REFUSED: {name} is not a rerun-set row of the class table")
        row = rll.attempt(m)
        row.update({
            "member": member, "wave": 1, "product": m["product"], "producer_commit": table["producer_commit"],
            "reference_tape": m["reference_tape"], "make_out": True, "threads": table["world"]["threads"],
            "cmd": rll.step_cmd(table, Path("{W}"), Path("{PROD}"), Path("{REF}"), m, "{OUT}", None),
            "deferred": None, "gate": None, "dtype": None, "inputs_sha256": {}, "reads": {},
            "note": f"the LL5D class table's rerun row {name}; cmd by run_ll5d_launch.step_cmd (production's)."})
        rows.append(row)
    return rows


def central_row(argv_rel, argv_sha, ref):
    pc = json.loads((PILOT_C / "tables/pilot-members.json").read_text())
    m1 = [a for a in pc["attempts"] if a["attempt"] == "m1-float32"]
    if len(m1) != 1:
        raise SystemExit("REFUSED: pilot-c's pilot-members.json has no single m1-float32 row")
    old_argv = "{W}/" + (PILOT / "tables/attempts/m1-float32/argv.json").relative_to(REPO).as_posix()
    old_ref = "{W}/" + m1[0]["reference"]
    text = subst(json.dumps(m1[0], sort_keys=True), [
        (json.dumps(old_argv), json.dumps("{W}/" + argv_rel), 1),
        (json.dumps(old_ref), json.dumps("{REF}/" + ref["member"]), 1),
        (json.dumps(m1[0]["reference_sha256"]), json.dumps(ref["sha256"]), 2),   # the cmd's and the field
        ('"--pairs=1:101"', '"--pairs=-:-"', 1),                                 # producer_argv
    ], "pilot-c m1-float32 row")
    row = json.loads(text)
    row.update({"attempt": "data-central", "member": "data-central", "name": CENTRAL, "wave": 1,
                "reference": "{REF}/" + ref["member"], "reference_tape": ref,
                "inputs_sha256": {argv_rel: argv_sha},
                "note": "the 135 data central, C-BIND against its tape copy (RELEASE-MANIFEST.tsv:52; ENSEMBLE §6). "
                        "pilot-c's m1-float32 row with the central's argv (tables/central/argv.json) and reference."})
    return row


def tables():
    rll = load("run_ll5d_launch", LAUNCH / "run_ll5d_launch.py")
    table, table_sha, pins = class_table()
    argv = central_argv()
    argv_rel = f"{REL}/tables/central/argv.json"
    ref = central_reference()
    pc = json.loads((PILOT_C / "tables/pilot-members.json").read_text())
    doc = {"schema": "ensemble-pilot-tables/1", "table": pc["table"], "fence": pc["fence"],
           "staging_root": pc["staging_root"], "receipt": pc["receipt"], "commit": pc["commit"],
           "flux_addendum": pc["flux_addendum"],
           "class_table": {"sha256": table_sha, "commit": pins["COMMIT"], "producer": pins["PRODUCER"]},
           "attempts": ll5d_rows(table, rll) + [central_row(argv_rel, sha(argv), ref)],
           "note": f"GENERATED by {REL}/make_pilot_part.py: the LL5D pilot part's four attempts (DESIGN.md); "
                   "pilot-c's table step, fence and staging carried unchanged."}
    return {"tables/central/argv.json": argv, "tables/endpoints.json": dump(endpoints()),
            "tables/pilot-part-members.json": dump(doc)}


# ------------------------------------------------------------------------------------------ STEP 2: the driver
# run_pilot_part.py is pilot-c's run_pilot_c.py with the change classes S1-S6 and S8 of DESIGN.md's step-2 list,
# each one exact substitution below with its asserted count. S7 (C-LAT/C-SURR) waits on tier3's grader sha.

S1_HEAD = '''"""GENERATED by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/run_pilot_c.py (its DESIGN.md,
step 2). It differs from run_pilot_c.py only in these change classes, each an exact substitution whose count the
generator asserts:
S2 it imports the LL5D launch package's driver as rll (which imports the FROZEN pilot-20261208/run_pilot.py);
S3 parse() takes --class-table PATH:SHA256 (the login's regenerated ll5d-launch.json), --endpoints PATH:SHA256 (the
   regenerated endpoints.json) and --sealed DIR (absolute, outside --root and --main-root);
S4 every pass runs rll.gates() WHOLE, with which="debug" (in gates() that value skips exactly the plan) and
   set="rerun"; checks each ll5d_b attempt's cmd and C-REPEAT spec against the class table's own step_cmd and
   attempt; and re-hashes Section 8 run 3's ten endpoint side files IN PLACE, after the fence and blinding checks;
S5 an ll5d_b attempt passes only if rll.member_checks() also passes (exact product, side-file controls, C-RERUN by
   rerun-check, zip members);
S6 the record carries ll5d_gates, endpoints, sealed and each ll5d_b attempt's checks;
S8 main() also catches rll.Refused (run_pilot.Refused).
S7 (C-LAT and C-SURR after the members) is not in this revision: it waits on tier3's grader sha.

pilot-c's own header follows.

GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/run_pilot.py. It differs only in SRUN's
'''

S2_IMPORT = '''from pathlib import Path

LAUNCH = Path(__file__).resolve().parent.parent / "ll5d-launch-20261209"
if str(LAUNCH) not in sys.path:
    sys.path.insert(0, str(LAUNCH))
import run_ll5d_launch as rll  # noqa: E402
'''

S3_ARGS = '''    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--class-table", required=True, help="the LL5D class table ll5d-launch.json, PATH:SHA256")
    ap.add_argument("--endpoints", required=True, help="Section 8 run 3's endpoints.json, PATH:SHA256")
    ap.add_argument("--sealed", type=Path, required=True, help="the sealed directory, outside every fetched root")
'''

S3_CHECK = '''    a.roster = [x for x in a.roster.split(",") if x]
    if not a.sealed.is_absolute() or any(r is not None and Path(os.path.abspath(a.sealed)).is_relative_to(
            os.path.abspath(r)) for r in (a.root, a.main_root)):
        ap.error("--sealed must be absolute and outside --root and --main-root (the fetch takes those)")
    return a
'''

S4_FUNCS = '''

#: ll5d-pilot-part S4. The LL5D launch package's gates, called WHOLE (limitation-resolver, 2026-12-10), with
#: which="debug": in run_ll5d_launch.gates that value skips exactly the plan (its load_named and check_plan), and the
#: plan's gate ll5d_pilot_part is the one this pilot part exists to pass. Everything else runs: the table against the
#: committed SHA256SUMS, its sources and pins pair, the producer clone, the reads, the fence, the blinding rule and
#: A3 Section 6's relocation verdict.
ENDPOINTS_SCHEMA = "ensemble-ll5d-pilot-part-endpoints/1"
N_ENDPOINTS = 10


def check_endpoints(spec, wrapper, fence):
    """Section 8 run 3's endpoint side files, read IN PLACE (the director, 2026-12-10): each is fence- and
    blinding-checked before it is touched, must be a regular file (not a link), and must re-hash to the manifest."""
    doc, ref = rll.load_named(spec, ENDPOINTS_SCHEMA)
    rows = doc.get("endpoints") or []
    if len(rows) != N_ENDPOINTS or len({r["endpoint"] for r in rows}) != N_ENDPOINTS \\
            or len({r["path"] for r in rows}) != N_ENDPOINTS:
        raise Refused(f"the endpoint manifest lists {len(rows)} rows, not {N_ENDPOINTS} distinct endpoints")
    roots = fence_roots(wrapper, fence)
    for r in rows:
        check_blinding(f"endpoint {r['endpoint']}", [], [r["path"]], wrapper)
        if not os.path.isabs(r["path"]) or fenced(r["path"], roots):
            raise Refused(f"endpoint {r['endpoint']}: {r['path']} is not absolute or lies under a cov2d protected path")
    out = []
    for r in rows:
        p = Path(r["path"])
        if p.is_symlink() or not p.is_file():
            raise Refused(f"endpoint {r['endpoint']}: {p} is not a regular file")
        got = sha256_file(p)
        if got != r["sha256"]:
            raise Refused(f"endpoint {r['endpoint']}: {p} is {got}, not {r['sha256']}")
        out.append({"endpoint": r["endpoint"], "path": r["path"], "sha256": got, "pass": True})
    return {"manifest": ref, "endpoints": out, "pass": True}


def ll5d_gates(a, wrapper, attempts, fence, out_reloc):
    ll5d = [x for x in attempts if x.get("writer") == rll.WRITER]
    commits = sorted({x["producer_commit"] for x in ll5d})
    if not ll5d or len(commits) != 1:
        raise Refused(f"the ll5d_b attempts name {len(commits)} producer commits, not 1")
    if a.refs is None:
        raise Refused("the ll5d_b attempts need --refs (the tape references)")
    ns = argparse.Namespace(table=a.class_table, wrapper=wrapper, which="debug", set="rerun",
                            producer=producer(a.producers, commits[0]), refs=a.refs.resolve(), python=a.python)
    g = rll.gates(ns, out_reloc)
    if g["table"]["producer_commit"] != commits[0]:
        raise Refused(f"the class table's producer {g['table']['producer_commit']} is not the attempts' {commits[0]}")
    by_name = {m["name"]: m for m in g["members"]}
    for x in ll5d:
        m = by_name.get(x["attempt"])
        if m is None:
            raise Refused(f"{x['attempt']} is not a rerun-set row of the class table")
        want = rll.step_cmd(g["table"], Path("{W}"), Path("{PROD}"), Path("{REF}"), m, "{OUT}", None)
        if x["cmd"] != want or x.get("repeat") != rll.attempt(m)["repeat"]:
            raise Refused(f"{x['attempt']}: its cmd or C-REPEAT spec is not the class table's")
    ends = check_endpoints(a.endpoints, wrapper, fence)
    rec = {"which": "debug", "which_means": "run_ll5d_launch.gates skips exactly the plan (load_named, check_plan)",
           "set": "rerun", "class_table": g["table_ref"], "producer_commit": commits[0], "n_reads": g["n_reads"],
           "relocation_verdict": {"verdict": g["relocation_verdict"], "path": str(out_reloc),
                                  "sha256": sha256_file(out_reloc)},
           "attempts": sorted(x["attempt"] for x in ll5d)}
    return g, ns, rec, ends


def ll5d_member_checks(a, att, out, root):
    """ll5d-pilot-part S5: the launch package's own member checks; any error is a failed check, never a crash."""
    g, ns = a.ll5d
    member = {m["name"]: m for m in g["members"]}[att["attempt"]]
    try:
        return rll.member_checks(g, ns, member, out, root)
    except (Refused, rll.Refused, OSError, ValueError, KeyError) as exc:
        return {"pass": False, "error": f"{type(exc).__name__}: {exc}"}


def launch(cmd, log, srun, python, name):
'''

S4_PREFLIGHT = '''        if a.which == "preflight":
            with tempfile.TemporaryDirectory() as tmp:
                _, _, gates_rec, ends = ll5d_gates(a, wrapper, attempts, fence, Path(tmp) / "relocation.json")
            print(f"preflight: ll5d gates PASS ({gates_rec['n_reads']} reads checked), "
                  f"{len(ends['endpoints'])} endpoints re-hashed", flush=True)
            return 0
'''

S4_MAIN = '''        root.mkdir(parents=True)
        g, ns, record["ll5d_gates"], record["endpoints"] = ll5d_gates(a, wrapper, attempts, fence,
                                                                       root / "relocation.json")
        record["sealed"] = str(a.sealed)
        a.ll5d = (g, ns)
'''

S5_VERDICT = '''                       **read_record(out, att, logs / att["attempt"], rc))
            if att.get("writer") == rll.WRITER:
                row["checks"] = ll5d_member_checks(a, att, out, root)
                if row["verdict"] == "PASS" and not row["checks"]["pass"]:
                    row["verdict"] = "STOP"
'''

S8_CATCH = '''    except (Refused, rll.Refused, OSError, ValueError, KeyError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
'''


#: The step-2 allowlist: (old, new, count) per change class, applied in order to run_pilot_c.py.
RUN_PAIRS = [
    ('"""GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/run_pilot.py. It differs only in SRUN\'s\n',
     S1_HEAD, 1),
    ("import sys\nimport time\n", "import sys\nimport tempfile\nimport time\n", 1),
    ("from pathlib import Path\n", S2_IMPORT, 1),
    ('    ap.add_argument("--python", default=sys.executable)\n', S3_ARGS, 1),
    ('    a.roster = [x for x in a.roster.split(",") if x]\n    return a\n', S3_CHECK, 1),
    ("\n\ndef launch(cmd, log, srun, python, name):\n", S4_FUNCS, 1),
    ('        if a.which == "preflight":\n            return 0\n', S4_PREFLIGHT, 1),
    ("        root.mkdir(parents=True)\n", S4_MAIN, 1),
    ('                       **read_record(out, att, logs / att["attempt"], rc))\n', S5_VERDICT, 1),
    ('    except (Refused, OSError, ValueError, KeyError) as exc:\n        print(f"STOP: {exc}", file=sys.stderr)\n',
     S8_CATCH, 1),
]


def run_src():
    return subst((PILOT_C / "run_pilot_c.py").read_text(), RUN_PAIRS, "run_pilot_c.py").encode()


# ------------------------------------------------------------------------------------- STEP 3: the shell side
# Each script is pilot-c's GENERATED one with exact substitutions (asserted counts). The differences, by class:
# the package's names (PW, job prefix, OUT root, file names); the tables REGENERATED at the login (the class table by
# make_launch_tables.py, the pilot part's by this file's --out), each checked against its committed SHA256SUMS and
# passed by absolute PATH:SHA; the driver's --class-table/--endpoints/--sealed; the sealed directory <PW>.sealed,
# created 0700 by the login, OUTSIDE PW, so no fetch lists it; the bound heredoc at this checkout.

PW_SUBMIT, PW_SMOKE = "ensemble-ll5d-pilot-part-20261210", "ensemble-ll5d-pilot-part-smoke-20261210"
J_SUBMIT, J_SMOKE = "enspilotp", "enspilotps"          # under the enspilot* squeue gate of every pilot login
OUTROOT = "/Users/josephbailey/ens-build-data/ll5d-pilot-part"
HL = LAUNCH.relative_to(REPO).as_posix()
HC = PILOT_C.relative_to(REPO).as_posix()
#: what the job and the login execute or read from the deploy, beside this package's own committed files
BOUND_OTHER = (f"{HC}/check_input_roots.py", f"{HC}/tables/pilot-members.json",
               f"{PILOT.relative_to(REPO).as_posix()}/pilot_refs.py", f"{PILOT.relative_to(REPO).as_posix()}/run_pilot.py",
               f"{PILOT.relative_to(REPO).as_posix()}/tables/attempts/m1-float32/argv.json",
               f"{HL}/ll5d_login.sh", f"{HL}/ll5d_step.py", f"{HL}/make_launch_tables.py", f"{HL}/run_ll5d_launch.py",
               f"{HL}/tables/SHA256SUMS", f"{HL}/tables/rerun-manifest.tsv",
               DECLARATION.relative_to(REPO).as_posix(), RELEASE.relative_to(REPO).as_posix(),
               FETCH.relative_to(REPO).as_posix(), "setup_salloc_env.sh", "nd-unfolding/ess_e/ess_capture.py",
               "nd-unfolding/evw5d/evw5d.py")


def roster():
    return ",".join([declared_member(8), declared_member(9), EXTRA, "data-central"])


def bound_rows(generated):
    """path -> sha256 for the login's bound heredoc: the generated files' bytes from this build, every other file's
    from this checkout (nd-unfolding/ensemble/*.py, tests excluded, read from the tree)."""
    ens = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "nd-unfolding/ensemble").glob("*.py")
                 if not p.name.startswith("test_"))
    own = [f"{REL}/make_pilot_part.py"]
    rows = {f: sha((REPO / f).read_bytes()) for f in (*BOUND_OTHER, *ens, *own)}
    rows.update({f"{REL}/{rel}": sha(b) for rel, b in generated.items()})
    return dict(sorted(rows.items()))


def sbatch_src():
    return subst((PILOT_C / "sbatch_c.sh").read_text(), [
        ("# The COMBINED re-pilot's job script, GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/sbatch_pilot.sh:\n"
         "# only RUN (run_pilot_c.py) and these comments differ. One GPU node, m3246_g. Submitted twice by login_c.sh: the main pass, then\n",
         "# The LL5D pilot part's job script, GENERATED by ll5d-pilot-part-20261210/make_pilot_part.py from\n"
         "# pilot-c-20261209/sbatch_c.sh: RUN is run_pilot_part.py; the class table and endpoint manifest come as two more\n"
         "# arguments (each PATH:SHA under <PW>/tables/, the login's regenerated copies) and the tables as absolute specs; the\n"
         "# driver gets --class-table, --endpoints and --sealed <PW>.sealed/<pass> (outside PW: no fetch lists it).\n"
         "# One GPU node, m3246_g. Submitted twice by login_part.sh: the main pass, then\n", 1),
        ("#   sbatch ... sbatch_c.sh <PW> <M> <main|repeat> <roster> <tables spec> [<tables spec> ...]\n",
         "#   sbatch ... sbatch_part.sh <PW> <M> <main|repeat> <roster> <class table spec> <endpoints spec> <tables spec> [...]\n", 1),
        ("(written by login_c.sh before", "(written by login_part.sh before", 1),
        ("PW=$1; M=$2; PASS=$3; ROSTER=$4; shift 4\n", "PW=$1; M=$2; PASS=$3; ROSTER=$4; CT=$5; EP=$6; shift 6\n", 1),
        (f"\nRUN={HC}/run_pilot_c.py\n", f"\nRUN={REL}/run_pilot_part.py\n", 1),
        ('[ "$#" -ge 1 ] || stop "no tables"\n',
         '[ "$#" -ge 1 ] || stop "no tables"\n'
         'for s in "$CT" "$EP" "$@"; do [[ $s == "$PW"/tables/* && ${s##*:} =~ ^[0-9a-f]{64}$ ]] || stop "$s is not <PW>/tables/...:<sha256>"; done\n'
         '[ -d "$PW.sealed" ] && [ ! -L "$PW.sealed" ] || stop "no sealed directory $PW.sealed"\n', 1),
        ('T=(); for t in "$@"; do T+=(--tables "$W/$t"); done\n',
         'T=(); for t in "$@"; do T+=(--tables "$t"); done\n'
         'X=(--class-table "$CT" --endpoints "$EP" --sealed "$PW.sealed/$PASS")\n', 1),
        ('--roster "$ROSTER" "${T[@]}"\n', '--roster "$ROSTER" "${T[@]}" "${X[@]}"\n', 2),
    ], "sbatch_c.sh")


LOGIN_HEAD = """# The LL5D pilot part's login step (saul), sent on stdin by connect_part.sh as `bash -s <M> submit|smoke`. GENERATED
# by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/login_c.sh. The differences: the package's PWs
# and job prefixes, one roster (ENSEMBLE §6 members 8 and 9, the clipmean extra, the data central) in both modes; the
# tables are REGENERATED from the clone (make_launch_tables.py at the LL5D launch package's pinned COMMIT and PRODUCER,
# then make_pilot_part.py --out), each checked against its committed SHA256SUMS, and passed as absolute PATH:SHA; the
# sealed directory <PW>.sealed is created 0700 beside PW; the preflight is run_pilot_part.py's (rll.gates whole, the
# endpoints re-hashed in place); the job script is sbatch_part.sh. M is the commit that merges this package (named in
# the director's GO). In order, each refusing
# with STOP, and every
"""


def login_src(generated):
    pins = login_pins()
    modes = (
        'case "$MODE" in\n'
        f'  submit) J={J_SUBMIT}; PW=$P/{PW_SUBMIT}; QOS=regular; THIS=3.0; TL=01:30:00 ;;\n'
        f'  smoke)  J={J_SMOKE}; PW=$P/{PW_SMOKE}; QOS=debug; THIS=1.0; TL=00:30:00 ;;\n'
        '  *) echo "STOP mode must be submit or smoke"; exit 2 ;;\n'
        'esac\n'
        f'ROSTER={roster()}\n'
        'FLUX_SCHEDULED=0; SEALED=$PW.sealed; TABLES=\n'
        'DD=$PW/deploy; W=$DD/wrapper\n')
    regen = (
        '"$PYL" -I -B "$W/$HL/make_launch_tables.py" --repo "$W" --commit "$COMMIT" --producer "$PRODUCER" '
        '--out "$PW/tables/class" \\\n  || stop "the class table\'s regeneration"\n'
        '(cd "$PW/tables/class" && sha256sum -c "$W/$HL/tables/SHA256SUMS") || stop "the regenerated class table is not '
        'the LL5D launch package\'s tables/SHA256SUMS"\n'
        '"$PYL" -I -B "$W/$HPP/make_pilot_part.py" --out "$PW/tables/part" || stop "the pilot part\'s tables"\n'
        '(cd "$PW/tables/part" && sha256sum -c "$W/$HPP/tables/SHA256SUMS") || stop "the regenerated pilot-part tables '
        'are not tables/SHA256SUMS"\n'
        'pick() { awk -v f="$2" \'$2 == f {print $1}\' "$1"; }\n'
        'csha=$(pick "$W/$HL/tables/SHA256SUMS" ll5d-launch.json); esha=$(pick "$W/$HPP/tables/SHA256SUMS" endpoints.json)\n'
        'msha=$(pick "$W/$HPP/tables/SHA256SUMS" pilot-part-members.json)\n'
        'for s in "$csha" "$esha" "$msha"; do [[ $s =~ ^[0-9a-f]{64}$ ]] || stop "a SHA256SUMS names no single table digest"; done\n'
        'CT=$PW/tables/class/ll5d-launch.json:$csha; EP=$PW/tables/part/endpoints.json:$esha\n'
        'TABLES=$PW/tables/part/pilot-part-members.json:$msha\n'
        'echo "class table $CT"; echo "endpoints $EP"; echo "tables $TABLES"\n')
    src = subst((PILOT_C / "login_c.sh").read_text(), [
        ("# The COMBINED re-pilot's login step (saul), sent on stdin by connect_c.sh as `bash -s <M> submit|smoke`.\n"
         "# GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_login.sh. The modes differ\n"
         "# only in PW, job prefix, roster, tables, QOS, reservation and time limit (the smoke: debug QOS, TL 0:30, the table\n"
         "# step and one member per wrapper kind). The committed tables' --input-root pairs are checked (check_input_roots.py)\n"
         "# before the preflight. M is the commit that merges this package (named in the director's GO). In order, each refusing\n"
         "# with STOP, and every\n", LOGIN_HEAD, 1),
        ("#   4. PW is reserved by an exclusive mkdir (two concurrent submits cannot share it);\n"
         "#   5. the deploy: a fresh clone at M, clean, the bound blobs, each table's digest; one detached worktree per producer\n"
         "#      commit the tables schedule, each clean at its commit;\n"
         "#   6. the PREFLIGHT (run_pilot.py --pass preflight): the exact ROSTER, committed inputs, producer code pins, every read\n"
         "#      fenced before it is touched, receipted reads by size and mtime_ns;\n"
         "#   7. if the Flux member is scheduled: the staged flux file's sha256; then the tape references of members 5-7\n"
         "#      (pilot_refs.py: hsi get + Python tarfile, never htar), each by size and sha256;\n",
         "#   4. PW is reserved by an exclusive mkdir (two concurrent submits cannot share it), and <PW>.sealed beside it (0700);\n"
         "#   5. the deploy: a fresh clone at M, clean, the bound blobs; the class table and the pilot part's tables REGENERATED\n"
         "#      and checked against their committed SHA256SUMS; one detached worktree per producer commit the tables\n"
         "#      schedule, each clean at its commit; the data central's --input-root pairs (check_input_roots.py);\n"
         "#   6. the PREFLIGHT (run_pilot_part.py --pass preflight): the exact ROSTER, committed inputs, every read fenced\n"
         "#      before it is touched, receipted reads by size and mtime_ns; rll.gates() whole (which=debug: all but the plan);\n"
         "#      the ten endpoint side files re-hashed in place;\n"
         "#   7. no Flux member is scheduled; the tape references of the four attempts (pilot_refs.py: hsi get + Python\n"
         "#      tarfile, never htar), each by size and sha256;\n", 1),
        (f"\nHC={HC}\n", f"\nHC={HC}\nHPP={REL}\nHL={HL}\nCOMMIT={pins['COMMIT']}\nPRODUCER={pins['PRODUCER']}\n", 1),
        ('for t in $TABLES; do [[ ${t##*:} =~ ^[0-9a-f]{64}$ ]] || { echo "STOP a table digest is not filled"; exit 2; }; done\n',
         '[[ $COMMIT =~ ^[0-9a-f]{40}$ && $PRODUCER =~ ^[0-9a-f]{40}$ ]] || { echo "STOP the table commits are not filled"; exit 2; }\n'
         '[ -e "$SEALED" ] && { echo "STOP $SEALED exists"; exit 2; }\n', 1),
        ('mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"\n',
         'mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"\n'
         'mkdir -m 0700 "$SEALED" || stop "could not reserve $SEALED (exists?)"\n', 1),
        ('(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"\n',
         '(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"\n' + regen, 1),
        ('  [ "$(cd "$W" && sha256sum "${t%:*}" | cut -d\' \' -f1)" = "${t##*:}" ] || stop "${t%:*} is not ${t##*:}"\n'
         '  TF+=("$W/${t%:*}"); RT+=(--tables "$W/${t%:*}:${t##*:}")\n',
         '  [ "$(sha256sum "${t%:*}" | cut -d\' \' -f1)" = "${t##*:}" ] || stop "${t%:*} is not ${t##*:}"\n'
         '  TF+=("${t%:*}"); RT+=(--tables "$t")\n', 1),
        ('"$W/$HC/run_pilot_c.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \\\n'
         '  --refs "$PW/refs" "${RT[@]}") || stop "the preflight"\n',
         '"$W/$HPP/run_pilot_part.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \\\n'
         '  --refs "$PW/refs" "${RT[@]}" --class-table "$CT" --endpoints "$EP" --sealed "$SEALED/preflight") || stop "the preflight"\n', 1),
        ("\nJOB=$PW/job/sbatch_c.sh\n", "\nJOB=$PW/job/sbatch_part.sh\n", 1),
        ('cp "$W/$HC/sbatch_c.sh" "$JOB"', 'cp "$W/$HPP/sbatch_part.sh" "$JOB"', 1),
        ("awk -v f=\"$HC/sbatch_c.sh\"", "awk -v f=\"$HPP/sbatch_part.sh\"", 1),
        ('"$JOB" "$PW" "$M" main "$ROSTER" $TABLES)', '"$JOB" "$PW" "$M" main "$ROSTER" "$CT" "$EP" $TABLES)', 1),
        ('"$JOB" "$PW" "$M" repeat "$ROSTER" $TABLES)', '"$JOB" "$PW" "$M" repeat "$ROSTER" "$CT" "$EP" $TABLES)', 1),
    ], "login_c.sh")
    src, n = re.subn(r"# --- TABLES[^\n]*\n.*?# --- end TABLES\n", "", src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: login_c.sh has no TABLES block")
    src, n = re.subn(r'case "\$MODE" in\n  submit\) J=enspilotc;.*?\nesac\nDD=\$PW/deploy; W=\$DD/wrapper\n',
                     lambda m: modes, src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: login_c.sh has no mode block")
    sums = "".join(f"{d}  {f}\n" for f, d in bound_rows(generated).items())
    src, n = re.subn(r"(<<'SUMS'\n).*?(\nSUMS\n)", lambda m: m[1] + sums.rstrip("\n") + m[2], src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: login_c.sh has no SUMS heredoc")
    return src


def fetch_src():
    return subst((PILOT_C / "fetch_c.sh").read_text(), [
        ("# The COMBINED re-pilot's fetch (saul), sent on stdin by connect_c.sh as `bash -s fetch submit|smoke`. GENERATED\n"
         "# by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_fetch.sh: only the choice of PW differs.",
         "# The LL5D pilot part's fetch (saul), sent on stdin by connect_part.sh as `bash -s fetch submit|smoke`. GENERATED\n"
         "# by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/fetch_c.sh: the PWs; each pass's\n"
         "# relocation.json and rerun/*.json are printed too. The sealed directory <PW>.sealed lies outside PW and is never\n"
         "# read or listed (ENSEMBLE :648, sealed until the bind).", 1),
        ("  submit) PW=/pscratch/sd/j/josephrb/ensemble-pilot-c-20261209 ;;\n"
         "  smoke)  PW=/pscratch/sd/j/josephrb/ensemble-pilot-c-resmoke-20261210 ;;\n",
         f"  submit) PW=/pscratch/sd/j/josephrb/{PW_SUBMIT} ;;\n  smoke)  PW=/pscratch/sd/j/josephrb/{PW_SMOKE} ;;\n", 1),
        ('"$PW"/repeat/c-repeat.json; do', '"$PW"/repeat/c-repeat.json "$PW"/main/relocation.json "$PW"/repeat/relocation.json \\\n'
         '         "$PW"/main/rerun/*.json "$PW"/repeat/rerun/*.json; do', 1),
        ("    case \"$a\" in logs|logs-table|table) continue ;; esac\n",
         "    case \"$a\" in logs|logs-table|table|rerun) continue ;; esac\n", 1),
    ], "fetch_c.sh")


def connect_src(login_sha, fetch_sha):
    src = subst((PILOT_C / "connect_c.sh").read_text(), [
        ("# The COMBINED re-pilot's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         "# pilot-c-20261209/make_pilot_c.py from pilot-20261208/connect_pilot.sh.\n"
         "#   connect_c.sh <sha256 of this file named in the GO> <cov2d window token> submit|smoke <M> [--check-only]\n"
         "#   connect_c.sh <sha256 of this file named in the GO> <cov2d window token> fetch submit|smoke [--check-only]\n"
         "# submit|smoke sends login_c.sh as `bash -s <M> submit|smoke` (the deploy at M, the gates, the two sbatch jobs); fetch\n"
         "# sends fetch_c.sh as",
         "# The LL5D pilot part's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         "# ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/connect_c.sh: the names, the OUT root and the\n"
         "# blinding scan's table directories differ.\n"
         "#   connect_part.sh <sha256 of this file named in the GO> <cov2d window token> submit|smoke <M> [--check-only]\n"
         "#   connect_part.sh <sha256 of this file named in the GO> <cov2d window token> fetch submit|smoke [--check-only]\n"
         "# submit|smoke sends login_part.sh as `bash -s <M> submit|smoke` (the deploy at M, the gates, the two sbatch jobs); fetch\n"
         "# sends fetch_part.sh as", 1),
        ("\nOUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-pilot-c\n", f"\nOUTROOT={OUTROOT}\n", 1),
        ("\nSL=$HERE/login_c.sh\nSF=$HERE/fetch_c.sh\n", "\nSL=$HERE/login_part.sh\nSF=$HERE/fetch_part.sh\n", 1),
        ('on && (index($2, "/pilot-20261208/tables/") || index($2, "/pilot-20261208/lr/") || index($2, "/pilot-c-20261209/tables/"))',
         'on && (index($2, "/pilot-20261208/tables/") || index($2, "/pilot-c-20261209/tables/") || '
         'index($2, "/ll5d-launch-20261209/tables/") || index($2, "/ll5d-pilot-part-20261210/tables/"))', 1),
    ], "connect_c.sh")
    for key, value in (("SL_SHA", login_sha), ("SF_SHA", fetch_sha)):
        src, n = re.subn(rf"^{key}=.*$", f"{key}={value}", src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"REFUSED: connect_c.sh has no {key}= line")
    return src


REGENERATED = ("tables/endpoints.json", "tables/pilot-part-members.json")
COMMITTED = ("tables/central/argv.json", "run_pilot_part.py", "sbatch_part.sh", "login_part.sh", "fetch_part.sh",
             "connect_part.sh")


def build():
    if PW_SUBMIT == PW_SMOKE:
        raise SystemExit("REFUSED: the two modes share a work dir")
    out = tables()
    out["run_pilot_part.py"] = run_src()
    sums = "".join(f"{sha(out[rel])}  {rel.removeprefix('tables/')}\n" for rel in REGENERATED)
    out["tables/SHA256SUMS"] = sums.encode()
    out["sbatch_part.sh"] = sbatch_src().encode()
    out["login_part.sh"] = login_src({rel: out[rel] for rel in ("run_pilot_part.py", "sbatch_part.sh", "tables/SHA256SUMS",
                                                                "tables/central/argv.json")}).encode()
    out["fetch_part.sh"] = fetch_src().encode()
    out["connect_part.sh"] = connect_src(sha(out["login_part.sh"]), sha(out["fetch_part.sh"])).encode()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="exit 1 if a committed file would change")
    mode.add_argument("--write", action="store_true", help="write the committed files (argv.json, SHA256SUMS)")
    mode.add_argument("--out", type=Path, help="write the regenerated tables here, checked against SHA256SUMS")
    a = ap.parse_args(argv)
    out = build()
    committed = (*COMMITTED, "tables/SHA256SUMS")
    drift = [rel for rel in committed if not (HERE / rel).is_file() or (HERE / rel).read_bytes() != out[rel]]
    if a.check:
        for rel in drift:
            print(f"DRIFT {rel}")
        print("CHECK", "FAIL" if drift else "PASS")
        return 1 if drift else 0
    if a.write:
        for rel in drift:
            (HERE / rel).parent.mkdir(parents=True, exist_ok=True)
            (HERE / rel).write_bytes(out[rel])
            if rel.endswith(".sh"):
                (HERE / rel).chmod(0o755)
            print(f"wrote {rel} {sha(out[rel])}")
        return 0
    if drift:
        print(f"REFUSED: the committed {drift} differ from this generation", file=sys.stderr)
        return 2
    targets = [a.out / Path(rel).name for rel in REGENERATED]
    if any(t.exists() for t in targets):
        print(f"REFUSED: refusing to overwrite {[str(t) for t in targets if t.exists()]}", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    for rel, t in zip(REGENERATED, targets):
        t.write_bytes(out[rel])
    print(json.dumps({"tables": "PASS", **{Path(rel).name: sha(out[rel]) for rel in REGENERATED}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
