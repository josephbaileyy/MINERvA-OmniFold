#!/usr/bin/env python3
"""Check the copied results of small139 or purity139, then unpack them into a new directory (copyhome-20261222; stdlib only).

    python3 -I -B unpack_results139.py small139 <s.out> <new directory> <PW name> <sha256 of its products.sha256>
    python3 -I -B unpack_results139.py purity139 <s.out> <new directory> <PW name> <sha256 of its products.sha256> <sha256 of background_share.json, or none>

The arguments after the directory are the copy's own. The tar must hold products.sha256 at its digest and exactly the results of a complete job, each
one a plain file, once, at the digest that products.sha256 gives it. Everything is checked before anything is written. It hashes the files and
opens none, and prints no content. The paths below the new directory are those below /pscratch/sd/j/josephrb.
Exit 0 with a PASS line, or 2 with STOP."""
import hashlib
import re
import sys
import tarfile
from pathlib import Path

NAMES = {
    "small139": [f"out/num/data_b-_j{j}.npz" for j in range(1, 21)] + ["out/control/data_b-_j-.npz"]
    + [f"out/closure/nominal/nominal_a0_s{s}.npz" for s in range(816000, 816040)]
    + [f"out/closure/q3/q3_given_eavail_w_a0.3_s{s}.npz" for s in range(817000, 817020)],
    "purity139": [f"out/bkg/bkg_s{s}.npz" for s in range(73001, 73010)] + [f"out/nobkg/nobkg_s{s}.npz" for s in range(73001, 73005)] + ["out/data/data.npz"]}
SHARE = "out/background_share.json"


def digest(fh, to=None):
    h, n = hashlib.sha256(), 0
    while b := fh.read(1 << 22):
        h.update(b)
        n += len(b)
        if to:
            to.write(b)
    return h.hexdigest(), n


def pins(which, pw, listing, want, share):
    """{path in the tar: sha256}, from the job's own list."""
    if listing is None or hashlib.sha256(listing).hexdigest() != want:
        raise ValueError("products.sha256 is missing or not the pinned one")
    rows = [re.fullmatch(r"([0-9a-f]{64})  (\S+)", ln) for ln in listing.decode().splitlines()]
    if not all(rows) or sorted(m[2] for m in rows) != sorted(NAMES[which]):
        raise ValueError(f"products.sha256 does not list exactly the {len(NAMES[which])} results of a complete {which}")
    out = {f"{pw}/products.sha256": want} | {f"{pw}/{m[2]}": m[1] for m in rows}
    return out if share == "none" else out | {f"{pw}/{SHARE}": share}


def main(argv):
    if not (argv and argv[0] in NAMES and len(argv) == (5 if argv[0] == "small139" else 6) and re.fullmatch(argv[0] + r"-\d{8}T\d{6}Z", argv[3])
            and re.fullmatch(r"[0-9a-f]{64}", argv[4]) and re.fullmatch(r"[0-9a-f]{64}|none", argv[5] if len(argv) == 6 else "none")):
        print(__doc__)
        return 2
    which, src, out, pw, want = argv[0], Path(argv[1]), Path(argv[2]), argv[3], argv[4]
    share = argv[5] if len(argv) == 6 else "none"
    try:
        got, listing = {}, None
        with tarfile.open(src, "r:") as t:
            for m in t:
                if not m.isreg() or m.name in got:
                    raise ValueError(f"{m.name}: not a plain file, or twice")
                if m.name == f"{pw}/products.sha256" and m.size < 1 << 16:
                    listing = t.extractfile(m).read()
                got[m.name] = digest(t.extractfile(m))
            pin = pins(which, pw, listing, want, share)
            if set(got) != set(pin):
                raise ValueError(f"not the pinned set: {sorted(set(got) ^ set(pin))[:5]}")
            for p, s in pin.items():
                if got[p][0] != s:
                    raise ValueError(f"{p}: differs from its pin")
            out.mkdir(mode=0o700)
            for p in pin:
                f = out / p
                f.parent.mkdir(parents=True, exist_ok=True)
                with open(f, "xb") as fh:
                    if digest(t.extractfile(p), fh) != got[p]:
                        raise ValueError(f"{p}: changed while unpacking")
    except (ValueError, OSError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    with open(src, "rb") as fh:
        print(f"PASS {which}: {len(got)} files, {sum(n for _, n in got.values())} bytes, in {out}; tar sha256 {digest(fh)[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
