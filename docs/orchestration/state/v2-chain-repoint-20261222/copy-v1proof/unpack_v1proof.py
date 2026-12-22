#!/usr/bin/env python3
"""Check what connect_v1proof.sh brought home, then write the eight files into a new directory (stdlib only).

    python3 -I -B unpack_v1proof.py <s.out> <new directory>

<s.out> must be run E's HPSS archive, at its recorded size and md5, and then a tar of exactly the four CFS files, with nothing before, between
or after them: the total size is exact, and the second tar's padding and end must be zero. Each of the eight must be one plain file with its
pinned sha256 (and its size, where one is recorded). Everything is checked before anything is written. The archive holds 351 files: the names
are read, because the tar format needs that, but only the four listed ones are opened. The files are written to <new directory>.part, which gets
its name at the end and is removed if a write fails.
Exit 0 with a PASS line, or 2 with STOP."""
import hashlib
import io
import os
import shutil
import sys
import tarfile
from pathlib import Path

ARCHIVE = (137320448, "7bb40a119e0d518815b878f5713c2523")
BELOW = "gencmp-e-20261101/rerun1/pred/gencmp_e/"
TAPE = {BELOW + "genie_cv_ch_ana.npz": ("0796848009ab3bc24984102aa2a1a4030663caf83dd70be73d1188bd1acc83a4", None),
        BELOW + "genie_mec_ch_ana.npz": ("0e86e2ef6ddb8e1f6e83c751394b73b3bdf16844765f790c4cb9835535410da8", None),
        BELOW + "gibuu_ch_ana.npz": ("617ce7a1f83284c03d9a8d269bd5029e7332168a97a07544187952c9333607ca", None),
        BELOW + "nuwro_ch_ana.npz": ("b3d1b28d5b2cc365ad9d7d5a5a002795bcbf248811f07a210e542a50dcf8d6a0", None)}
DISK = {"genie_cv_xsec5d_full.npz": ("cfa42210dfe9cadc8e9460333316a639bd719c9ae52ab1144be900372a9adcc2", 1627680),
        "genie_mec_xsec5d_full.npz": ("c179855df6e42a5b8bab1f839aae675c53a5150f132649c855356ad75f26790f", 1632624),
        "gibuu_cv_xsec5d_fluxfix.npz": ("48917692ee1295902db3bec34d6c80e368f020ae7924dabbda7e996c461cca18", 1720180),
        "nuwro_cv_xsec5d_full.npz": ("475a2871304db23efedbd5ab42a32d91c7f1d295b6dd0c907c46aa6d81c48070", 1637412)}
BLOCK, RECORD = 512, 10240      # tar's block, and the size its output is filled up to (fetch_v1proof.sh: --blocking-factor=20)


def up(n, to):
    return -(-n // to) * to


def tar_size():
    """The second tar's size: a header and the padded body for each file, two empty blocks, filled up to a whole record."""
    return up(sum(BLOCK + up(size, BLOCK) for _, size in DISK.values()) + 2 * BLOCK, RECORD)


def members(raw, want, others):
    good, end = {}, 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as t:
        for m in t:
            if m.name not in want:
                if not others:
                    raise ValueError(f"{m.name} is not one of the four files")
                continue
            if not m.isreg() or m.name in good:
                raise ValueError(f"{m.name}: not a plain file, or twice")
            body = t.extractfile(m).read()
            digest, size = want[m.name]
            if hashlib.sha256(body).hexdigest() != digest or size not in (None, len(body)):
                raise ValueError(f"{m.name}: differs from its pin")
            good[m.name] = body
            end = m.offset_data + up(m.size, BLOCK)
            if any(raw[m.offset_data + m.size:end]):
                raise ValueError(f"{m.name}: the padding after it isn't empty")
    if set(good) != set(want):
        raise ValueError(f"missing: {sorted(set(want) - set(good))}")
    if not others and any(raw[end:]):
        raise ValueError("there is something after the last file")
    return good


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    src, out = Path(argv[0]), Path(argv[1])
    size, md5 = ARCHIVE
    try:
        if src.stat().st_size != size + tar_size():
            raise ValueError(f"{src.name} has {src.stat().st_size} bytes, not {size + tar_size()}")
        raw = src.read_bytes()
        if hashlib.md5(raw[:size]).hexdigest() != md5:
            raise ValueError(f"the archive's md5 is {hashlib.md5(raw[:size]).hexdigest()}, not the recorded {md5}")
        good = {**members(raw[:size], TAPE, True), **members(raw[size:], DISK, False)}
        files = {Path(k).name: v for k, v in good.items()}
        if len(files) != 8:
            raise ValueError(f"{len(files)} file names, not 8")
        if os.path.lexists(out):
            raise ValueError(f"{out} exists")
        part = out.with_name(out.name + ".part")
        part.mkdir()
        try:
            for name, body in files.items():
                with open(part / name, "xb") as fh:
                    fh.write(body)
            part.rename(out)
        except BaseException:
            shutil.rmtree(part)
            raise
    except (ValueError, OSError, RecursionError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    print(f"PASS v1proof: 8 files, {sum(map(len, files.values()))} bytes, in {out}; the archive at its recorded size and md5")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
