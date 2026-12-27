#!/usr/bin/env python3
"""Show the fetched logs of the test without W, check its products, then unpack them beside the fetch (stdlib only; it opens no product).

    python3 -I -B unpack_loopw.py <OUT, the folder that connect_loopw_fetch.sh made> <PW name>

OUT/s.err is NERSC's log: the job's logs, then, after the line "== TAR", one line "OK <sha256> <bytes> <path>" for each file. OUT/s.out is the tar.
It always prints the log without that list's OK lines, since the folder is closed to other programs. The tar must hold exactly the files of the log, each a plain
file, once, with the same size and sha256, and after them only its closing zeros; and each product must have the sha256 that the job listed. Everything is
checked before anything is written. Then it writes OUT/files/<PW name>/run/..., read-only, and checks each file again from the disk.
The last line says PASS (exit 0), LOGS ONLY (exit 5: the job has no DONE) or STOP (exit 2). A second start stops, because OUT/files is there.
Derived from ../copy-home/unpack_loop.py."""
import hashlib
import re
import sys
import tarfile
from pathlib import Path

NPZ = r"(?:runs/[a-z0-9]+/[a-z0-9]+|ref)/lp_[A-Za-z0-9_]+\.npz"
SMALL = {"manifest.json", "refs.json", "log-w/DONE", "log-w/SHA256SUMS", "log-w/controls.json"}
PRODUCTS = 22  # sixteen runs and the copies of today's six


def digest(fh, to=None):
    h, n = hashlib.sha256(), 0
    while b := fh.read(1 << 22):
        h.update(b)
        n += len(b)
        if to:
            to.write(b)
    return h.hexdigest(), n


def list_start(log):
    """Where the list of files begins: after the last "== TAR", since a job's own log could hold such a line. Without one, the log's end."""
    return len(log) - log[::-1].index("== TAR") if "== TAR" in log else len(log)


def sent(log, pw):
    """{path in the tar: (sha256, bytes)}, from NERSC's log of a fetch that ended well."""
    if "== TAR" not in log:
        raise ValueError("the log has no list of files")
    lines = log[list_start(log):]
    rows = [re.fullmatch(rf"OK ([0-9a-f]{{64}}) (\d+) ({NPZ}|[a-zA-Z0-9./-]+)", ln) for ln in lines if ln.startswith("OK ")]
    if not all(rows) or not re.fullmatch(rf"end=\S+ files={len(rows)} rc=0", lines[-1] if lines else ""):
        raise ValueError("a bad line in the log's list")
    want = {f"{pw}/run/{m[3]}": (m[1], int(m[2])) for m in rows}
    small = {m[3] for m in rows if not re.fullmatch(NPZ, m[3])}
    if len(want) != len(rows) or small != SMALL or len(rows) != PRODUCTS + len(SMALL):
        raise ValueError(f"the log's list is not {PRODUCTS} products and {len(SMALL)} small files, each once")
    return want


def main(argv):
    if len(argv) != 2 or not re.fullmatch(r"loopw-\d{8}T\d{6}Z", argv[1]):
        print(__doc__)
        return 2
    out, pw = Path(argv[0]), argv[1]
    new = out / "files"
    try:
        log, rc = (out / "s.err").read_text(errors="replace").splitlines(), (out / "s-rc.txt").read_text()
        for i, ln in enumerate(log):
            if i < list_start(log) or not ln.startswith("OK "):
                print(f"| {ln}")
        if rc == "5\n" and (out / "s.out").stat().st_size == 0:
            print("LOGS ONLY: the job has no DONE, no product came home")
            return 5
        if rc != "0\n":
            raise ValueError(f"the fetch did not end well (rc {rc.strip()[:20]})")
        want, got = sent(log, pw), {}
        with tarfile.open(out / "s.out", "r:") as t:
            end = 0
            for m in t:
                if not m.isreg() or m.name in got:
                    raise ValueError(f"{m.name}: not a plain file, or twice")
                got[m.name] = digest(t.extractfile(m))
                end = m.offset_data + (m.size + 511) // 512 * 512
            if set(got) != set(want):
                raise ValueError(f"the tar does not hold the listed files: {sorted(set(got) ^ set(want))[:5]}")
            for p in want:
                if got[p] != want[p]:
                    raise ValueError(f"{p}: not the bytes that were read at NERSC")
            listed = [ln.split("  ") for ln in t.extractfile(f"{pw}/run/log-w/SHA256SUMS").read().decode().splitlines()]
            if len(listed) != PRODUCTS or {f"{pw}/run/{name}": sha for sha, name in listed} != {p: s for p, (s, _) in want.items() if p.endswith(".npz")}:
                raise ValueError("a product is not the one that the job listed")
            with open(out / "s.out", "rb") as fh:
                fh.seek(end)
                rest = fh.read(1 << 20)  # two zero blocks of 512, then zeros up to a multiple of 10,240 in all
            if not 1024 <= len(rest) < 1024 + 10240 or rest.strip(b"\0"):
                raise ValueError("the tar does not end as it should")
            new.mkdir(mode=0o700)
            for p in want:
                f = new / p
                f.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with open(f, "xb") as fh:
                    digest(t.extractfile(p), fh)
                f.chmod(0o400)
                with open(f, "rb") as fh:
                    if digest(fh) != want[p]:
                        raise ValueError(f"{p}: changed while unpacking")
    except (ValueError, OSError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    with open(out / "s.out", "rb") as fh:
        print(f"PASS {len(want)} files, {sum(n for _, n in want.values())} bytes, the same sha256 at both ends, in {new}; tar sha256 {digest(fh)[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
