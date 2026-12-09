"""The ENSEMBLE pilot's job driver: runs every scheduled attempt of the committed tables, wave by wave, each as one
srun step, and on the repeat pass checks C-REPEAT against the main pass.

    python3 -I -B run_pilot.py --pass preflight --wrapper W --producers DIR --roster A,B,... --tables T.json:SHA [...]
    python3 -I -B run_pilot.py --pass main   --wrapper W --producers DIR --root ROOT --roster ... --tables ... \\
        [--refs REFS] [--srun-json '[...]']
    python3 -I -B run_pilot.py --pass repeat --wrapper W --producers DIR --root ROOT2 --main-root ROOT --roster ... \\
        --tables ... [--refs REFS]

PREFLIGHT (run by the login step before any sbatch, and again at the start of each pass): the tables' attempts are
exactly --roster, and only a Flux-addendum attempt may be deferred; every committed input is re-hashed; every
scheduled attempt's producer clone exists and hashes, file by file, to its code_sha256 (where the table carries it);
every read path is tested against the 36 cov2d protected paths of the pinned fence BEFORE it is touched; each
receipted read (data rows) has the receipt's size and mtime_ns (lstat only; the wrapper re-hashes at use), and each
other read exists. A wrapper re-checks its own pins at use; the preflight only moves refusals before submission.

Each --tables file is named with its sha256 and refused if its bytes differ. An attempt's "cmd" is filled from five
placeholders: {W} the wrapper checkout, {PROD} DIR/producer-<its producer_commit>, {TABLE} the kinematics table,
{OUT} ROOT/<attempt>, {ROOT} ROOT, {REF} the tape references' directory (--refs, filled by pilot_refs.py at login). Every committed input an attempt names (its inputs_sha256) is re-hashed in W first.

The main pass builds the table once (the one "table" entry among the table files) at ROOT/<path>, its "path" being
table/<file name>. The repeat pass reads the main pass's table at MAIN_ROOT/<path>, after re-hashing it against the main pass's record: the
column meta carries the table's sha256, so a repeat on another table could not equal the first run.

An attempt with "deferred" set is not run; the record says why. An attempt with "make_out" gets {OUT} created empty
(exclusively) before it runs (limitation-resolver's wrappers take a new or empty directory).

VERDICT per attempt. A data row: its run record ("record", or STOP.json) says verdict. A row with verdict_rule
"ens-stdout" (limitation-resolver's wrappers, whose records carry no verdict): PASS only if the step exited 0, its
last stdout line is {"ens_<writer>": "PASS", ...}, and exactly one file matches the record glob and meets the
wrapper's own rule (refused null, writer_rc 0, complete.pass, module_origins_after.pass where present). A wave holds at most LANES attempts (the production
packing, 4 lanes x 32 CPUs on one GPU node). Attempts of one wave run concurrently; the next wave starts when all of
them have ended, whatever their exit codes (a failed member is reported, never repaired or retried).

C-REPEAT (declaration §6, §0.1) for each attempt run in both passes: both steps exited 0 with verdict PASS; the two
passes' Slurm jobs are named and differ; the two attempt nodes are named and differ; the same product names exist, and each pair passes ensemble_common.check_rerun (non-meta arrays bit
for bit, meta minus exactly PER_RUN, presence of each per-run key equal); every other declared file has the same name
and the same bytes. Every attempt must declare a record and non-empty product and bitwise lists.

Writes ROOT/pilot-run.json (and, on the repeat pass, ROOT/c-repeat.json). Exit 0 only if every scheduled attempt
exited 0 with verdict PASS and, on the repeat pass, C-REPEAT passed for every attempt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

SCHEMAS = ("ensemble-pilot-tables/1",)
LANES = 4
SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")
PLACEHOLDER = re.compile(r"\{[A-Z]+\}")


class Refused(Exception):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_tables(specs, roster):
    attempts, tables, fences = [], [], []
    for spec in specs:
        path, sep, digest = spec.rpartition(":")
        if not sep or not HEX64.fullmatch(digest):
            raise Refused(f"--tables {spec}: expected PATH:SHA256")
        raw = Path(path).read_bytes()                     # hashed and parsed from the same bytes
        if hashlib.sha256(raw).hexdigest() != digest:
            raise Refused(f"{path} is not {digest}")
        table = json.loads(raw)
        if table.get("schema") not in SCHEMAS:
            raise Refused(f"{path}: schema {table.get('schema')!r}")
        tables.append({"path": str(Path(path).resolve()), "sha256": digest, "table": table.get("table")})
        if table.get("fence"):
            fences.append(table["fence"])
        attempts += table["attempts"]
    names = [a["attempt"] for a in attempts]
    if len(names) != len(set(names)):
        raise Refused("an attempt name occurs twice across the tables")
    if sorted(names) != sorted(roster):
        raise Refused(f"the tables' attempts {sorted(names)} are not the roster {sorted(roster)}")
    if len(fences) != 1:
        raise Refused(f"{len(fences)} tables name a fence, not exactly 1")
    for a in attempts:
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+", a["attempt"]) or not HEX40.fullmatch(a["producer_commit"]):
            raise Refused(f"attempt {a['attempt']!r}: unsafe name or producer commit")
        if not isinstance(a["wave"], int) or a["wave"] < 1:
            raise Refused(f"{a['attempt']}: wave must be a positive integer")
        if not (isinstance(a["cmd"], list) and a["cmd"] and all(isinstance(t, str) for t in a["cmd"])):
            raise Refused(f"{a['attempt']}: cmd must be a non-empty list of strings")
        if a.get("deferred") and a.get("gate") != "flux-addendum":
            raise Refused(f"{a['attempt']}: only the Flux-addendum attempt may be deferred")
        spec = a.get("repeat") or {}
        if not (spec.get("record") and spec.get("products") and spec.get("bitwise")):
            raise Refused(f"{a['attempt']}: C-REPEAT needs a record and non-empty product and bitwise lists")
    for wave in {a["wave"] for a in attempts}:
        n = sum(1 for a in attempts if a["wave"] == wave and not a.get("deferred"))
        if n > LANES:
            raise Refused(f"wave {wave} schedules {n} attempts, over {LANES} lanes")
    with_table = [t for t in tables if t["table"] is not None]
    if len(with_table) != 1:
        raise Refused(f"{len(with_table)} --tables files carry a table entry, not exactly 1")
    return attempts, tables, with_table[0]["table"], fences[0]


def fill(tokens, values):
    out = []
    for tok in tokens:
        for key, value in values.items():
            tok = tok.replace("{" + key + "}", str(value))
        if PLACEHOLDER.search(tok):
            raise Refused(f"unfilled placeholder in {tok}")
        out.append(tok)
    return out


def producer(producers, commit):
    path = Path(producers) / f"producer-{commit}"
    if not path.is_dir():
        raise Refused(f"no producer clone {path}")
    return path.resolve()


def check_inputs(wrapper, attempt):
    for rel, digest in sorted(attempt.get("inputs_sha256", {}).items()):
        if sha256_file(Path(wrapper) / rel) != digest:
            raise Refused(f"{attempt['attempt']}: {rel} in the wrapper checkout is not {digest}")


def fence_roots(wrapper, fence):
    raw = (Path(wrapper) / fence["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != fence["sha256"]:
        raise Refused(f"the fence {fence['path']} is not {fence['sha256']}")
    roots = [r.rstrip("/") for r in json.loads(raw)["cov2d_protected_paths"]]
    if len(roots) != 36:
        raise Refused(f"the fence lists {len(roots)} protected paths, not 36")
    return roots


def fenced(path, roots):
    path = os.path.abspath(str(path)).rstrip("/")
    return any(path == r or path.startswith(r + "/") for r in roots)


#: The director's binding rule (blinding), 2026-12-08: no pilot or ENSEMBLE job reads anything under the staged root's
#: .tape (its stage-5 tar holds G2R and IBUCOV-F stage inputs). Any ".tape" path component is refused, literally or
#: after symlinks, in every cmd token (also an --option=value's value), every read, and every string of every JSON
#: file a cmd token names in the wrapper checkout (argv, relocation, read-pins).
TAPE = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/.tape"
TAPE_COMPONENT = re.compile(r"(^|/)\.tape(/|$)")
#: The per-pass directories do not exist at preflight: the blinding check fills them with inert names, so a literal
#: ".tape" in such a token is still seen.
BLIND_DUMMIES = {"OUT": "/OUT", "ROOT": "/ROOT", "TABLE": "/TABLE", "REF": "/REF"}


def names_tape(value):
    for v in {value, value.split("=", 1)[-1]}:
        if TAPE_COMPONENT.search(v):
            return True
        if v.startswith("/"):
            for cand in (os.path.normpath(v), os.path.realpath(v)):
                for root in {TAPE, os.path.realpath(TAPE)}:
                    if cand == root or cand.startswith(root + "/") or TAPE_COMPONENT.search(cand):
                        return True
    return False


def json_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from json_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from json_strings(v)


def check_blinding(name, tokens, reads, wrapper):
    wrapper = Path(wrapper).resolve()
    for tok in [*tokens, *reads]:
        if names_tape(tok):
            raise Refused(f"{name}: {tok} names the staged root's .tape (the blinding rule)")
        p = Path(tok.split("=", 1)[-1])
        if p.suffix == ".json" and p.is_absolute() and p.resolve().is_relative_to(wrapper) and p.is_file():
            for s in json_strings(json.loads(p.read_bytes())):
                if names_tape(s):
                    raise Refused(f"{name}: {p} holds {s}, under the staged root's .tape (the blinding rule)")


def preflight(attempts, a, wrapper, fence):
    roots = fence_roots(wrapper, fence)
    checked = 0
    for att in attempts:
        check_inputs(wrapper, att)
        if att.get("deferred"):
            continue
        prod = producer(a.producers, att["producer_commit"])
        for rel, digest in sorted(att.get("code_sha256", {}).items()):
            if sha256_file(prod / rel) != digest:
                raise Refused(f"{att['attempt']}: {rel} at its producer clone is not {digest}")
        values = {"W": wrapper, "PROD": prod, **({"REF": a.refs} if a.refs else {})}
        reads = {**{p: None for p in att.get("reads", {})}, **att.get("reads_receipted", {})}
        filled = {path: (fill([path], values)[0] if "{" in path else path) for path in reads}
        check_blinding(att["attempt"], fill(att["cmd"], {**BLIND_DUMMIES, **values}), list(filled.values()), wrapper)
        for path in sorted(reads):
            if fenced(filled[path], roots):
                raise Refused(f"{att['attempt']}: {filled[path]} lies under a cov2d protected path")
        for path, row in sorted(reads.items()):
            st = os.lstat(filled[path])
            if row is not None and (st.st_size, st.st_mtime_ns) != (row["size"], row["mtime_ns"]):
                raise Refused(f"{att['attempt']}: {filled[path]} is not the receipted file (size or mtime_ns differs)")
            checked += 1
    return checked


def launch(cmd, log, srun, python, name):
    argv = [*srun, *(["--job-name", name] if srun else []), python, "-B", *cmd]
    out = open(log.with_suffix(".out"), "x")
    err = open(log.with_suffix(".err"), "x")
    return subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err), argv, (out, err)


def last_line(path):
    lines = [l for l in Path(path).read_text(errors="replace").splitlines() if l.strip()]
    return lines[-1] if lines else ""


def read_record(out, attempt, log, rc):
    spec = attempt["repeat"]
    hits = sorted(p for p in out.glob(spec["record"]) if p.is_file()) if out.is_dir() else []
    if attempt.get("verdict_rule") == "ens-stdout":
        try:
            line = json.loads(last_line(log.with_suffix(".out")))
            said = line.get(f"ens_{attempt['writer']}") if isinstance(line, dict) else None
        except ValueError:
            said = None
        row = {"file": [str(p.relative_to(out)) for p in hits], "stdout_verdict": said, "node": None}
        if len(hits) == 1:
            try:
                rec = json.loads(hits[0].read_text())
            except ValueError:
                rec = {}
            ok = (rec.get("refused", "absent") is None and rec.get("writer_rc") == 0
                  and (rec.get("complete") or {}).get("pass") is True
                  and (rec.get("module_origins_after") or {"pass": True}).get("pass") is True)
            row.update(node=rec.get("node"), record_rule=ok, error=rec.get("refused"))
            row["verdict"] = "PASS" if ok and said == "PASS" and rc == 0 else "STOP"
        else:
            row.update(verdict="STOP", error=f"{len(hits)} files match {spec['record']}")
        return row
    for path in [*hits, out / "STOP.json"]:
        if path.is_file():
            try:
                rec = json.loads(path.read_text())
            except ValueError:
                return {"file": path.name, "verdict": None, "node": None}
            return {"file": path.name, "verdict": rec.get("verdict"), "node": rec.get("node"),
                    "error": rec.get("error") or rec.get("validation_error")}
    return {"file": None, "verdict": None, "node": None}


def run_waves(attempts, values, a, root, record):
    logs = root / "logs"
    logs.mkdir()
    ok = True
    for wave in sorted({x["wave"] for x in attempts}):
        running = []
        for att in (x for x in attempts if x["wave"] == wave):
            row = record["attempts"][att["attempt"]] = {"wave": wave, "member": att.get("member")}
            if att.get("deferred"):
                row["deferred"] = att["deferred"]
                continue
            out = root / att["attempt"]
            cmd = fill(att["cmd"], {**values, "PROD": producer(a.producers, att["producer_commit"]), "OUT": out})
            if att.get("make_out"):
                # The out directory is fresh (an exclusive mkdir under the new run root: an existing one is
                # refused) and job-owned (0700): the wrapper is its only writer. ens_capture's side-file
                # publication relies on that (codex-school read 3 of decision (A), 2026-12-09).
                out.mkdir(mode=0o700)
            proc, argv, files = launch(cmd, logs / att["attempt"], a.srun, a.python, att["attempt"])
            row.update(argv=argv, start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            running.append((att, out, proc, files, time.monotonic()))
        for att, out, proc, files, started in running:
            rc = proc.wait()
            for fh in files:
                fh.close()
            row = record["attempts"][att["attempt"]]
            row.update(rc=rc, seconds=round(time.monotonic() - started, 3),
                       end_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       **read_record(out, att, logs / att["attempt"], rc))
            ok &= rc == 0 and row["verdict"] == "PASS"
        print(f"wave {wave}: " + " ".join(f"{att['attempt']}=rc{record['attempts'][att['attempt']]['rc']}"
                                         for att, *_ in running), flush=True)
    return ok


def c_repeat(attempts, main_rec, rec, main_root, root, common):
    result, ok = {}, True
    jobs = [main_rec.get("slurm_job"), rec.get("slurm_job")]
    for att in attempts:
        if att.get("deferred"):
            continue
        name, spec = att["attempt"], att["repeat"]
        first, again = main_root / name, root / name
        row = result[name] = {"jobs": jobs}
        try:
            m1, m2 = main_rec["attempts"][name], rec["attempts"][name]
            row["steps"] = [[m1.get("rc"), m1.get("verdict")], [m2.get("rc"), m2.get("verdict")]]
            row["nodes"] = [m1.get("node"), m2.get("node")]
            if row["steps"] != [[0, "PASS"], [0, "PASS"]]:
                raise Refused("both steps must exit 0 with verdict PASS")
            if not all(jobs) or jobs[0] == jobs[1]:
                raise Refused("the two passes must be two named Slurm jobs")
            if not all(row["nodes"]) or row["nodes"][0] == row["nodes"][1]:
                raise Refused("the repeat must run on ANOTHER named node")
            products = {}
            for pattern in spec["products"]:
                p1 = sorted(str(p.relative_to(first)) for p in first.glob(pattern) if p.is_file())
                p2 = sorted(str(p.relative_to(again)) for p in again.glob(pattern) if p.is_file())
                if not p1 or p1 != p2:
                    raise Refused(f"{pattern}: product names differ or are absent ({p1} vs {p2})")
                for rel in p1:
                    _, a1 = common.read_npz_hashed(first / rel)
                    _, a2 = common.read_npz_hashed(again / rel)
                    res = common.check_rerun(a2, a1)
                    products[rel] = res
                    if not res.get("pass") or res.get("meta_equal_minus_per_run") is not True:
                        raise Refused(f"{rel}: check_rerun fails")
            row["products"] = products
            bitwise = {}
            for pattern in spec["bitwise"]:
                p1 = sorted(str(p.relative_to(first)) for p in first.glob(pattern) if p.is_file())
                p2 = sorted(str(p.relative_to(again)) for p in again.glob(pattern) if p.is_file())
                if not p1 or p1 != p2:
                    raise Refused(f"{pattern}: file names differ or are absent ({p1} vs {p2})")
                for rel in p1:
                    pair = [sha256_file(first / rel), sha256_file(again / rel)]
                    bitwise[rel] = pair
                    if pair[0] != pair[1]:
                        raise Refused(f"{rel}: bytes differ")
            row["bitwise"] = bitwise
            row["pass"] = True
        except (Refused, OSError, ValueError, KeyError) as exc:
            row.update({"pass": False, "error": str(exc)})
            ok = False
    return result, ok


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pass", dest="which", choices=("preflight", "main", "repeat"), required=True)
    ap.add_argument("--wrapper", type=Path, required=True)
    ap.add_argument("--producers", type=Path, required=True)
    ap.add_argument("--root", type=Path)
    ap.add_argument("--roster", required=True, help="the exact attempt names, comma-separated")
    ap.add_argument("--main-root", type=Path)
    ap.add_argument("--refs", type=Path, help="the directory of the tape references ({REF})")
    ap.add_argument("--tables", action="append", required=True, help="PATH:SHA256, repeatable")
    ap.add_argument("--srun-json", default=json.dumps(SRUN), help="the step launcher prefix, as a JSON list")
    ap.add_argument("--python", default=sys.executable)
    a = ap.parse_args(argv)
    a.srun = json.loads(a.srun_json)
    if not isinstance(a.srun, list) or not all(isinstance(t, str) for t in a.srun):
        ap.error("--srun-json must be a JSON list of strings")
    if (a.which == "repeat") != (a.main_root is not None):
        ap.error("--main-root is given exactly on the repeat pass")
    if (a.which == "preflight") == (a.root is not None):
        ap.error("--root is given exactly on the main and repeat passes")
    a.roster = [x for x in a.roster.split(",") if x]
    return a


def main(argv=None):
    a = parse(argv)
    try:
        attempts, tables, spec, fence = load_tables(a.tables, a.roster)
        wrapper = a.wrapper.resolve()
        checked = preflight(attempts, a, wrapper, fence)
        check_blinding("table", fill(spec["cmd"], {**BLIND_DUMMIES, "W": wrapper,
                                                   "PROD": producer(a.producers, spec["producer_commit"])}), [], wrapper)
        print(f"preflight: {len(attempts)} attempts, {sum(1 for x in attempts if x.get('deferred'))} deferred, "
              f"{checked} reads checked", flush=True)
        if a.which == "preflight":
            return 0
        root = a.root
        if root.exists():
            raise Refused(f"{root} exists")
        rel = spec["path"]
        if not re.fullmatch(r"table/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*", rel):
            raise Refused(f"the table path {rel!r} is not table/<file name>")
        record = {"schema": "ensemble-pilot-run/1", "pass": a.which, "tables": tables,
                  "slurm_job": os.environ.get("SLURM_JOB_ID"), "node": os.environ.get("SLURMD_NODENAME"),
                  "hostname": socket.gethostname(), "python": sys.version.split()[0], "attempts": {}}
        if a.which == "repeat":
            main_rec = json.loads((a.main_root / "pilot-run.json").read_text())
            if main_rec.get("pass") != "main" or main_rec.get("tables") != tables:
                raise Refused("the main pass's record is not a main pass over these tables")
            if not main_rec.get("node") or main_rec["node"] == record["node"]:
                raise Refused(f"the repeat job runs on {record['node']}, the main job's node {main_rec.get('node')}")
            table = a.main_root / rel
            if sha256_file(table) != main_rec["table"]["sha256"]:
                raise Refused("the main pass's table is not the one its record names")
        root.mkdir(parents=True)
        values = {"W": wrapper, "ROOT": root.resolve(), **({"REF": a.refs.resolve()} if a.refs else {})}
        if a.which == "main":
            table = root / rel
            cmd = fill(spec["cmd"], {**values, "PROD": producer(a.producers, spec["producer_commit"]),
                                     "TABLE": table})
            (root / "logs-table").mkdir()
            started = time.monotonic()
            proc, argv_, files = launch(cmd, root / "logs-table" / "make-table", a.srun, a.python, "make-table")
            rc = proc.wait()
            for fh in files:
                fh.close()
            record["table"] = {"path": str(table), "argv": argv_, "rc": rc,
                               "seconds": round(time.monotonic() - started, 3),
                               "sha256": sha256_file(table) if rc == 0 and table.is_file() else None}
            if record["table"]["sha256"] is None:
                (root / "pilot-run.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
                print(f"STOP: the table step exited {rc}", file=sys.stderr)
                return 2
        else:
            record["table"] = {"path": str(table), "sha256": main_rec["table"]["sha256"], "from": "main pass"}
        values["TABLE"] = table.resolve()
        ok = run_waves(attempts, values, a, root, record)
        if a.which == "repeat":
            sys.path.insert(0, str(wrapper / "nd-unfolding/ensemble"))
            import ensemble_common as common
            result, rep_ok = c_repeat(attempts, main_rec, record, a.main_root, root, common)
            (root / "c-repeat.json").write_text(json.dumps({"schema": "ensemble-pilot-c-repeat/1",
                                                            "pass": rep_ok, "attempts": result},
                                                           indent=1, sort_keys=True) + "\n")
            ok &= rep_ok
            print(f"C-REPEAT {'PASS' if rep_ok else 'FAIL'}", flush=True)
        record["pass_all"] = ok
        (root / "pilot-run.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
        print(f"pilot {a.which}: {'PASS' if ok else 'FAIL'}", flush=True)
        return 0 if ok else 3
    except (Refused, OSError, ValueError, KeyError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
