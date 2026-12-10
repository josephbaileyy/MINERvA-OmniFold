"""The director's sweep (2026-12-10, after §8 main 62943843 stopped on every step): every committed command line that
runs ensemble_data.py on main, replayed through the REAL ensemble_data.main up to and including its allowed-roots
check (check_reads_within), which must return.

Each entry runs in a fresh mapped tree under a temporary directory TOP: every /pscratch or /global path start in a
token (bare, or after "=") becomes TOP/pscratch or TOP/global, ess.PROTECTED is TOP + each of ess.PROTECTED (as on the
node: TOP/pscratch, TOP/global/cfs), {W} is a wrapper checkout under
TOP/pscratch (data.REPO and the default roster patched to it), {PROD}, {ROOT}, {OUT} and {TABLE} lie under
TOP/pscratch too, as on the cluster. Each committed JSON file the command names ({W}/...: the --argv-json, and any
--relocation or --read-pins) is copied with the same prefix mapping; other named files are created empty (their
bytes are not read before the roots check). Every directory the command names as a root is created. A spy raises
just after the real check returns, so no producer code runs. The tables and committed JSON are read at HEAD, and the
imported ensemble_data.py must equal its HEAD blob. A command that runs ensemble_data under any other spelling refuses
the sweep, and at least one ACTIVE entry must be replayed.

Not covered (read 1, codex-school2): the cov2d protected-path fence (mapped paths never match it; it is the fence
review's); the node's mount and symlink layout (the fixtures are fresh directories and files); and reads the producer
makes at run time under the installed audit hook (the spy stops before it). Those have real-node evidence only: pilot-c
re-smoke 2 (62944610/62944612) ran the same ensemble_data blob and setup_salloc_env, writer s5p_numerics, under the
guard to PASS.

§8's own command lines are built at run time, not committed: test_latredump.RealWrapperRoots replays them.

    python3 -I -B sweep_real_roots.py [--out FILE]
"""
import argparse
import contextlib
import io
import json
import posixpath
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
#: (package state per docs/orchestration/login-pins.txt, committed table)
TABLES = [("ACTIVE", f"{ENS}/pilot-c-20261209/tables/pilot-members.json"),
          ("ACTIVE", f"{ENS}/pilot-c-20261209/tables/smoke-members.json"),
          ("ACTIVE", f"{ENS}/pilot-c-20261209/tables/smoke-lr-members.json"),
          ("FROZEN", f"{ENS}/repilot-lr-20261209/tables/repilot-table.json"),
          ("FROZEN", f"{ENS}/repilot-lr-20261209/tables/final-members.json"),
          ("FROZEN", f"{ENS}/pilot-20261208/tables/pilot-members.json"),
          ("FROZEN", f"{ENS}/pilot-20261208/tables/lr-members.json")]
ENTRY = "{W}/nd-unfolding/ensemble/ensemble_data.py"
ROOT_OPTIONS = ("--input-root", "--out-root", "--producer-repo")

sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
import ensemble_data as data  # noqa: E402


class Reached(BaseException):
    pass


class Refused(Exception):
    pass


def at_head(rel):
    return subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{rel}"], capture_output=True, check=True).stdout


def runs_ensemble_data(cmd):
    return any(posixpath.basename(posixpath.normpath(t.split("=", 1)[-1])) in ("ensemble_data.py", "ensemble_data")
               for t in cmd)


def entries(doc):
    if doc.get("table") and doc["table"].get("cmd"):
        yield "the table step", doc["table"]["cmd"]
    for a in doc.get("attempts", []):
        yield a.get("attempt") or a.get("name"), a["cmd"]


