"""Fill, or check, every digest the re-dump's login script and launcher carry. Never typed (memory: compute shas).

    python3 -I fill_pins.py [--check]

Order: (1) latredump_login.sh's TABLE block: TSPEC (tables/latredump.json:SHA256, relative to the repo) and PRODUCER
(the table's producer_commit); (2) its bound.sha256 heredoc, the sha256 of every BOUND file at this checkout (the
wrapper's modules, EVW5D, the ESS capture, the environment script, this package's driver and job script, and every
file under tables/); (3) connect_latredump.sh's SL_SHA and SF_SHA, from the filled login and fetch scripts. With
--check nothing is written and the exit is 1 if any value would change.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
LOGIN, FETCH, LAUNCHER = HERE / "latredump_login.sh", HERE / "latredump_fetch.sh", HERE / "connect_latredump.sh"
TABLE = HERE / "tables" / "latredump.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bound_files():
    files = [p for p in (REPO / "nd-unfolding/ensemble").glob("*.py") if not p.name.startswith("test_")]
    files += [REPO / "nd-unfolding/evw5d/evw5d.py", REPO / "nd-unfolding/ess_e/ess_capture.py",
              REPO / "setup_salloc_env.sh", HERE / "run_latredump.py", HERE / "sbatch_latredump.sh"]
    files += [p for p in (HERE / "tables").rglob("*") if p.is_file()]
    return sorted({p.relative_to(REPO).as_posix() for p in files})


def table_block():
    if not TABLE.is_file():
        raise SystemExit(f"REFUSED: no {TABLE}")
    producer = json.loads(TABLE.read_text())["producer_commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", producer):
        raise SystemExit("REFUSED: the table's producer_commit is not 40 hex")
    return f'TSPEC="$HERE/tables/{TABLE.name}:{sha(TABLE)}"\nPRODUCER={producer}\n'


def fill_login(src):
    src, n = re.subn(r"(# --- TABLE \(written[^\n]*\n).*?(# --- end TABLE\n)", lambda m: m[1] + table_block() + m[2],
                     src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no TABLE block in latredump_login.sh")
    sums = "".join(f"{sha(REPO / f)}  {f}\n" for f in bound_files())
    src, n = re.subn(r"(<<'SUMS'\n).*?(^SUMS\n)", lambda m: m[1] + sums + m[2], src, count=1, flags=re.S | re.M)
    if n != 1:
        raise SystemExit("REFUSED: no SUMS heredoc in latredump_login.sh")
    return src


def fill_launcher(src, login_sha):
    for key, value in (("SL_SHA", login_sha), ("SF_SHA", sha(FETCH))):
        src, n = re.subn(rf"^{key}=.*$", f"{key}={value}", src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"REFUSED: no {key}= line in connect_latredump.sh")
    return src


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    old_login, old_launcher = LOGIN.read_text(), LAUNCHER.read_text()
    login = fill_login(old_login)
    launcher = fill_launcher(old_launcher, hashlib.sha256(login.encode()).hexdigest())
    drift = [p.name for p, old, new in ((LOGIN, old_login, login), (LAUNCHER, old_launcher, launcher)) if old != new]
    if a.check:
        print("pins: " + ("DRIFT in " + ", ".join(drift) if drift else "OK"))
        return 1 if drift else 0
    LOGIN.write_text(login)
    LAUNCHER.write_text(launcher)
    print(f"latredump_login.sh {sha(LOGIN)}\nconnect_latredump.sh {sha(LAUNCHER)}\nchanged: {', '.join(drift) or 'nothing'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
