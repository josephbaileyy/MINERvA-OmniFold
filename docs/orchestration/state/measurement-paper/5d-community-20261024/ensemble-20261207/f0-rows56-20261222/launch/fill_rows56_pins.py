#!/usr/bin/env python3
"""Write the rows 5-6 login's BOUND block and the launcher's script pins from this checkout (rows 1-4's
fill_rows56_pins.py with this package's files). It also writes the four carryover diffs of launch/ and gates/.

    python3 -B fill_rows56_pins.py [--check]      --check: exit 1, and change nothing, if a file is not what a fill would write

The chain: the bound files -> login_rows56.sh's heredoc (checked by the login and by the job) -> login_rows56.sh's and fetch_rows56.sh's
sha256 in connect_rows56.sh -> the launcher's sha256 in the GO. No digest is typed.
"""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[7]
PKG = HERE.parent.relative_to(REPO).as_posix()
F0 = PKG.rsplit("/", 1)[0] + "/f0-20261213"
_rp_spec = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
LOGIN, FETCH, CONNECT = HERE / "login_rows56.sh", HERE / "fetch_rows56.sh", HERE / "connect_rows56.sh"
JOB = HERE.parent / "gates/sbatch_rows56.sh"
OLD = REPO / F0
BEGIN = "cat > \"$PW/bound.sha256\" <<'SUMS'\n"
END = "SUMS\n# --- end BOUND\n"
PROT = "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt"


def bound_files() -> list[str]:
    mine = [f"{PKG}/{f}" for f in ("gates/rows56_gates.py", "gates/sbatch_rows56.sh", "make_rows56_tables.py", "task_tar.py",
                                   "tables/SHA256SUMS", "tables/rows56-groups.json", "tables/rows56-members.tsv")]
    old = [f"{F0}/{f}" for f in ("gates/f0_gates.py", "gates/make_f0_tables.py", "gates/tables/delete-receipt-1123db85.tsv",
                                 "stage/tables/f0-read-set.tsv")]
    wrappers = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "nd-unfolding/ensemble").glob("*.py")
                      if not p.name.startswith("test_"))
    if not wrappers or not (REPO / ".git").exists():
        raise SystemExit(f"fill_rows56_pins: {REPO} is not the repository root (no wrappers or no .git)")
    files = sorted({*mine, *old, PROT, *wrappers, "setup_salloc_env.sh"})
    missing = [f for f in files if not (REPO / f).is_file()]
    if missing:
        raise SystemExit(f"fill_rows56_pins: missing {missing}")
    return files


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def raw(p: Path) -> str:
    if not p.is_file():
        raise SystemExit(f"fill_rows56_pins: no {p.name}")
    return p.read_bytes().decode("utf-8")


def filled_login(text: str) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise SystemExit("fill_rows56_pins: login_rows56.sh has no single BOUND heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    rows = "".join(f"{sha(REPO / f)}  {f}\n" for f in bound_files())
    return text[:i] + rows + text[j:]


def filled_connect(text: str, login_sha: str, fetch_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\n", f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("fill_rows56_pins: connect_rows56.sh has no single SL_SHA/SF_SHA pair")
    return render_power.apply(out)      # the power predicate and (render_portable, via apply) the portability block


def diffs(login: str, connect: str) -> list[tuple[Path, str]]:
    """Each script against the rows 1-4 one it was made from (the shared power and portability blocks left out)."""
    un = render_power.unrender
    out = []
    for name, old, new in (("launch/carryover-login.diff", OLD / "launch/login_f0.sh", login), ("launch/carryover-connect.diff", OLD / "launch/connect_f0.sh", connect),
                           ("launch/carryover-fetch.diff", OLD / "launch/fetch_f0.sh", raw(FETCH)), ("gates/carryover-job.diff", OLD / "gates/sbatch_f0_pack.sh", raw(JOB))):
        a, b = (un(x).splitlines(True) if "connect" in name else x.splitlines(True) for x in (raw(old), new))
        rel = f"../../{old.relative_to(OLD.parent).as_posix()}"
        out.append((HERE.parent / name, "".join(difflib.unified_diff(a, b, rel, "this package"))))
    return out


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: fill_rows56_pins.py [--check]")
    pairs = []
    login_old = raw(LOGIN)
    login_new = filled_login(login_old)
    pairs.append((LOGIN, login_old, login_new))
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    raw(FETCH)
    conn_old = raw(CONNECT)
    pairs.append((CONNECT, conn_old, filled_connect(conn_old, login_sha, sha(FETCH))))
    pairs += [(p, raw(p) if p.is_file() else "", new) for p, new in diffs(login_new, pairs[1][2])]
    drift = [p.name for p, old, new in pairs if old != new]
    if check:
        print(f"fill_rows56_pins --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'}")
        return 1 if drift else 0
    for p, _, new in pairs:
        p.write_bytes(new.encode("utf-8"))
    print(f"bound {len(bound_files())} files; login {login_sha}; fetch {sha(FETCH)}; "
          f"launcher {hashlib.sha256(pairs[1][2].encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
