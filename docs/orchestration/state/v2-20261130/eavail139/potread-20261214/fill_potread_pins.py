#!/usr/bin/env python3
"""Write the POT_Total read's generated inputs, the login's BOUND block and the launcher's script pins.

    python3 -B fill_potread_pins.py            write readset-potread.tsv, expected-u.json, login_potread.sh's BOUND
                                               heredoc, connect_potread.sh's SL_SHA/SF_SHA, then render_power.apply
    python3 -B fill_potread_pins.py --check    exit 1 (and change nothing) if a file is not what a fill would write

Built from fill_f0_launch_pins.py (lane/eav139-f0-launch-20261214). Generated, never typed:
  readset-potread.tsv  'path<TAB>read_mode' then one '<path><TAB>plain' row per line of
                       2d-unfolding/playlist_manifests/MEFHC_Data.txt (1818 paths, the spec's file set), in its order;
  expected-u.json      the 12 data playlists' dataPOTUsed from playlist-spread-20261014/outputs/potcheck.json (the
                       spec's self-check table), keyed 1A..1P, floats written by repr (exact round trip).
The chain: the bound files -> login_potread.sh's heredoc (checked by the login and again by the job) -> the login's
and fetch_potread.sh's sha256 in connect_potread.sh -> the launcher's sha256 in the GO. BOUND: this package's reader,
job script and the two generated files; their sources (the manifest, potcheck.json); job_fence_check.py and
make_readset.py with the protected-path config make_readset reads (the A0-N fence). No setup script (read 1, finding 5:
the job activates PyROOT by literal paths). Every digest is computed here from the bytes. Scripts are read and written
as raw bytes, so a CRLF copy is drift. Both generated files are validated by the reader's own loaders (load_readset,
load_expected: path regex, playlists, row count, duplicate keys) before anything is written (read 1, finding 4).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
PKG = HERE.relative_to(REPO).as_posix()
_rp_spec = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
_pms_spec = importlib.util.spec_from_file_location("pot_meta_sum", HERE / "pot_meta_sum.py")
pms = importlib.util.module_from_spec(_pms_spec)
_pms_spec.loader.exec_module(pms)
LOGIN, FETCH, CONNECT = HERE / "login_potread.sh", HERE / "fetch_potread.sh", HERE / "connect_potread.sh"
READSET, EXPECTED = HERE / "readset-potread.tsv", HERE / "expected-u.json"
MANIFEST = "2d-unfolding/playlist_manifests/MEFHC_Data.txt"
POTCHECK = "docs/orchestration/state/2d-closeout/playlist-spread-20261014/outputs/potcheck.json"
A0N = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n"
PROT_CONFIG = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/flux4-20261126/"
               "production-config.ready.json")       # make_readset.PROTECTED_CONFIG
BEGIN = "cat > \"$PW/bound.sha256\" <<'SUMS'\n"
END = "SUMS\n# --- end BOUND\n"
PLAYLISTS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
KEY_RE = re.compile(r"/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_(1[A-P])\.root")
N_ROWS = 1818


def die(msg: str):
    raise SystemExit(f"fill_potread_pins: {msg}")


def raw(p: Path) -> str:
    if not p.is_file():
        die(f"no {p.name}")
    return p.read_bytes().decode("utf-8")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def readset_text() -> str:
    lines = raw(REPO / MANIFEST).split("\n")
    if lines[-1] == "":
        lines.pop()
    if len(lines) != N_ROWS or len(set(lines)) != N_ROWS or any(not ln or "\t" in ln or "\r" in ln for ln in lines):
        die(f"{MANIFEST} is not {N_ROWS} distinct plain lines")
    return "path\tread_mode\n" + "".join(f"{ln}\tplain\n" for ln in lines)


def expected_text() -> str:
    try:
        d = json.loads(raw(REPO / POTCHECK), object_pairs_hook=pms._no_dup)
    except pms.InputError as x:
        die(f"potcheck.json: {x}")
    out = {}
    for k, v in d.items():
        m = KEY_RE.fullmatch(k)
        if m:
            if m.group(1) in out:
                die(f"potcheck.json names playlist {m.group(1)} twice")
            out[m.group(1)] = v["dataPOTUsed"]
    if sorted(out) != sorted(PLAYLISTS) or any(type(v) is not float for v in out.values()):
        die("potcheck.json does not give one float dataPOTUsed for each of the 12 data playlists")
    return "{\n" + ",\n".join(f' "{pl}": {out[pl]!r}' for pl in PLAYLISTS) + "\n}\n"


def validate(rs: str, ex: str) -> None:
    """Run the generated texts through the reader's own loaders, exactly as the job will."""
    with tempfile.TemporaryDirectory(prefix="fillpot-") as d:
        for name, text in (("rs.tsv", rs), ("ex.json", ex)):
            Path(d, name).write_bytes(text.encode("utf-8"))
        try:
            pms.load_readset(str(Path(d, "rs.tsv")))
            pms.load_expected(str(Path(d, "ex.json")))
        except (pms.InputError, ValueError) as x:
            die(f"a generated file fails the reader's loader: {x}")


def bound_files() -> list[str]:
    files = sorted({f"{PKG}/pot_meta_sum.py", f"{PKG}/sbatch_potread.sh", f"{PKG}/readset-potread.tsv",
                    f"{PKG}/expected-u.json", MANIFEST, POTCHECK, f"{A0N}/job_fence_check.py",
                    f"{A0N}/make_readset.py", PROT_CONFIG})
    if not (REPO / ".git").exists():
        die(f"{REPO} is not the repository root (no .git)")
    generated = {f"{PKG}/readset-potread.tsv", f"{PKG}/expected-u.json"}     # written by this run; --check: drift
    missing = [f for f in files if f not in generated and not (REPO / f).is_file()]
    if missing:
        die(f"missing {missing}")
    return files


def filled_login(text: str, digests: dict) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        die("login_potread.sh has no single BOUND heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    rows = "".join(f"{digests[f]}  {f}\n" for f in bound_files())
    return text[:i] + rows + text[j:]


def filled_connect(text: str, login_sha: str, fetch_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\n", f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", text, flags=re.M)
    if n != 1:
        die("connect_potread.sh has no single SL_SHA/SF_SHA pair")
    return render_power.apply(out)      # the power predicate and (render_portable, via apply) the portability block


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        die("usage: fill_potread_pins.py [--check]")
    pairs = []
    rs_new, ex_new = readset_text(), expected_text()
    validate(rs_new, ex_new)
    for p, new in ((READSET, rs_new), (EXPECTED, ex_new)):
        pairs.append((p, p.read_bytes().decode("utf-8") if p.is_file() else None, new))
    gen = {f"{PKG}/readset-potread.tsv": rs_new, f"{PKG}/expected-u.json": ex_new}
    digests = {f: (hashlib.sha256(gen[f].encode()).hexdigest() if f in gen else sha(REPO / f)) for f in bound_files()}
    login_old = raw(LOGIN)
    login_new = filled_login(login_old, digests)
    pairs.append((LOGIN, login_old, login_new))
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    raw(FETCH)
    conn_old = raw(CONNECT)
    conn_new = filled_connect(conn_old, login_sha, sha(FETCH))
    pairs.append((CONNECT, conn_old, conn_new))
    drift = [p.name for p, old, new in pairs if old != new]
    if check:
        print(f"fill_potread_pins --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'}")
        return 1 if drift else 0
    for p, _, new in pairs:
        p.write_bytes(new.encode("utf-8"))
    print(f"bound {len(bound_files())} files; login {login_sha}; fetch {sha(FETCH)}; "
          f"launcher {hashlib.sha256(conn_new.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
