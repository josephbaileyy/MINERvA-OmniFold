"""Write the copy package's pins from the working tree; `--check` fails (exit 1) on any drift instead.

    python3 -B fill_pins.py [--check]

- copy_login.sh's bound.sha256 block: the sha256 of every file the jobs run or read from the deploy (BOUND), as
  `sha256  repo/relative/path`, sorted by path;
- connect_ensemble_copy.sh's SL_SHA and SF_SHA: copy_login.sh's and copy_fetch.sh's sha256, after the block above.
"""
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
BOUND = sorted([
    PKG + "/copy-specs.json",
    PKG + "/copy_spec.py",
    PKG + "/ensemble_copy.py",
    PKG + "/ensemble_copy_list.py",
    PKG + "/ensemble_hpss.py",
    PKG + "/ensemble_hpss.sh",
    PKG + "/sbatch_ensemble_copy.sh",
    HERE.parent.relative_to(REPO).as_posix() + "/class-verifier-20261209/ensemble_class_verify.py",
    "nd-unfolding/ensemble/ensemble_common.py",
])
BLOCK = re.compile(r"(cat > \"\$PW/bound\.sha256\" <<'SUMS'\n)(.*?)(^SUMS\n)", re.S | re.M)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def login_text():
    src = (HERE / "copy_login.sh").read_text()
    body = "".join("%s  %s\n" % (sha(REPO / rel), rel) for rel in BOUND)
    new, n = BLOCK.subn(lambda m: m.group(1) + body + m.group(3), src, count=1)
    assert n == 1, "copy_login.sh has no bound.sha256 block"
    return src, new


def connect_text(login):
    src = (HERE / "connect_ensemble_copy.sh").read_text()
    new = src
    for k, digest in (("SL_SHA", hashlib.sha256(login.encode()).hexdigest()), ("SF_SHA", sha(HERE / "copy_fetch.sh"))):
        new, n = re.subn(r"^%s=[0-9a-f]{64}$" % k, "%s=%s" % (k, digest), new, count=1, flags=re.M)
        assert n == 1, k
    return src, render_power.apply(new)


def main(argv):
    check = argv == ["--check"]
    if argv and not check:
        sys.stderr.write("usage: fill_pins.py [--check]\n")
        return 2
    old_l, new_l = login_text()
    old_c, new_c = connect_text(new_l)
    drift = [f for f, o, n in (("copy_login.sh", old_l, new_l), ("connect_ensemble_copy.sh", old_c, new_c)) if o != n]
    if check:
        print("pins: %s" % ("DRIFT in " + ", ".join(drift) if drift else "current"))
        return 1 if drift else 0
    (HERE / "copy_login.sh").write_text(new_l)
    (HERE / "connect_ensemble_copy.sh").write_text(new_c)
    print("pins written: %s" % (", ".join(drift) or "nothing changed"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
