#!/bin/bash
# T1's at-risk scratch files put back (fs4-t1-fleet-20261220). NERSC may delete a scratch file 56 days after its last
# read; the 121 files the T1 readouts need were copied home on 2026-12-22 (../t1-atrisk-copy-20261222).
# connect_fs4_t1.sh sends this script as its verified snapshot on stdin (`bash -s`) on a NERSC login node, and right
# after it, on the same stdin, the tar that putback_pack.py writes: the copy receipt COPY.tsv, then the files in its order.
# It writes ONLY files that are gone, each checked at the receipt's sha256 before and after the write, and never over an
# existing name. If any file on scratch differs, is a link or cannot be read, all such files are named and nothing is
# written. The files still there are read with O_NOATIME. The last stderr line is putback_rc=<rc>.
# The body is one { ...; exit; } group: bash has read exactly this group when it runs, so python3 gets the tar.
{
set -u
# --- environment-bound constants (the test rewrites only this block)
PS=/pscratch/sd/j/josephrb
# --- end of the block
LIST_SHA=4aa24612dd1f87921ba07ce8f0846c66ff3b718cb91e3428fdd02b7f2d531ad7
N=121
echo "t1 put-back: host=$(hostname) start=$(date -u +%FT%TZ)" >&2
[ -z "${SLURM_JOB_ID-}" ] || { echo "STOP: inside a job" >&2; exit 3; }
/usr/bin/python3 -I -c '
import errno, hashlib, os, stat, sys, tarfile
base, list_sha, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
sha = lambda b: hashlib.sha256(b).hexdigest()
def stop(rc, why):
    print("STOP: " + why, file=sys.stderr); sys.exit(rc)
def scratch(p):   # the sha256 of the file on scratch, None if it is gone
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME)
    except OSError as e:
        return None if e.errno == errno.ENOENT else "unreadable: " + errno.errorcode.get(e.errno, str(e.errno))
    with os.fdopen(fd, "rb") as f:
        return sha(f.read())
got = []
with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as t:
    for m in t:
        if not m.isreg(): stop(2, "a tar member is not a regular file: " + m.name)
        got.append((m.name, t.extractfile(m).read()))
if not got or got[0][0] != "COPY.tsv" or sha(got[0][1]) != list_sha: stop(2, "the tar does not start with the copy receipt")
rows = [l.split("\t") for l in got[0][1].decode().splitlines()][1:]
if len(rows) != n or [r[5] for r in rows] != [g[0] for g in got[1:]]: stop(2, "the tar does not hold the receipt files in order")
if any(r[5].startswith("/") or ".." in r[5].split("/") for r in rows): stop(2, "a path leaves the scratch folder")
bad = [r[5] for r, g in zip(rows, got[1:]) if sha(g[1]) != r[1]]
if bad: stop(2, "not the receipt bytes in the tar: " + " ".join(bad))
now = [scratch(os.path.join(base, r[5])) for r in rows]
for r, s in zip(rows, now):
    if s not in (None, r[1]): print("DIFFERENT\t%s\t%s" % (r[5], s), file=sys.stderr)
if any(s not in (None, r[1]) for r, s in zip(rows, now)): stop(4, "a file on scratch is not the receipt file: nothing written")
made = 0
for r, s, g in zip(rows, now, got[1:]):
    if s is not None: continue
    p = os.path.join(base, r[5]); d = os.path.dirname(p)
    os.makedirs(d, exist_ok=True)
    if os.path.realpath(d) != os.path.join(os.path.realpath(base), os.path.dirname(r[5])): stop(5, "a folder on the way is a link: " + r[5])
    tmp = p + ".putback-tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
    with os.fdopen(fd, "wb") as f:
        f.write(g[1]); f.flush(); os.fsync(f.fileno())
    os.link(tmp, p); os.unlink(tmp)   # link never replaces an existing name
    if scratch(p) != r[1]: stop(5, "written, but it reads back differently: " + r[5])
    print("PUT BACK\t" + r[5]); made += 1
print("put-back: %d of %d files were gone and are back; %d were there and unchanged" % (made, n, n - made))
' "$PS" "$LIST_SHA" "$N"
rc=$?
echo "putback_rc=$rc" >&2
exit "$rc"
}
