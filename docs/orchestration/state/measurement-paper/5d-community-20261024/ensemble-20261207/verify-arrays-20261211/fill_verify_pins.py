#!/usr/bin/env python3
"""Write the verification login's BOUND block and the launcher's script pins from the files in this checkout.

    python3 -B fill_verify_pins.py            rewrite login_verify.sh's BOUND heredoc, then connect_verify.sh's
                                              SL_SHA/SF_SHA
    python3 -B fill_verify_pins.py --check    exit 1 (and change nothing) if either file is not what a fill would write

Both modes also run the launcher's static blinding scan (connect_verify.sh's TAPE_RE) over every bound file and the
login, as the launcher does. They exit 1 before
writing anything if a line would match.

A copy of arrays-a's fill_arrays_a_pins.py with its bound set replaced. The chain, in order: the bound files ->
login_verify.sh's heredoc (the clone's blobs, checked by the login and by the job script) -> login_verify.sh's and
fetch_verify.sh's sha256 in connect_verify.sh -> the launcher's sha256 in the GO.
BOUND: the job script, the guard, the class manifest hook it runs (arrays-a's class_manifest_arrays_a.py), the class
verifier (ensemble_class_verify.py), the module it imports (ensemble_common.py), and the roster the verifier pins
(RELEASE-MANIFEST.tsv); for the roster-keyed 139 classes, the roster-139 verifier (class_verify_roster139.py; it
imports the release verifier and ensemble_common, both bound; DIR-RULING-GUARD-ONE-GIT-LAUNCH-1218); for --mode second-reader, the second reader (second_reader.py) and its H2 definition
(h2_definition.json); for --mode ll5d-rerun, the LL5D class verdict (verify_ll5d_class.py); for --mode f0, the F0 class verdict
(verify_f0_class.py) and the F0 consumer it runs (class_verify_f0.py). Files are read and written as bytes; a carriage return refuses. Every digest is computed
here from the bytes; none is typed.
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
ENS = HERE.parent.relative_to(REPO).as_posix()
LOGIN, FETCH, CONNECT = HERE / "login_verify.sh", HERE / "fetch_verify.sh", HERE / "connect_verify.sh"
BEGIN = "cat > \"$VDIR/bound.sha256\" <<'SUMS'\n"
END = "SUMS\n# --- end BOUND\n"
#: the sparse deploy's cone (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): its bytes fill the login's CONE block, and it is bound
CONE = HERE / "deploy-cone.txt"
CBEGIN = "cat > \"$VDIR/cone.txt\" <<'CONE'\n"
CEND = "CONE\n# --- end CONE\n"


def bound_files() -> list[str]:
    files = sorted({f"{PKG}/sbatch_verify.sh", f"{PKG}/verify_guard.py", f"{PKG}/deploy-cone.txt",
                    f"{PKG}/deploy-needs.txt",                       # sparse-deploy-20261220/make_deploy_needs.py writes it
                    f"{PKG}/parts/periods139.json",                  # verify_guard.PART_FILES (PERIODS-PARTS-1222)
                    f"{PKG}/parts/periods139r.json",
                    f"{ENS}/arrays-a-20261210/class_manifest_arrays_a.py",
                    f"{ENS}/class-verifier-20261209/ensemble_class_verify.py",
                    f"{ENS}/class-verifier-20261209/class_verify_roster139.py",   # the roster-keyed classes run it
                    "nd-unfolding/ensemble/ensemble_common.py",      # the verifier imports it (verify read 1)
                    f"{ENS}/second-reader-20261211/second_reader.py",  # --mode second-reader runs it (plan rev 2)
                    "nd-unfolding/pv-ladder/readouts/h2_definition.json",   # the reader's --definition
                    f"{ENS}/ll5d-class-verify-20261211/verify_ll5d_class.py",   # --mode ll5d-rerun runs it
                    f"{PKG}/class_manifest_latredump.py",           # --mode latredump runs it
                    f"{ENS}/f0-class-verify-20261219/verify_f0_class.py",   # --mode f0 runs it
                    f"{ENS}/class-verifier-20261209/class_verify_f0.py",    # and it runs the F0 consumer
                    "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/"
                    "RELEASE-MANIFEST.tsv"})
    missing = [f for f in files if not (REPO / f).is_file()]
    if missing:
        raise SystemExit(f"fill_verify_pins: missing {missing}")
    return files


#: connect_verify.sh's TAPE_RE (an ERE), in Python: the launcher refuses (exit 6) if a scanned bound file or the login
#: snapshot has a line it matches. Checked here too, so an edit fails at fill time, not at launch.
TAPE_RE = re.compile(r"""(^|[/"'\s=])[.]tape([/"'\s]|$)""")


def bound_bytes() -> dict[str, bytes]:
    """ONE read of each bound file: the same bytes are hashed into the BOUND block and scanned (read 3)."""
    return {f: (REPO / f).read_bytes() for f in bound_files()}


def tape_hits(login_text: str, bound: dict[str, bytes]) -> list[str]:
    hits = []
    texts = [(f, b.decode(errors="replace")) for f, b in bound.items()]
    for name, text in [*texts, (LOGIN.name, login_text)]:
        hits += [f"{name}:{i}: {line.strip()[:120]}" for i, line in enumerate(text.splitlines(), 1)
                 if TAPE_RE.search(line)]
    return hits


def filled_login(text: str, bound: dict[str, bytes]) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise SystemExit("fill_verify_pins: login_verify.sh has no single BOUND heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    rows = "".join(f"{hashlib.sha256(b).hexdigest()}  {f}\n" for f, b in bound.items())
    text = text[:i] + rows + text[j:]
    if text.count(CBEGIN) != 1 or text.count(CEND) != 1 or text.index(CBEGIN) > text.index(CEND):
        raise SystemExit("fill_verify_pins: login_verify.sh has no single CONE heredoc")
    cone = bound[f"{PKG}/deploy-cone.txt"].decode()
    if not cone.endswith("\n") or any(not l or l.startswith("/") or ".." in l.split("/") for l in cone.splitlines()):
        raise SystemExit("fill_verify_pins: deploy-cone.txt is not one repo-relative dir per line")
    i, j = text.index(CBEGIN) + len(CBEGIN), text.index(CEND)
    return text[:i] + cone + text[j:]


def filled_connect(text: str, login_sha: str, fetch_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\n", f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("fill_verify_pins: connect_verify.sh has no single SL_SHA/SF_SHA pair")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: fill_verify_pins.py [--check]")
    raw = {p: p.read_bytes() for p in (LOGIN, CONNECT, FETCH)}      # one read each: checked, hashed and compared
    crlf = [p.name for p, b in raw.items() if b"\r" in b]
    if crlf:
        print(f"fill_verify_pins: carriage returns in {crlf}: the pins hash raw bytes; convert to LF first")
        return 1
    login_old, conn_old = raw[LOGIN].decode(), raw[CONNECT].decode()
    bound = bound_bytes()
    crlf_bound = [f for f, b in bound.items() if b"\r" in b]
    if crlf_bound:
        print(f"fill_verify_pins: carriage returns in bound files {crlf_bound}: convert to LF first")
        return 1
    login_new = filled_login(login_old, bound)
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    fetch_sha = hashlib.sha256(raw[FETCH]).hexdigest()
    conn_new = filled_connect(conn_old, login_sha, fetch_sha)
    drift = [p.name for p, old, new in ((LOGIN, login_old, login_new), (CONNECT, conn_old, conn_new)) if old != new]
    hits = tape_hits(login_new, bound)
    if hits:
        print("fill_verify_pins: the launcher's blinding scan would refuse (exit 6) on:\n  " + "\n  ".join(hits))
        return 1
    if check:
        print(f"fill_verify_pins --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'}")
        return 1 if drift else 0
    LOGIN.write_bytes(login_new.encode())
    CONNECT.write_bytes(conn_new.encode())
    print(f"bound {len(bound)} files; login {login_sha}; fetch {fetch_sha}; "
          f"launcher {hashlib.sha256(conn_new.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
