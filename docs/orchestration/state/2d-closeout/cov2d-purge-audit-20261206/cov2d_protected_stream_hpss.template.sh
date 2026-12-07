#!/bin/bash
# cov2d purge audit (B'): a STREAMED HPSS archive of exposed protected-directory files, without moving a protected atime
# and without staging on pscratch (the director, 2026-12-06). Run on a Perlmutter LOGIN node by
# `ssh … saul.nersc.gov 'nice -n 19 bash -s' < this`; one connect, on the director's GO for this sha, inside cov2d's
# held window. htar is not executable on login nodes (0b88b68c), so the archive is a tar STREAM into `hsi put -`.
#
# The file list is embedded below (made by make_stream_script.py from the 12-06 listing e4eb1557) with each file's
# listed size and mtime; its sha256 is pinned. Every file must be UNDER (or EQUAL to) one of the 36 protected paths,
# canonical, under /pscratch/sd/j/josephrb.
# PASS 1 (no open): lstat every file; it must be a regular file with the listed size and mtime, nlink 1, and its own
#   realpath. Any mismatch is a STOP before anything is written to HPSS.
# PASS 2 (the stream): the embedded Python opens each file ONCE, O_RDONLY | O_NOATIME | O_NOFOLLOW with no fallback,
#   requires fstat == lstat (ino, dev, size, mtime, ctime), and writes it as a GNU tar member (name = the path without
#   its leading /, the listed mtime, numeric owner) to stdout while hashing it; a second lstat must equal the first,
#   atime included, or the stream ABORTS (non-zero) and the part is never renamed. The stream's sha256 is recorded.
# Before the stream: a stdin put/get pilot round trip; hpssquota fresh (used + need must fit); the HPSS directory holds
#   none of the names. After: hashcreate + hashverify; a READ-BACK `hsi get -` piped to the verifier, which re-hashes
#   every member against the stream's manifest (same names, same order, no extra) and the whole stream against its
#   sha256, while the same stream is teed into GNU `tar -tvf -`, whose names, sizes and order must equal the manifest
#   (a standard reader, the director's condition); a final lstat of every original (atime, size, mtime, ctime, ino
#   unchanged); only then `hsi mv` to the final name. Nothing is written on pscratch except the new lane's receipts;
#   nothing on CFS; no touch.
# Exit 0 = archived and verified; 9 = stopped before writing to HPSS; 1 = stopped or failed after.
P=/pscratch/sd/j/josephrb
LANE=$P/cov2d-protected-stream-20261206
H=/home/j/josephrb/cov2d-protected-stream-20261206
R=cov2d-protected-stream-20261206
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
LIST_SHA=__LIST_SHA__
PROTECTED_SHA256=8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79
PROTECTED='__PROTECTED__'
O=$LANE/hpss
TAR=$H/$R.tar
TARP=$H/$R.tar.part
set -o noclobber
export LC_ALL=C
bail() { echo "STOP (nothing archived): $*"; exit 9; }
for t in hsi hpssquota sha256sum awk cmp tar tee mkfifo; do command -v "$t" > /dev/null || bail "no $t on $(hostname)"; done
[ -x "$PY" ] || bail "no $PY"
s=$(printf '%s\n' "$PROTECTED" | sha256sum | cut -d' ' -f1)
[ "$s" = "$PROTECTED_SHA256" ] || bail "the embedded protected list differs from its pinned sha256 ($s)"
for x in "$LANE" "$LANE.partial"; do [ ! -e "$x" ] && [ ! -L "$x" ] || bail "$x exists"; done
mkdir "$LANE" || bail "mkdir $LANE"
mkdir "$O" || bail "mkdir $O"
umask 077
exec >| >(tee -a "$O/hpss.log") 2>&1   # >| : noclobber must not refuse the process substitution
echo "node $(hostname) $(date -u +%FT%TZ) lane $LANE target $TAR"
cat > "$O/list.json" <<'LISTEOF'
__LIST__
LISTEOF
got=$(sha256sum "$O/list.json" | cut -d' ' -f1)
[ "$got" = "$LIST_SHA" ] || bail "the embedded list is $got, not $LIST_SHA"
printf '%s\n' "$PROTECTED" | grep -v '^#' | grep . > "$O/protected.txt"
cat > "$O/stream.py" <<'PYEOF'
import hashlib, json, os, stat, sys, tarfile
mode, lst, protf, outdir = sys.argv[1:5]
P = "/pscratch/sd/j/josephrb"
NA = getattr(os, "O_NOATIME", None)
rows = json.load(open(lst))
prot = [l.strip() for l in open(protf) if l.strip()]
ident = lambda s: (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")

def check(rows):
    """pass 1: lstat only; the listed size and mtime, regular, nlink 1, canonical, own realpath, under a protected path"""
    if len(prot) != 36:
        sys.exit("the protected list holds %d paths" % len(prot))
    seen, need, bad = set(), 0, []
    for p, size, mtime in rows:
        if p in seen or not p.startswith(P + "/") or any(c in ("", ".", "..") for c in p[1:].split("/")):
            bad.append("not canonical or repeated: " + p); continue
        seen.add(p)
        if not any(under(p, q) for q in prot):
            bad.append("not under a protected path: " + p); continue
        try:
            st = os.lstat(p)
        except FileNotFoundError:
            bad.append("missing: " + p); continue
        if not stat.S_ISREG(st.st_mode) or st.st_size != size or st.st_mtime_ns != mtime or st.st_nlink != 1:
            bad.append("changed since the listing (type, size, mtime or nlink): " + p); continue
        if os.path.realpath(p) != p:
            bad.append("a symlinked component: " + p); continue
        need += size
    if bad:
        sys.exit("pass 1 refused %d of %d files; first: %s" % (len(bad), len(rows), bad[0]))
    # tar need: a 512-byte header per member (a long name adds a ././@LongLink header and its name block) plus each
    # body padded to 512, plus the end blocks and a margin
    est = sum(512 * (1 + 2 * ((len(p) + 511) // 512 if len(p) > 99 else 0)) + ((s + 511) // 512) * 512 for p, s, _ in rows) + 1048576
    print("pass 1: %d files, %d bytes, tar estimate %d" % (len(rows), need, est))
    open(os.path.join(outdir, "need.txt"), "x").write("%d\n" % est)

class Hasher:
    def __init__(self, raw):
        self.raw, self.h, self.n = raw, hashlib.sha256(), 0
    def read(self, k=-1):
        b = self.raw.read(k) if k is not None and k >= 0 else self.raw.read()
        self.h.update(b); self.n += len(b)
        return b
    def write(self, b):
        self.h.update(b); self.n += len(b)
        return self.raw.write(b)
    def flush(self):
        self.raw.flush()

def stream(rows):
    """pass 2: each original opened once with O_NOATIME|O_NOFOLLOW, no fallback; lstat before == after (atime too)"""
    if NA is None:
        sys.exit("O_NOATIME is not available")
    out = Hasher(sys.stdout.buffer)
    man = open(os.path.join(outdir, "manifest.tsv"), "x")
    with tarfile.open(fileobj=out, mode="w|", format=tarfile.GNU_FORMAT) as tf:
        for p, size, mtime in rows:
            st0 = os.lstat(p)
            fd = os.open(p, os.O_RDONLY | NA | os.O_NOFOLLOW)
            try:
                if ident(os.fstat(fd)) != ident(st0) or st0.st_size != size or st0.st_mtime_ns != mtime:
                    sys.exit("changed between pass 1 and the open: " + p)
                ti = tarfile.TarInfo(p.lstrip("/"))
                ti.size, ti.mtime, ti.mode = size, mtime // 10**9, stat.S_IMODE(st0.st_mode)
                ti.uid, ti.gid, ti.uname, ti.gname = st0.st_uid, st0.st_gid, "", ""
                with os.fdopen(os.dup(fd), "rb") as raw:
                    h = Hasher(raw)
                    tf.addfile(ti, h)
            finally:
                os.close(fd)
            st1 = os.lstat(p)
            if h.n != size:
                sys.exit("short read: %s (%d of %d)" % (p, h.n, size))
            if ident(st1) != ident(st0) or st1.st_atime_ns != st0.st_atime_ns:
                sys.exit("lstat after differs from before (atime %d -> %d): %s" % (st0.st_atime_ns, st1.st_atime_ns, p))
            man.write("%s\t%d\t%s\t%d\t%d\n" % (h.h.hexdigest(), size, p, st0.st_atime_ns, st0.st_ino))
    out.flush()
    man.close()
    open(os.path.join(outdir, "stream.sha256"), "x").write(out.h.hexdigest() + "\n")
    sys.stderr.write("stream: %d members, %d bytes, sha256 %s\n" % (len(rows), out.n, out.h.hexdigest()))

def verify():
    """the read-back: every member re-hashed against the manifest (same names, order, no extra), the stream too"""
    man = [l.rstrip("\n").split("\t") for l in open(os.path.join(outdir, "manifest.tsv"))]
    want_stream = open(os.path.join(outdir, "stream.sha256")).read().strip()
    src = Hasher(sys.stdin.buffer)
    got, i = [], 0
    with tarfile.open(fileobj=src, mode="r|") as tf:
        for m in tf:
            if not m.isreg():
                sys.exit("a non-regular member: " + m.name)
            f = tf.extractfile(m)
            h = hashlib.sha256()
            for b in iter(lambda: f.read(1 << 22), b""):
                h.update(b)
            got.append((h.hexdigest(), "/" + m.name))
    rest = sys.stdin.buffer.read()
    src.h.update(rest); src.n += len(rest)
    bad = [k for k, (g, w) in enumerate(zip(got, man)) if g != (w[0], w[2])]
    ok = len(got) == len(man) and not bad and src.h.hexdigest() == want_stream
    print("read-back: %d of %d members equal to the manifest; stream sha256 %s %s" % (
        len(got) - len(bad), len(man), src.h.hexdigest(), "EQUAL" if src.h.hexdigest() == want_stream else "DIFFERS"))
    sys.exit(0 if ok else 1)

def tvf():
    """the director's condition: a STANDARD reader. GNU `tar -tvf -` of the read-back stream must list exactly the
    manifest's members, in order, each with its size. Lines are 'perms owner/group size date time name'."""
    man = [l.rstrip("\n").split("\t") for l in open(os.path.join(outdir, "manifest.tsv"))]
    lines = [l.rstrip("\n") for l in open(os.path.join(outdir, "tvf.txt")) if l.strip()]
    got = []
    for l in lines:
        f = l.split()
        if len(f) != 6 or not f[0].startswith("-") or not f[2].isdigit():
            sys.exit("an unparsed tar -tvf line (or a name with a space): %r" % l)
        got.append(("/" + f[5], int(f[2])))
    want = [(m[2], int(m[1])) for m in man]
    ok = got == want
    print("tar -tvf: %d members; %s the manifest (names, sizes, order)" % (len(got), "EQUAL to" if ok else "DIFFERENT from"))
    sys.exit(0 if ok else 1)

def after():
    """the originals once more: lstat only, against the manifest's atime and inode and the listed size and mtime"""
    man = {l.split("\t")[2]: l.rstrip("\n").split("\t") for l in open(os.path.join(outdir, "manifest.tsv"))}
    changed = []
    for p, size, mtime in rows:
        s = os.lstat(p)
        m = man[p]
        if (s.st_atime_ns, s.st_size, s.st_mtime_ns, s.st_ino) != (int(m[3]), size, mtime, int(m[4])):
            changed.append(p)
    print("originals after: %d of %d unchanged%s" % (len(rows) - len(changed), len(rows), "" if not changed else "; first changed " + changed[0]))
    sys.exit(1 if changed else 0)

{"check": lambda: check(rows), "stream": lambda: stream(rows), "verify": verify, "tvf": tvf, "after": after}[mode]()
PYEOF
"$PY" -I -B -S "$O/stream.py" check "$O/list.json" "$O/protected.txt" "$O" || bail "pass 1 refused (see hpss.log)"
need=$(cat "$O/need.txt")
hpssquota > "$O/quota-before.txt" 2>&1 || bail "hpssquota failed"
tob() { awk -v v="$1" 'BEGIN { n = v + 0; u = v; sub(/^[0-9.]+/, "", u)
  m = (u == "B") ? 1 : (u == "KiB") ? 1024 : (u == "MiB") ? 1048576 : (u == "GiB") ? 1073741824 : (u == "TiB") ? 1099511627776 : (u == "PiB") ? 1125899906842624 : -1
  if (m < 0 || v !~ /^[0-9.]+[KMGTP]?i?B$/) { print "BAD"; exit } printf "%.0f\n", n * m }'; }
qline=$(grep 'usage on HPSS' "$O/quota-before.txt" | head -1)
used=$(printf '%s\n' "$qline" | awk -F'|' '{ gsub(/ /, "", $3); print $3 }'); used=$(tob "$used")
quota=$(printf '%s\n' "$qline" | awk -F'|' '{ gsub(/ /, "", $4); print $4 }'); quota=$(tob "$quota")
case "$used$quota" in *BAD*|"") bail "cannot read the HPSS line of hpssquota: '$qline'";; esac
echo "HPSS used $used of $quota bytes; the archive needs about $need"
[ $(( used + need )) -le "$quota" ] || bail "the archive does not fit the HPSS quota"
hsi -q "mkdir -p $H" 2>&1 || bail "hsi mkdir $H"
hsi -q "ls -l $H" > "$O/hsi-ls-before.txt" 2>&1 || bail "hsi could not list $H"
grep -Eq "(^|[[:space:]/])\.?$R\.(tar|tar\.part|put-pilot)\$" "$O/hsi-ls-before.txt"; g=$?
case "$g" in 0) bail "$H already holds an archive or pilot name";; 1) echo "no archive name in $H";; *) bail "grep rc $g";; esac
PILOT="$H/.$R.put-pilot"
printf 'cov2d stream pilot %s\n' "$(date -u +%FT%TZ)" > "$O/pilot.txt"
{ hsi -q "put - : $PILOT" < "$O/pilot.txt"; echo "pilot put rc=$?"
  hsi -q "get - : $PILOT" > "$O/pilot-back.txt"; echo "pilot get rc=$?"; } > "$O/pilot.log" 2>&1
