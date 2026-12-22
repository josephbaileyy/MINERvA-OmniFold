#!/usr/bin/env python3
"""Write the §7 (A) array login's BOUND block and the launcher's script pins from the files in this checkout.

    python3 -B fill_arrays_a_pins.py            rewrite login_arrays_a.sh's BOUND heredoc, then connect_arrays_a.sh's
                                                SL_SHA/SF_SHA
    python3 -B fill_arrays_a_pins.py --check    exit 1 (and change nothing) if either file is not what a fill would write

Both modes also run the launcher's static blinding scan (connect_arrays_a.sh's TAPE_RE) over the bound package files
and the login, and exit 1 before writing anything if a line would match.

Built from ll5d-launch's fill_ll5d_pins.py. The chain, in order: the bound files -> login_arrays_a.sh's heredoc (the
deploy's blobs, checked by the login and by the job script) -> login_arrays_a.sh's and fetch_arrays_a.sh's sha256 in
connect_arrays_a.sh -> the launcher's sha256 in the GO.
BOUND: the job script, the driver, its cap gate, the table generator, the packing check (the driver and generator
import its fetch reader), the plan, the COMMITTED class table and its
SHA256SUMS (the table pins every attempt file it names), the KI-113 fix record, the two pilot modules the driver and
generator import, every ``nd-unfolding/ensemble/*.py`` and ``nd-unfolding/ensemble/fixval/*.py`` but its tests, ``ess_capture.py`` and ``evw5d.py`` (as ll5d-launch binds them), and
``setup_salloc_env.sh``. Every digest is computed here from the bytes; none is typed.
"""
from __future__ import annotations

import hashlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
_rp_spec = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
PKG = HERE.relative_to(REPO).as_posix()
PILOT = (HERE.parent / "pilot-20261208").relative_to(REPO).as_posix()
LOGIN, FETCH, CONNECT = HERE / "login_arrays_a.sh", HERE / "fetch_arrays_a.sh", HERE / "connect_arrays_a.sh"
BEGIN = "cat > \"$PW/bound.sha256\" <<'SUMS'\n"
END = "SUMS\n# --- end BOUND\n"
#: the sparse deploy's cones (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): their bytes fill the login's CONE blocks; both bound
CONES = ("deploy-cone-wrapper.txt", "deploy-cone-producer.txt")
CBEGIN = ("cat > \"$PW/cone-wrapper.txt\" <<'CONE'\n", "cat > \"$PW/cone-producer.txt\" <<'CONE'\n")
CEND = "CONE\n"
CLASSES = ("universes", "seeds", "universes139", "cresp135", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")
#: classes whose real table is not built yet, so not bound: the login then stops at "copy the class table" (setA139:
#: its table waits on the COMMITTED fetch of the setA fix validation's PASS; the director, 2026-12-15; seeds139: on
#: the committed read-only (re-)fetch of the seeds135 production PW, DIR-RULING-SEEDS135-FETCH-B-1218). A PENDING
#: class whose table exists refuses here, so it cannot be left out of the pins once its table lands
PENDING = ("setA139b2", "setA139b3", "setA139b4", "periods139r")   # setA139 LANDED 2026-12-22; the rebind classes: their tables wait on
#: the committed stage-1 fetch (both) and P's p-only fetch (periods139; DIR-RULING-INPUTS-139-REBIND-20261216)


def bound_files() -> list[str]:
    # check_packing_arrays_a.py: the driver and the generator import its top-level fetch reader (fetch_sections; read 2
    # of setA139, M2/M4), so the deploy runs it and it is bound like them
    own = [f"{PKG}/{f}" for f in ("sbatch_arrays_a.sh", "run_arrays_a.py", "cap_arrays_a.py", "make_arrays_a_tables.py",
                                  "check_packing_arrays_a.py", "plan.json", "tables/SHA256SUMS", *CONES)]
    own += [f"{PKG}/tables/arrays-a-{c}.json" for c in CLASSES if c not in PENDING]
    pilot = [f"{PILOT}/run_pilot.py", f"{PILOT}/make_pilot_tables.py"]
    wrappers = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "nd-unfolding/ensemble").glob("*.py")
                      if not p.name.startswith("test_"))
    # the KI-113 fix validation the seeds run through (the director's ruling (5), 2026-12-12) and its fix record
    wrappers += sorted(p.relative_to(REPO).as_posix() for p in (REPO / "nd-unfolding/ensemble/fixval").glob("*.py")
                       if not p.name.startswith("test_"))
    # the run periods' fix route: ens_data_fix with one lookup replaced (DIR-RULING PERIODFIX-WRAPPER-1222)
    wrappers.append("nd-unfolding/ensemble/periodfix/ens_period_fix.py")
    own.append(f"{PKG}/fix-files-ki113.json")
    rest = ["nd-unfolding/ess_e/ess_capture.py", "nd-unfolding/evw5d/evw5d.py", "setup_salloc_env.sh"]
    files = sorted({*own, *pilot, *wrappers, *rest})
    missing = [f for f in files if not (REPO / f).is_file()]
    if missing:
        raise SystemExit(f"fill_arrays_a_pins: missing {missing}")
    return files


