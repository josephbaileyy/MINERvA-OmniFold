#!/bin/bash
# EAVAIL139 order 3: the STAGE (the director, 2026-12-12, conditions (1)-(3)). It fills a NEW job root's staged/ with
# the order 3 inputs. The order 3 job then reads only these copies, so the scratch purge clock on the originals no longer
# matters.
#
# Run on a Perlmutter login node through saul.nersc.gov by eav139_order3_stage_connect.sh:
#     ssh ... 'bash -s' -- ROOT MEMBERS_SHA SUMS_SHA SCRATCH_SHA TAR_SHA HPSS_TAR < this
# The host is a login node, not dtn01: the RSN kit's DTN probe (2026-11-12) found no hsi there, and A9 rev 3 ran its
# hsi put/get on login.
# Before this runs, the connect has made ROOT (mkdir, never -p, refused if it exists) and ROOT/stage-in/ holding three
# committed files, written by make_inputs_order3.py:
#   members.txt  the tar members to extract;
#   sums.sha256  their "sha256  staged/<member>" lines;
#   scratch.tsv  the 8 validation references: "sha256 <TAB> at <TAB> source [<TAB> fallback ...]".
# The script arrives on stdin, so every command that could read stdin gets < /dev/null.
# This script checks each of those files against the sha256 the connect passes. It writes only under ROOT
# (umask 077, set -C, every mkdir without -p).
# Steps, each a STOP on failure:
#   1. the 8 validation references, which the tar does not hold. For each one, in order, every source is first
#      stat'ed (lstat; the record holds size, atime and mtime), then read by os.open(O_RDONLY | O_NOATIME |
#      O_NOFOLLOW), hashing the bytes. The first source whose bytes have the committed sha256 is written to
#      ROOT/<at> (O_EXCL). A source must be under /pscratch/sd/j/josephrb, outside ROOT, and its realpath must be itself.
#      None of the 8 has any HPSS or CFS copy, so the record names a RETENTION GAP;
#   2. hsi get of HPSS_TAR to ROOT/stage/a9.tar, then sha256 of the fetched file, which must equal TAR_SHA (condition
#      1) before any extraction;
#   3. the member check, by python3 tarfile over the whole archive's headers. No member may be absolute, contain a
#      '..' component, or be a link or a special file. Every named member must appear exactly once, as a regular file;
#   4. GNU tar extracts ONLY the named members (--files-from), into ROOT/staged, refusing to overwrite (--keep-old-files);
#   5. sha256sum --strict -c of every extracted member against sums.sha256; then C-EXACT: staged/ holds exactly the
#      members (111) plus the 8 references, each a regular single-link file at its committed sha256, nothing else;
#   6. the fetched tar is removed (a literal path under ROOT/stage), and ROOT/STAGE-PASS.txt says STAGE PASS.
# Exit 0 = STAGE PASS; 9 = stopped; nothing outside ROOT was written.
umask 077
set -C
export LC_ALL=C
unset PYTHONPATH PYTHONHOME TAR_OPTIONS CDPATH BASH_ENV ENV GREP_OPTIONS    # HOME stays: hsi reads ~/.netrc (read 1)
P=/pscratch/sd/j/josephrb
PY=/usr/bin/python3
bail() { echo "[STOP] $*"; exit 9; }
[ "$#" -eq 6 ] || bail "usage: ROOT MEMBERS_SHA SUMS_SHA SCRATCH_SHA TAR_SHA HPSS_TAR"
ROOT=$1; MEM_SHA=$2; SUMS_SHA=$3; SCR_SHA=$4; TAR_SHA=$5; HTAR=$6
[[ "$ROOT" =~ ^/pscratch/sd/j/josephrb/eav139-order3-20[0-9]{2}[01][0-9][0-3][0-9]$ ]] || bail "bad job root '$ROOT'"
for h in "$MEM_SHA" "$SUMS_SHA" "$SCR_SHA" "$TAR_SHA"; do [[ "$h" =~ ^[0-9a-f]{64}$ ]] || bail "'$h' is not a sha256"; done
[[ "$HTAR" =~ ^/home/j/josephrb/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+\.tar$ ]] || bail "bad HPSS path '$HTAR'"
case "$(hostname -s)" in login[0-9][0-9]) ;; *) bail "host $(hostname -s) is not a login node" ;; esac
[ -z "$SLURM_JOB_ID" ] || bail "a Slurm job is set ($SLURM_JOB_ID)"
for t in hsi tar sha256sum stat find readlink "$PY"; do command -v "$t" > /dev/null || bail "no $t on $(hostname)"; done
tv=$(tar --version < /dev/null) || bail "tar --version"
[[ "$tv" == *"GNU tar"* ]] || bail "tar is not GNU tar"
I=$ROOT/stage-in
[ -d "$ROOT" ] && [ ! -L "$ROOT" ] && [ -d "$I" ] && [ ! -L "$I" ] || bail "$ROOT or $I is missing or a link"
[ "$(readlink -f -- "$ROOT")" = "$ROOT" ] || bail "$ROOT has a symlinked component"
for x in stage staged STAGE-PASS.txt; do [ ! -e "$ROOT/$x" ] && [ ! -L "$ROOT/$x" ] || bail "$ROOT/$x exists"; done
for f in members.txt:$MEM_SHA sums.sha256:$SUMS_SHA scratch.tsv:$SCR_SHA; do
  n=${f%%:*}; w=${f#*:}
  [ -f "$I/$n" ] && [ ! -L "$I/$n" ] || bail "$I/$n is missing or a link"
  s=$(sha256sum < "$I/$n") || bail "sha256 $n"; [ "${s:0:64}" = "$w" ] || bail "$n is ${s:0:64}, not $w"
done
# the lists agree with each other, and every name is a plain relative path
"$PY" -I -B - "$I" <<'PY' || bail "the stage lists"
import re, sys
d = sys.argv[1]
mem = open(d + "/members.txt").read().splitlines()
sums = [l.split("  ", 1) for l in open(d + "/sums.sha256").read().splitlines()]
scr = [l.split("\t") for l in open(d + "/scratch.tsv").read().splitlines()]
ok = re.compile(r"[A-Za-z0-9._+-]+(/[A-Za-z0-9._+-]+)*$")
def plain(p):
    return bool(ok.match(p)) and not any(c in ("", ".", "..") for c in p.split("/"))
bad = [m for m in mem if not plain(m)]
bad += [s[-1] for s in sums if len(s) != 2 or not re.fullmatch(r"[0-9a-f]{64}", s[0]) or not s[1].startswith("staged/")
        or not plain(s[1])]
bad += ["\t".join(r) for r in scr if len(r) < 3 or not re.fullmatch(r"[0-9a-f]{64}", r[0])
        or not r[1].startswith("staged/") or not plain(r[1]) or any(not x.startswith("/pscratch/sd/j/josephrb/") for x in r[2:])]
if bad:
    sys.exit("not plain: %r" % bad[:3])
if sorted(mem) != mem or len(set(mem)) != len(mem) or sorted("staged/" + m for m in mem) != sorted(s[1] for s in sums):
    sys.exit("members.txt and sums.sha256 name different files")
if len(scr) != 8 or {r[1] for r in scr} & {s[1] for s in sums}:
    sys.exit("scratch.tsv is not 8 references disjoint from the tar members")
print("lists: %d members, %d references" % (len(mem), len(scr)))
PY
NMEM=$(( $(wc -l < "$I/members.txt") ))
mkdir "$ROOT/stage" || bail "mkdir $ROOT/stage"
mkdir "$ROOT/staged" || bail "mkdir $ROOT/staged"
exec > >(tee -a "$ROOT/stage/stage.log") 2>&1
echo "node $(hostname) $(date -u +%FT%TZ) root $ROOT tar $HTAR"

# 1. the 8 validation references: stat first, then an O_NOATIME copy whose bytes must have the committed sha256
"$PY" -I -B - "$ROOT" "$I/scratch.tsv" "$ROOT/stage/refs.json" <<'PY' || bail "the validation references (stage/refs.json)"
import hashlib, json, os, stat, sys, time
root, tsv, out = sys.argv[1], sys.argv[2], sys.argv[3]
P = "/pscratch/sd/j/josephrb"
rec, gone = [], []
for line in open(tsv).read().splitlines():
    want, at, *srcs = line.split("\t")
    dst = os.path.join(root, at)
    row = {"at": at, "want": want, "tried": []}
    for src in srcs:
        t = {"src": src}
        row["tried"].append(t)
        if not src.startswith(P + "/") or src.startswith(root + "/") or os.path.realpath(src) != src:
            t["result"] = "refused: not a canonical pscratch path outside the job root"
            continue
        try:
            st = os.lstat(src)
        except FileNotFoundError:
            t["result"] = "missing"
            continue
        except OSError as e:                     # read 2: EACCES/EIO on the stat is recorded, the next source tried
            t["result"] = "refused: lstat %s" % e.__class__.__name__ + (" %s" % e.errno if e.errno else "")
            continue
        t.update(size=st.st_size, atime=int(st.st_atime), mtime=int(st.st_mtime),
                 atime_age_days=round((time.time() - st.st_atime) / 86400, 2))
        if not stat.S_ISREG(st.st_mode):
            t["result"] = "refused: not a regular file"
            continue
        try:                                     # read 1: a failed open/read is recorded and the next source tried
            fd = os.open(src, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
            chunks, h = [], hashlib.sha256()
            with os.fdopen(fd, "rb") as f:
                fs = os.fstat(f.fileno())
                if (fs.st_dev, fs.st_ino) != (st.st_dev, st.st_ino):
                    t["result"] = "refused: the opened file is not the stat'ed one"
                    continue
                for b in iter(lambda: f.read(1 << 22), b""):
                    h.update(b)
                    chunks.append(b)
                fs2 = os.fstat(f.fileno())
            st2 = os.lstat(src)
        except OSError as e:
            t["result"] = "refused: %s" % e.__class__.__name__ + (" %s" % e.errno if e.errno else "")
            continue
        t["sha256"] = h.hexdigest()
        if (st2.st_dev, st2.st_ino, st2.st_size, st2.st_atime_ns, st2.st_mtime_ns) != \
                (st.st_dev, st.st_ino, st.st_size, st.st_atime_ns, st.st_mtime_ns) \
                or (fs2.st_dev, fs2.st_ino, fs2.st_size, fs2.st_mtime_ns) != (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns):
            t["result"] = "refused: size, atime or mtime moved during the read"
            continue
        if t["sha256"] != want:
            t["result"] = "digest differs"
            continue
        os.makedirs(os.path.dirname(dst), mode=0o700, exist_ok=True)
        wfd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(wfd, "wb") as f:
            for b in chunks:
                f.write(b)
        t["result"] = "copied"
        row["copied_from"] = src
        break
    rec.append(row)
    if "copied_from" not in row:
        gone.append(at)
fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    json.dump({"schema": "eav139-order3-refs/1", "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "retention_gap": "these 8 files have no HPSS or CFS copy (sha grep of origin/main, LR 2026-12-12)",
               "refs": rec}, f, indent=1)
for r in rec:
    t = r["tried"][-1]
    print("ref %s: %s from %s (atime age %s d)" % (r["at"].rsplit("/", 1)[1], t.get("result"), t["src"], t.get("atime_age_days")))
if gone:
    sys.exit("no source with the committed digest for: %s" % gone)
print("RETENTION GAP: the 8 gen5d validation references are single-copy on scratch (no HPSS or CFS record)")
PY

# 2. the archive, fetched whole, then its own sha256 before any extraction
T=$ROOT/stage/a9.tar
hsi -q "get $T : $HTAR" < /dev/null > "$ROOT/stage/hsi-get.log" 2>&1 || bail "hsi get rc=$? (stage/hsi-get.log)"
[ -f "$T" ] && [ ! -L "$T" ] || bail "hsi get left no regular file at $T"
s=$(sha256sum < "$T") || bail "sha256 of the fetched tar"
[ "${s:0:64}" = "$TAR_SHA" ] || { rm -f -- "$ROOT/stage/a9.tar"; bail "the fetched tar is ${s:0:64}, not $TAR_SHA (removed)"; }
echo "tar sha256 $TAR_SHA OK ($(stat -c %s -- "$T") bytes)"

# 3. the member check over the whole archive
"$PY" -I -B - "$T" "$I/members.txt" <<'PY' || bail "the member check"
import sys, tarfile
want = open(sys.argv[2]).read().splitlines()
seen, bad = {}, []
with tarfile.open(sys.argv[1], "r:") as t:
    for m in t:
        n = m.name
        if n.startswith("/") or any(c == ".." for c in n.split("/")):
            bad.append("unsafe name %r" % n)
        if m.issym() or m.islnk() or not (m.isreg() or m.isdir()):
            bad.append("%r is a link or special file" % n)
        seen.setdefault(n, []).append(m.isreg())
miss = [n for n in want if seen.get(n) != [True]]
if bad or miss:
    sys.exit("archive refused: %s; named members not one regular file each: %s" % (bad[:3], miss[:3]))
print("members: %d named of %d in the archive; no absolute, '..', link or special member" % (len(want), len(seen)))
PY

# 4. extract ONLY the named members
tar -xf "$T" -C "$ROOT/staged" --no-recursion --keep-old-files --no-same-owner --no-same-permissions \
    --files-from="$I/members.txt" < /dev/null > "$ROOT/stage/tar-x.log" 2>&1 || bail "tar -x rc=$? (stage/tar-x.log)"

# 5. every extracted member at its committed sha256; staged/ holds exactly the members and the 8 references
# C-EXACT (read 1): staged/ holds EXACTLY the 111 members and the 8 references, each a regular single-link file, every
# one (references too, again) at its committed sha256; nothing else, no link, no special file
"$PY" -I -B - "$ROOT" "$I/sums.sha256" "$I/scratch.tsv" "$NMEM" <<'PY' || bail "staged/ is not exactly the members and the references"
import hashlib, os, stat, sys
root, sums, scr, nmem = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
want = {}
for l in open(sums).read().splitlines():
    h, p = l.split("  ", 1)
    want[os.path.join(root, p)] = h
for l in open(scr).read().splitlines():
    h, p = l.split("\t")[:2]
    want[os.path.join(root, p)] = h
if len(want) != nmem + 8:
    sys.exit("the lists name %d files, not %d members + 8 references" % (len(want), nmem))
top = os.path.join(root, "staged")
if not stat.S_ISDIR(os.lstat(top).st_mode):
    sys.exit("staged/ is not a directory")
def walk_error(e):
    raise e
seen, bad = set(), []
for dp, dns, fns in os.walk(top, onerror=walk_error):
    for n in dns + fns:
        q = os.path.join(dp, n)
        st = os.lstat(q)
        if stat.S_ISDIR(st.st_mode):
            continue
        seen.add(q)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            bad.append("not a single-link regular file: " + q)
        elif q in want:
            h = hashlib.sha256()
            with open(q, "rb") as f:
                for b in iter(lambda: f.read(1 << 22), b""):
                    h.update(b)
            if h.hexdigest() != want[q]:
                bad.append("digest differs: " + q)
bad += ["missing: " + q for q in sorted(set(want) - seen)] + ["extra: " + q for q in sorted(seen - set(want))]
if bad:
    sys.exit("; ".join(bad[:4]) + (" (+%d more)" % (len(bad) - 4) if len(bad) > 4 else ""))
print("staged: exactly %d files (%d members + 8 references), each regular, single-link, at its committed sha256"
      % (len(seen), nmem))
PY
# then coreutils' own check of the members, as a second tool (read 2: after C-EXACT, so no link is opened first)
( cd "$ROOT" && sha256sum --strict -c "$I/sums.sha256" ) > "$ROOT/stage/sums-check.log" 2>&1 \
    || bail "a staged member differs from its committed sha256 (stage/sums-check.log)"
nok=$(grep -c ': OK$' "$ROOT/stage/sums-check.log")
[ "$nok" -eq "$NMEM" ] || bail "$nok of $NMEM members verified"

# 6. the fetched tar is removed; the pass marker
rm -f -- "$ROOT/stage/a9.tar" || bail "rm the fetched tar"
echo "STAGE PASS" > "$ROOT/STAGE-PASS.txt" || bail "STAGE-PASS.txt"
echo "STAGE PASS $(date -u +%FT%TZ) members=$NMEM refs=8 tar=$TAR_SHA"
exit 0
