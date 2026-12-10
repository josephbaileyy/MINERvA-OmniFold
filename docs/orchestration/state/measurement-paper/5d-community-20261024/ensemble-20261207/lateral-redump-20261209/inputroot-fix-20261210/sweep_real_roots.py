"""The director's sweep (2026-12-10, after §8 main 62943843 stopped on every step): every committed command line that
runs ensemble_data.py on main, replayed through the REAL ensemble_data.main up to and including its allowed-roots
check (check_reads_within), which must return.

Each entry runs in a fresh mapped tree under a temporary directory TOP: /pscratch/... becomes TOP/pscratch/... and
/global/... becomes TOP/global/..., ess.PROTECTED is (TOP/pscratch, TOP/global), {W} is a wrapper checkout under
TOP/pscratch (data.REPO and the default roster patched to it), {PROD}, {ROOT}, {OUT} and {TABLE} lie under
TOP/pscratch too, as on the cluster. Each committed JSON file the command names ({W}/...: the --argv-json, and any
--relocation or --read-pins) is copied with the same prefix mapping; other named files are created empty (their
bytes are not read before the roots check). Every directory the command names as a root is created. A spy raises
just after the real check returns, so no producer code runs. Not covered here: the cov2d protected-path fence (the
mapped paths can never match it; it is the fence review's).

§8's own command lines are built at run time, not committed: test_latredump.RealWrapperRoots replays them.

    python3 -I -B sweep_real_roots.py [--out FILE]
"""
import argparse
import contextlib
import io
import json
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
    mapped = lambda s: s.replace("/pscratch/", f"{ps}/").replace("/global/", f"{top}/global/")
    subs = {"{W}": str(w), "{PROD}": str(prod), "{ROOT}": str(root), "{OUT}": str(root / "attempt"),
            "{TABLE}": str(root / "table.npz")}
    argv = []
    for tok in cmd[1:]:
        if tok.startswith("{W}/"):
            src, dst = REPO / tok[4:], w / tok[4:]
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(mapped(src.read_text())) if src.suffix == ".json" else dst.write_bytes(b"")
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
    with patch.object(data.evw.ess, "PROTECTED", (str(ps), str(top / "global"))), patch.object(data, "REPO", w), \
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
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    lines, active_bad, n = [f"HEAD {head}; real ensemble_data at {REPO / 'nd-unfolding/ensemble/ensemble_data.py'}"], 0, 0
    for state, rel in TABLES:
        doc = json.loads((REPO / rel).read_text())
        for label, cmd in entries(doc):
            if cmd[0] != ENTRY:
                lines.append(f"{state} {rel} | {label}: not an ensemble_data entry ({cmd[0].rsplit('/', 1)[-1]})")
                continue
            with tempfile.TemporaryDirectory(prefix="sweep-") as tmp:
                verdict, why = replay(cmd, Path(tmp).resolve())
            n += 1
            active_bad += state == "ACTIVE" and verdict != "PASS"
            lines.append(f"{state} {rel} | {label}: {verdict}" + (f" | {why}" if why else ""))
    lines.append(f"ensemble_data entries replayed={n} active_not_pass={active_bad}")
    text = "\n".join(lines) + "\n"
    if a.out:
        a.out.write_text(text)
    print(text, end="")
    return 1 if active_bad or not n else 0


if __name__ == "__main__":
    sys.exit(main())
