"""fleet_test_support.py: what a launcher test needs to run a rendered launcher on the fleet VM as well as the laptop
(the director's fleet portability ruling, 2026-12-14).

* private_tmp_base(): a directory whose every component from / is root's or ours with no group/other write, so a
  launcher's safe_dir walk accepts a temp dir made under it. On Darwin, the per-user temp dir (as before). On Linux,
  $XDG_RUNTIME_DIR (/run/user/<uid>, 0700). Otherwise a 0700 directory in the home directory.
* fleet_checkout(d): on Linux, make d a git checkout whose HEAD commits docs/orchestration/fleet-hosts.txt exactly as
  this repo's HEAD has it, so the rendered power predicate's Linux arm (which reads that blob from the launcher's own
  checkout) can PASS. It raises unittest.SkipTest on a Linux host that is not a listed fleet host or has a battery: the
  predicate refuses there by design, so a test that needs it to PASS cannot run. On Darwin it does nothing (the tests
  fake pmset).
* The blob comes from this repo's HEAD when REPO (the root of the tree this file sits in) is itself the top of a git checkout.
  A mutant runner's copy mirror is not: there it comes from the checkout named by $FLEET_HOSTS_REPO (an absolute path
  that is the top of a git checkout whose HEAD has the file), which the runner sets. With neither, fleet_checkout()
  raises RuntimeError on Linux, so the test ERRORs: it never skips because the tree lacks git (DIR-RULING-POWER-SKIP-
  20261214; a skip counted as OK let #2163's connect mutants C31-C35 survive in a copy mirror).
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]   # docs/orchestration/fleet-power/ -> the repo root (was parents[2], <repo>/docs)
HOSTS = "docs/orchestration/fleet-hosts.txt"
GIT_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1"}
HOSTS_REPO_ENV = "FLEET_HOSTS_REPO"
MACHINE_ID = Path("/etc/machine-id")
POWER_SUPPLY = Path("/sys/class/power_supply")


def private_tmp_base():
    if sys.platform == "darwin":
        return os.path.realpath(subprocess.run(["getconf", "DARWIN_USER_TEMP_DIR"], check=True,
                                               stdout=subprocess.PIPE, text=True).stdout.strip())
    run = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    try:
        st = os.stat(run)
        if st.st_uid == os.getuid() and st.st_mode & 0o077 == 0:
            return os.path.realpath(run)
    except OSError:
        pass
    base = Path.home() / ".launcher-test-tmp"
    base.mkdir(mode=0o700, exist_ok=True)
    os.chmod(base, 0o700)
    return str(base.resolve())


def mkdtemp(prefix):
    """a 0700 temp dir under private_tmp_base()"""
    d = tempfile.mkdtemp(prefix=prefix, dir=private_tmp_base())
    os.chmod(d, 0o700)
    return os.path.realpath(d)


def _git_top(path):
    """path's realpath if it is the top of a git checkout (its own .git, not an enclosing repo's), else None"""
    try:
        top = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             env=GIT_ENV)
    except OSError:
        return None
    real = os.path.realpath(path)
    return real if top.returncode == 0 and os.path.realpath(top.stdout.strip()) == real else None


def hosts_blob():
    """HEAD:fleet-hosts.txt from REPO when REPO is a git checkout, else from $FLEET_HOSTS_REPO; RuntimeError if
    neither has it (never None, never a skip)"""
    if _git_top(REPO):
        src, how = REPO, "this repo"
    else:
        env = os.environ.get(HOSTS_REPO_ENV, "")
        if not env:
            raise RuntimeError(f"fleet_test_support: {REPO} is not a git checkout and ${HOSTS_REPO_ENV} is unset: a "
                               f"copy mirror's runner must set it to the repo whose HEAD has {HOSTS} (never a skip)")
        if not os.path.isabs(env) or not _git_top(env):
            raise RuntimeError(f"fleet_test_support: ${HOSTS_REPO_ENV}={env!r} is not an absolute path to the top of "
                               "a git checkout")
        src, how = Path(env), f"${HOSTS_REPO_ENV}"
    r = subprocess.run(["git", "-C", str(src), "show", f"HEAD:{HOSTS}"], capture_output=True, env=GIT_ENV)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"fleet_test_support: HEAD of {src} ({how}) has no {HOSTS}")
    return r.stdout


def _listed_here(blob):
    try:
        mid = MACHINE_ID.read_text().strip()
    except OSError:
        return False
    rows = blob.decode().splitlines()
    psu = POWER_SUPPLY
    battery = psu.is_dir() and any(p.name.startswith("BAT") for p in psu.iterdir())
    return sum(1 for r in rows if r.split("\t")[0] == mid) == 1 and psu.is_dir() and not battery


def fleet_checkout(d):
    if sys.platform == "darwin":
        return
    blob = hosts_blob()
    if not _listed_here(blob):
        raise unittest.SkipTest("the launcher's power predicate refuses on this Linux host (not a listed fleet host, "
                                "or a battery): run it on the fleet VM or the laptop")
    d = Path(d)
    g = ["git", "-c", "user.name=launcher-test", "-c", "user.email=launcher-test@invalid", "-C", str(d)]
    if not (d / ".git").exists():
        subprocess.run(g + ["init", "-q"], check=True, env=GIT_ENV)
    (d / HOSTS).parent.mkdir(parents=True, exist_ok=True)
    (d / HOSTS).write_bytes(blob)
    subprocess.run(g + ["add", "-f", HOSTS], check=True, env=GIT_ENV)
    subprocess.run(g + ["commit", "-q", "-m", "fleet-hosts.txt for the power predicate"], check=True, env=GIT_ENV)


def refuse_power(d, fake_bin_battery):
    """make the next run's power predicate refuse: Darwin, fake_bin_battery() installs a pmset that reports battery
    power; Linux, d's checkout commits an allowlist that does not list this host (the Linux arm then refuses)."""
    if sys.platform == "darwin":
        fake_bin_battery()
        return
    d = Path(d)
    g = ["git", "-c", "user.name=launcher-test", "-c", "user.email=launcher-test@invalid", "-C", str(d)]
    (d / HOSTS).write_text("# machine-id\thost\tdate\truling id\n")
    subprocess.run(g + ["add", "-f", HOSTS], check=True, env=GIT_ENV)
    subprocess.run(g + ["commit", "-q", "-m", "an allowlist without this host"], check=True, env=GIT_ENV)
