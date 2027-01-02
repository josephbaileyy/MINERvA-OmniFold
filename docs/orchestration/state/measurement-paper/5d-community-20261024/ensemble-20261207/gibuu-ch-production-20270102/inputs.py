"""Fresh node copy and access report adapted from #3025 inputs139.py."""
import hashlib
import os
import sys
from pathlib import Path

N_FILES, N_PACKED = 238, 12                       # GiBUU 2019's buuinput2019 (cov2d's look, 2026-12-28)
MAX_PATH = 27                                     # the length of the old short link: GiBUU cuts off long file names
OLD_ACCESS, OLD_CHANGE = 1_000_000_000, 1_100_000_000


def stop(why):
    print(f"STOP {why}", flush=True)
    raise SystemExit(3)


def digest(path):
    h = hashlib.sha256()
    with open(os.open(path, os.O_RDONLY), "rb") as fh:
        while b := fh.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def rows(path):
    return [ln.split("  ", 1) for ln in Path(path).read_text().splitlines()]


def listing(folder):
    """{relative name: size} of every file below folder."""
    out = {}

    def fail(e):
        stop(f"cannot list {e.filename}")
    for d, dirs, names in os.walk(folder, onerror=fail):
        for n in dirs + names:
            if (Path(d) / n).is_symlink() or "\n" in n:
                stop(f"link or invalid name in {d}")
        for n in names:
            p = os.path.join(d, n)
            out[os.path.relpath(p, folder)] = os.stat(p).st_size
    return out


def copy(own, new, out):
    own, new = Path(own), Path(new)
    if len(str(new)) > MAX_PATH:
        stop(f"the path {new} is longer than {MAX_PATH} characters")
    want = listing(own)
    packed = sum(n.endswith(".bz2") for n in want)
    if (len(want), packed) != (N_FILES, N_PACKED):
        stop(f"GiBUU's own folder has {len(want)} files, {packed} of them .bz2, not {N_FILES} and {N_PACKED}")
    flux = own / "neutrino/MINERvA_MEflux.dat"
    if flux.stat().st_size != 5188 or digest(flux) != "37b56a0a0f12d33a5100cd4a3896c09b9ab745a7d57d4118bafb66aec0f4dc95":
        stop("startup flux pin")
    new.mkdir()
    sums = {}
    for n in sorted(want):
        raw = (own / n).read_bytes()
        (new / n).parent.mkdir(parents=True, exist_ok=True)
        with open(new / n, "xb") as fh:
            fh.write(raw)
        sums[n] = hashlib.sha256(raw).hexdigest()
    if listing(new) != want:
        stop("the copy has other names or sizes than GiBUU's own folder")
    with open(out, "x") as fh:
        fh.writelines(f"{h}  {n}\n" for n, h in sums.items())
    check(new, out)
    for n in sums:
        os.utime(new / n, (OLD_ACCESS, OLD_CHANGE))
    print(f"GiBUU's input files: {len(want)} copied from {own} to {new}, {sum(want.values())} bytes, {packed} of them .bz2; names, sizes and sums agree", flush=True)


def check(folder, out):
    want = dict(r[::-1] for r in rows(out))
    if set(listing(folder)) != set(want):
        stop("the copy of GiBUU's input files has other names")
    if bad := [n for n, h in want.items() if digest(Path(folder) / n) != h]:
        stop(f"the copy of GiBUU's input files changed: {bad[:5]}")


def packed(folder, out):
    probe = Path(f"{folder}-access")
    probe.write_text("x")
    os.utime(probe, (OLD_ACCESS, OLD_CHANGE))
    probe.read_text()
    if os.stat(probe).st_atime == OLD_ACCESS:
        print("PACKED can't be told from access times: this node doesn't keep them")
        probe.unlink()
        return
    probe.unlink()
    names = [n for _, n in rows(out)]
    opened = {n for n in names if os.stat(Path(folder) / n).st_atime != OLD_ACCESS}
    for n in names:
        if n.endswith(".bz2"):
            print("PACKED", "opened    " if n in opened else "not opened", n)
    print(f"PACKED {sum(n.endswith('.bz2') for n in opened)} of the .bz2 files and {len(opened)} of all {len(names)} input files were opened so far", flush=True)


def main(argv):
    n = {"copy": (copy, 4), "check": (check, 3), "packed": (packed, 3)}
    if not argv or argv[0] not in n or len(argv) != n[argv[0]][1]:
        print(__doc__)
        return 2
    n[argv[0]][0](*argv[1:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
