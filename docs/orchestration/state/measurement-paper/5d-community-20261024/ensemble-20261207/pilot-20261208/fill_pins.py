"""Fill, or check, every digest the pilot's login script and launcher carry. Never typed (memory: compute shas).

    python3 -I fill_pins.py [--check]

Order: (1) pilot_login.sh's TABLES block, from every tables/*.json (sorted, PATH:SHA256 relative to the repo) and
FLUX_SCHEDULED (1 if some attempt is the Flux member and not deferred); (2) its bound.sha256 heredoc, the sha256 of
every BOUND file at this checkout (the wrapper's modules, the job files, every file under tables/, the environment
script); (3) connect_pilot.sh's SL_SHA and SF_SHA, from the filled login and fetch scripts. With --check nothing is
written and the exit is 1 if any value would change.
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
LOGIN, FETCH, LAUNCHER = HERE / "pilot_login.sh", HERE / "pilot_fetch.sh", HERE / "connect_pilot.sh"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bound_files():
    files = [p for p in (REPO / "nd-unfolding/ensemble").glob("*.py") if not p.name.startswith("test_")]
    files += [REPO / "nd-unfolding/evw5d/evw5d.py", REPO / "nd-unfolding/ess_e/ess_capture.py",
              REPO / "setup_salloc_env.sh", HERE / "run_pilot.py", HERE / "sbatch_pilot.sh", HERE / "pilot_refs.py"]
    files += [p for p in (HERE / "tables").rglob("*") if p.is_file()]
    return sorted({p.relative_to(REPO).as_posix() for p in files})


def tables_block():
    specs, flux = [], 0
    for path in sorted((HERE / "tables").glob("*.json")):
        table = json.loads(path.read_text())
        specs.append(f"$HERE/tables/{path.name}:{sha(path)}")
        flux |= any(a.get("gate") == "flux-addendum" and not a.get("deferred") for a in table["attempts"])
    if not specs:
        raise SystemExit("REFUSED: no tables/*.json")
    return f'TABLES="{" ".join(specs)}"\nFLUX_SCHEDULED={int(flux)}\n'


def fill_login(src):
    src = re.sub(r"(# --- TABLES[^\n]*\n).*?(# --- end TABLES\n)", lambda m: m[1] + tables_block() + m[2], src,
                 count=1, flags=re.S)
    sums = "".join(f"{sha(REPO / f)}  {f}\n" for f in bound_files())
    src, n = re.subn(r"(<<'SUMS'\n).*?(\nSUMS\n)", lambda m: m[1] + sums.rstrip("\n") + m[2], src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no SUMS heredoc in pilot_login.sh")
    return src


def fill_launcher(src, login_sha):
    for key, value in (("SL_SHA", login_sha), ("SF_SHA", sha(FETCH))):
        src, n = re.subn(rf"^{key}=.*$", f"{key}={value}", src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"REFUSED: no {key}= line in connect_pilot.sh")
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
    print(f"pilot_login.sh {sha(LOGIN)}\nconnect_pilot.sh {sha(LAUNCHER)}\nchanged: {', '.join(drift) or 'nothing'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