#: connect_arrays_a.sh's TAPE_RE (an ERE), in Python: the launcher refuses (exit 6) if any bound package file or the
#: login snapshot has a line it matches. Checked here too, so an edit fails at fill time, not at launch (read 5, #1).
TAPE_RE = re.compile(r'(^|[/"\s=])[.]tape([/"\s]|$)')


def tape_hits(login_text: str) -> list[str]:
    """Each line the launcher's static blinding scan would refuse: in the bound package files and the login."""
    hits = []
    texts = [(f, (REPO / f).read_text(errors="replace")) for f in bound_files() if f.startswith(PKG + "/")]
    for name, text in [*texts, (LOGIN.name, login_text)]:
        hits += [f"{name}:{i}: {line.strip()[:120]}" for i, line in enumerate(text.splitlines(), 1)
                 if TAPE_RE.search(line)]
    return hits


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def filled_login(text: str) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise SystemExit("fill_arrays_a_pins: login_arrays_a.sh has no single BOUND heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    rows = "".join(f"{sha(REPO / f)}  {f}\n" for f in bound_files())
    text = text[:i] + rows + text[j:]
    for begin, name in zip(CBEGIN, CONES):    # each CONE heredoc: exactly its cone file's bytes, ended by a CONE line
        cone = (HERE / name).read_bytes().decode()
        if not cone.endswith("\n") or any(not l or l.startswith("/") or ".." in l.split("/") for l in cone.splitlines()):
            raise SystemExit(f"fill_arrays_a_pins: {name} is not one repo-relative dir per line")
        if text.count(begin) != 1:
            raise SystemExit("fill_arrays_a_pins: login_arrays_a.sh has no single CONE heredoc for " + name)
        i = text.index(begin) + len(begin)
        j = text.index("\n" + CEND, i - 1) + 1
        text = text[:i] + cone + text[j:]
    return text


def filled_connect(text: str, login_sha: str, fetch_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\n", f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("fill_arrays_a_pins: connect_arrays_a.sh has no single SL_SHA/SF_SHA pair")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: fill_arrays_a_pins.py [--check]")
    landed = [c for c in PENDING if (REPO / PKG / "tables" / f"arrays-a-{c}.json").exists()]
    if landed:
        print(f"fill_arrays_a_pins: {landed} still PENDING but its table exists: take it out of PENDING to bind it")
        return 1
    login_old = LOGIN.read_text()
    login_new = filled_login(login_old)
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    conn_old = CONNECT.read_text()
    conn_new = filled_connect(conn_old, login_sha, sha(FETCH))
    drift = [p.name for p, old, new in ((LOGIN, login_old, login_new), (CONNECT, conn_old, conn_new)) if old != new]
    hits = tape_hits(login_new)
    if hits:
        print("fill_arrays_a_pins: the launcher's blinding scan would refuse (exit 6) on:\n  " + "\n  ".join(hits))
        return 1
    if check:
        print(f"fill_arrays_a_pins --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'}")
        return 1 if drift else 0
    LOGIN.write_text(login_new)
    CONNECT.write_text(conn_new)
    print(f"bound {len(bound_files())} files; login {login_sha}; fetch {sha(FETCH)}; "
          f"launcher {hashlib.sha256(conn_new.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