grep -q '^pilot put rc=0$' "$O/pilot.log" && grep -q '^pilot get rc=0$' "$O/pilot.log" && cmp -s "$O/pilot.txt" "$O/pilot-back.txt"; pr=$?
hsi -q "rm $PILOT" >> "$O/pilot.log" 2>&1; echo "pilot rm rc=$?" >> "$O/pilot.log"
[ "$pr" -eq 0 ] || bail "the hsi put/get pilot failed (pilot.log)"
echo "pilot: hsi put - / get - round trip OK"
fin() { echo "hpss rc=$1 $(date -u +%FT%TZ)"
  for k in quota-before.txt hsi-ls-before.txt pilot.log stream.sha256 hashverify.log readback.txt tvf-check.txt after.txt hsi-ls-after.txt; do
    [ -f "$O/$k" ] && { echo "===== $k"; cat "$O/$k"; }; done
  exit "$1"; }
"$PY" -I -B -S "$O/stream.py" stream "$O/list.json" "$O/protected.txt" "$O" 2> "$O/stream.err" | hsi -q "put - : $TARP" > "$O/put.log" 2>&1
ps=("${PIPESTATUS[@]}"); echo "stream rc=${ps[0]} hsi put rc=${ps[1]}"; tail -2 "$O/stream.err"
[ "${ps[0]}" -eq 0 ] && [ "${ps[1]}" -eq 0 ] && [ -s "$O/stream.sha256" ] || { echo "STOP: the stream or the put failed; the part name $TARP is left"; fin 1; }
bad=0
hsi -q "hashcreate $TARP" > "$O/hashcreate.log" 2>&1; hc=$?; echo "hashcreate rc=$hc"
hsi -q "hashverify $TARP" > "$O/hashverify.log" 2>&1; hv=$?; echo "hashverify rc=$hv"
[ "$hc" -eq 0 ] && [ "$hv" -eq 0 ] || bad=1
# the read-back: one hsi get, teed through a FIFO into GNU tar -tvf (a standard reader, the director's condition)
# while the verifier re-hashes every member and the whole stream
mkfifo "$O/tvf.fifo" || { echo "STOP: mkfifo"; fin 1; }
tar -tvf - < "$O/tvf.fifo" > "$O/tvf.txt" 2> "$O/tvf.err" & tpid=$!
hsi -q "get - : $TARP" 2> "$O/get.log" | tee "$O/tvf.fifo" | "$PY" -I -B -S "$O/stream.py" verify "$O/list.json" "$O/protected.txt" "$O" > "$O/readback.txt" 2>&1
ps=("${PIPESTATUS[@]}"); wait "$tpid"; trc=$?; rm -f -- "$O/tvf.fifo"
echo "read-back: hsi get rc=${ps[0]} tee rc=${ps[1]} verify rc=${ps[2]} tar -tvf rc=$trc"; cat "$O/readback.txt"
[ "${ps[0]}" -eq 0 ] && [ "${ps[1]}" -eq 0 ] && [ "${ps[2]}" -eq 0 ] && [ "$trc" -eq 0 ] || bad=1
"$PY" -I -B -S "$O/stream.py" tvf "$O/list.json" "$O/protected.txt" "$O" > "$O/tvf-check.txt" 2>&1 || bad=1
cat "$O/tvf-check.txt"
"$PY" -I -B -S "$O/stream.py" after "$O/list.json" "$O/protected.txt" "$O" > "$O/after.txt" 2>&1 || bad=1
cat "$O/after.txt"
if [ "$bad" -eq 0 ]; then
  if hsi -q "mv $TARP $TAR" > "$O/hsi-mv.log" 2>&1 && hsi -q "ls -l $TAR" > "$O/hsi-ls-after.txt" 2>&1; then
    echo "renamed to $TAR and listed"
  else
    echo "FAILED: the rename or its listing; see hsi-mv.log"; bad=1
  fi
else
  echo "a check failed: the archive stays at the part name $TARP"
fi
hpssquota > "$O/quota-after.txt" 2>&1
fin "$bad"