def replay(cmd, top):
    ps = top / "pscratch"
    w, prod, root = ps / "sweep/W", ps / "sweep/PROD", ps / "sweep/ROOT"
    for d in (w, prod, root, top / "global"):
        d.mkdir(parents=True)
    mapped = lambda s: re.sub(r"(^|=)/(pscratch|global)(?=/|$)", lambda m: f"{m[1]}{top}/{m[2]}", s)
    subs = {"{W}": str(w), "{PROD}": str(prod), "{ROOT}": str(root), "{OUT}": str(root / "attempt"),
            "{TABLE}": str(root / "table.npz")}
    argv = []
    for tok in cmd[1:]:
        for rel in re.findall(r"\{W\}/([^=\s]+)", tok):
            dst = w / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if rel.endswith(".json"):          # committed JSON, every path start in it mapped
                doc = json.loads(at_head(rel))
                walk = lambda o: ({k: walk(v) for k, v in o.items()} if isinstance(o, dict) else
                                  [walk(v) for v in o] if isinstance(o, list) else
                                  mapped(o) if isinstance(o, str) else o)
                dst.write_text(json.dumps({mapped(k): v for k, v in walk(doc).items()} if isinstance(doc, dict)
                                          else walk(doc)))
            else:
                dst.write_bytes(b"")
        tok = mapped(tok)                     # the committed /pscratch spellings first, then the placeholders
        for k, v in subs.items():
            tok = tok.replace(k, v)
        argv.append(tok)
    for i, tok in enumerate(argv[:-1]):
        if tok in ROOT_OPTIONS:
            Path(argv[i + 1]).mkdir(parents=True, exist_ok=True)
        elif tok.startswith("--") and argv[i + 1].startswith(str(top)) and tok != "--out":
            Path(argv[i + 1]).parent.mkdir(parents=True, exist_ok=True)
    roster = w / Path(data.ROSTER).relative_to(data.REPO)
    roster.parent.mkdir(parents=True, exist_ok=True)
    roster.write_bytes(b"")
    real = data.check_reads_within

    def spy(*args):
        real(*args)
        raise Reached

    err = io.StringIO()
    protected = tuple(f"{top}{p}" for p in data.evw.ess.PROTECTED)
    with patch.object(data.evw.ess, "PROTECTED", protected), patch.object(data, "REPO", w), \
            patch.object(data, "ROSTER", roster), patch.object(data, "check_reads_within", spy), \
            contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        try:
            rc = data.main(argv)
        except Reached:
            return "PASS", ""
    return f"STOP rc {rc}", err.getvalue().strip().replace(str(top), "TOP")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    wrapper = "nd-unfolding/ensemble/ensemble_data.py"
    if Path(data.__file__).resolve() != (REPO / wrapper).resolve() or (REPO / wrapper).read_bytes() != at_head(wrapper):
        raise Refused(f"the imported {data.__file__} is not {wrapper} at HEAD {head}")
    lines, active_bad, n, active_n = [f"HEAD {head}; real ensemble_data = {wrapper} at HEAD"], 0, 0, 0
    for state, rel in TABLES:
        doc = json.loads(at_head(rel))
        for label, cmd in entries(doc):
            if cmd[0] != ENTRY:
                if runs_ensemble_data(cmd):
                    raise Refused(f"{rel} | {label}: runs ensemble_data by another spelling than {ENTRY}: {cmd[:3]}")
                lines.append(f"{state} {rel} | {label}: not an ensemble_data entry ({cmd[0].rsplit('/', 1)[-1]})")
                continue
            with tempfile.TemporaryDirectory(prefix="sweep-") as tmp:
                verdict, why = replay(cmd, Path(tmp).resolve())
            n += 1
            active_n += state == "ACTIVE"
            active_bad += state == "ACTIVE" and verdict != "PASS"
            lines.append(f"{state} {rel} | {label}: {verdict}" + (f" | {why}" if why else ""))
    lines.append(f"ensemble_data entries replayed={n} active_replayed={active_n} active_not_pass={active_bad}")
    text = "\n".join(lines) + "\n"
    if a.out:
        a.out.write_text(text)
    print(text, end="")
    return 1 if active_bad or not active_n else 0


if __name__ == "__main__":
    sys.exit(main())
