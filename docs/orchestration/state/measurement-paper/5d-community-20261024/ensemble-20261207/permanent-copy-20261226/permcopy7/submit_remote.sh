#!/bin/bash
# The copy of 54 original event files, run periods 1L, 1B, 1O and 1P: the login step, sent on stdin as `bash -s first` or `bash -s repeat`. submit_remote.sh is written by
# mk_launch.py from submit.tmpl.sh and carries the package's four files as text; there is no clone and no download.
# In order: the queue against the fence, cov2d's jobs, whether the quota command answers, the scratch room, all before the first write; one new run
# folder with the four files, each checked against its sum; their tests, with made-up files; ONE held job (enscopy_perm7, xfer), read back, then
# released. `first` refuses if an earlier run of this copy exists; `repeat` refuses if none does. A repeat is a new step with its own signature.
# Any failure from sbatch on cancels that job, by name if sbatch gave no number. It reads no input file and nothing in the project space.
P=/pscratch/sd/j/josephrb
SHM=/dev/shm
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
J=enscopy_perm7; ACC=m3246; TL=10:00:00
NEED_KIB=20480; NEED_INODES=40                     # 20 MiB, 40 files; it writes far less
MAX_KIB=19756849561; MAX_INODES=9200000            # the director's limits on scratch, this run included
FENCE="cov2d enscopy_"
NTESTS=11
umask 077
[ "$#" -eq 1 ] && [[ $1 =~ ^(first|repeat)$ ]] || { echo "STOP usage: first|repeat"; exit 2; }
RUN=$1; JOB=; SENT=; TT=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
  [[ $TT == "$SHM"/permcopy7-test.* ]] && rm -rf -- "$TT"
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|PYTHON*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
PW=$P/permcopy7-$(date -u +%Y%m%dT%H%M%SZ)
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW run=$RUN"
old=$(compgen -G "$P/permcopy7-*/job.jobid")
[ "$RUN" = repeat ] || [ -z "$old" ] || stop "this copy was already submitted: $old"
[ "$RUN" = first ] || [ -n "$old" ] || stop "a repeat, but no earlier run"
fenced() {   # stops if a queued or running job's name starts with one of FENCE's names
  local sq n
  sq=$(squeue --me -h -o '%j') || stop "squeue failed"
  echo "squeue: [$(tr '\n' ' ' <<< "$sq")]"
  for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
}
fenced
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^(cov2d|enscopy_)/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d or copy job is unended: $cv"
cq=$(timeout 120 cfsquota "$ACC" 2>&1) && grep -E "^$ACC +[0-9]" <<< "$cq" || stop "cfsquota gave no row for $ACC, and the job needs one: $cq"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
room=$(awk 'NR==1 && NF>=8 {u=$2; f=$6; gsub(/\*/,"",u); gsub(/\*/,"",f)
  if ($3 > 0 && $7 > 0 && u ~ /^[0-9]+$/ && f ~ /^[0-9]+$/) printf "%d %d %d %d", u, f, $3-u, $7-f}' <<< "$q")
echo "scratch: [$room] KiB used, files used, KiB free, files free"
[[ $room =~ ^([0-9]+)\ ([0-9]+)\ ([0-9]+)\ ([0-9]+)$ ]] || stop "the scratch quota is unreadable or already exceeded"
[ "${BASH_REMATCH[3]}" -ge "$NEED_KIB" ] && [ "${BASH_REMATCH[4]}" -ge "$NEED_INODES" ] || stop "the scratch room is under $NEED_KIB KiB or $NEED_INODES files"
[ $(( BASH_REMATCH[1] + NEED_KIB )) -le "$MAX_KIB" ] && [ $(( BASH_REMATCH[2] + NEED_INODES )) -le "$MAX_INODES" ] \
  || stop "with this run, scratch would be above $MAX_KIB KiB or $MAX_INODES files"   # what other lanes have reserved is in cov2d's sum, not here
mkdir "$PW" "$PW/code" "$PW/logs" "$PW/run" && cd "$PW/code" || stop "could not make $PW"
cat > copy_inputs.py <<'END-OF-copy_inputs.py' || stop "could not write copy_inputs.py"
#!/usr/bin/env python3
"""Copy the listed input files of version 2 from scratch to one folder in the project space, and read the copies back.

    python3 -I -B -S copy_inputs.py first|repeat LIST LIST_SHA256 SOURCE_ROOT DEST REPORT_FOLDER JOB_ID

It opens the files of LIST and nothing else at the source, never changes the source's access times, and deletes nothing but its own temporary names.

Before the first byte is written, in this order: the list has the given sha256; every source is a plain file of ours with the listed size; DEST does
not exist (first), or if it does, is our folder (repeat); on a repeat, every listed file that is already there has the listed size and sha256; the project space
has room and stays above the reserve.
Then, file by file in the list's order: the bytes read at the source go to a temporary name (<name>.part-<job>); their sum must be the accepted one;
the temporary file is read back and must have the same sum; only then does it get its final name. So a file under its final name is a good copy, also
when the job is cut short. A repeat skips such files and never reuses a temporary one.
At the end every copy is opened and read once more, and REPORT-<job>.tsv (one line per file) goes to DEST and to REPORT_FOLDER.

A source that isn't the recorded file (missing, of another size, with another sum, a link, not ours) doesn't stop the others: it is named, it never gets its final
name in the copy, and the last line is STOP with all such names. If none is the recorded file, nothing is written. A source that changes while the job runs
stops everything.

Exit 0: done, last line DONE. Exit 9: stopped before anything was written. Exit 1: stopped later, or some sources aren't the recorded files; what is there stays."""
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import time

COLUMNS = ["order", "group", "path", "bytes", "sha256", "record"]
REPORT = ["order", "group", "path", "bytes", "source", "copy", "sha256_read_at_source", "sha256_read_from_copy", "sha256_accepted", "record", "result"]
PROJECT = "m3246"
KEEP_GB, KEEP_FILES = 5120, 750_000          # always left free: 5% of the project's space (cov2d's fence), 1% of its files
OLD_COPY = "inputs139-nocopy-20261211"       # the older tool's folder for nine of these files; it must not exist beside DEST
CHUNK = 8 << 20
READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
WROTE = False


class Stop(Exception):
    pass


class Other(Stop):
    """This source isn't the recorded file. The others go on."""


def say(step, **k):
    print(json.dumps({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "step": step, **k}), flush=True)


def need(ok, why):
    if not ok:
        raise Stop(why)


def read_list(path, want):
    with open(path, "rb") as fh:
        raw = fh.read()
    need(hashlib.sha256(raw).hexdigest() == want, "the list does not have the given sha256")
    lines = raw.decode("ascii").splitlines()
    need(lines and lines[0].split("\t") == COLUMNS, "the list's columns are not the expected ones")
    rows = []
    for n, line in enumerate(lines[1:], 1):
        cells = line.split("\t")
        need(len(cells) == len(COLUMNS), f"list line {n}: {len(cells)} columns")
        r = dict(zip(COLUMNS, cells))
        need(r["order"] == str(n), f"list line {n}: the order is {r['order']}")
        need(re.fullmatch(r"[A-Za-z0-9_.+-]+(/[A-Za-z0-9_.+-]+)+", r["path"]) and not {".", ".."} & set(r["path"].split("/")),
             f"list line {n}: {r['path']!r} is not a plain relative path")
        need(re.fullmatch(r"[1-9][0-9]*", r["bytes"]) and re.fullmatch(r"[0-9a-f]{64}", r["sha256"]), f"list line {n}: size or sha256")
        r["bytes"] = int(r["bytes"])
        rows.append(r)
    need(rows and len({r["path"] for r in rows}) == len(rows), "the list is empty or names a path twice")
    return rows


def key(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def plain_file(path, size, what):
    """lstat of a plain file of ours with this size, with no link anywhere in its path."""
    try:
        st = os.lstat(path)
    except OSError as e:
        raise Stop(f"{what} {path}: {e.strerror}")
    need(stat.S_ISREG(st.st_mode) and os.path.realpath(path) == path, f"{what} {path} is not a plain file, or a link leads to it")
    need(st.st_uid == os.getuid(), f"{what} {path} is not ours")
    need(st.st_size == size, f"{what} {path} has {st.st_size} bytes, not {size}")
    return st


def real_folder(path, what):
    need(os.path.realpath(path) == path and os.path.isdir(path), f"{what} {path} is not a folder, or a link leads to it")


def read_sum(path, flags=0, sink=None):
    """sha256 and stat of the bytes read now; with sink, they are written there too."""
    fd = os.open(path, READ | flags)
    try:
        h, before = hashlib.sha256(), os.fstat(fd)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)      # a hint: read from the disks, not from this node's memory
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
            if sink is not None:
                view = memoryview(b)
                while view:
                    view = view[os.write(sink, view):]
        need(key(before) == key(os.fstat(fd)), f"{path} changed while it was read")
        return h.hexdigest(), before
    finally:
        os.close(fd)


def room(rows):
    """Free space and files of the project, from cfsquota, against what is still to be written and the reserve."""
    try:
        p = subprocess.run(["cfsquota", PROJECT], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Stop(f"cfsquota: {e}")
    found = re.findall(rf"^{PROJECT}\s+(\d+)\s+(\d+)\s+\d+\s+(\d+)\s+(\d+)\s+\d+\s*$", p.stdout, re.M)
    need(p.returncode == 0 and len(found) == 1, f"cfsquota gave no single row for {PROJECT}")
    used, quota, files, max_files = map(int, found[0])
    gb = sum(r["bytes"] for r in rows) // 2**30 + 1
    more = 2 * len(rows) + 100                                   # files, their folders, the report
    say("room", free_gb=quota - used, needed_gb=gb, free_files=max_files - files, needed_files=more)
    need(quota - used - gb >= KEEP_GB, f"the project space has {quota - used} GB free; {gb} GB are needed and {KEEP_GB} GB stay free")
    need(max_files - files - more >= KEEP_FILES, f"the project space has room for {max_files - files} files; {KEEP_FILES} stay free")


def folder_for(dest, rel):
    """Make the folders above DEST/rel, one at a time; each must be a real folder."""
    at = dest
    for part in rel.split("/")[:-1]:
        at += "/" + part
        if not os.path.lexists(at):
            os.mkdir(at, 0o750)
        real_folder(at, "the target's folder")
    return at


def sync_folder(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o440)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())


def copy_one(r, src, dst, dest, job):
    part = f"{dst}.part-{job}"
    folder = folder_for(dest, r["path"])
    out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o440)
    try:
        got, st = read_sum(src, os.O_NOATIME, out)
        need(key(st) == r["key"], f"{src} changed since the first look")
        r["read"] = got
        if got != r["sha256"]:
            raise Other(f"{src}: the sha256 read at the source is {got}, not the accepted one; the bytes stay in {part}")
        os.fsync(out)
    finally:
        os.close(out)
    back, _ = read_sum(part)
    need(back == got, f"{part}: the copy reads back as {back}, not {got}")
    os.link(part, dst)                       # never replaces a file
    os.unlink(part)                          # the temporary name only; the file has its final name
    sync_folder(folder)
    return got


def other(r, why):
    r["why"] = str(why)
    say("NOT THE RECORDED FILE", order=int(r["order"]), path=r["path"], why=r["why"])


def run(mode, list_path, list_sha, root, dest, out, job):
    global WROTE
    need(mode in ("first", "repeat") and re.fullmatch(r"[0-9]+", job), "usage: first or repeat, and a job number")
    rows = read_list(list_path, list_sha)
    say("start", mode=mode, files=len(rows), bytes=sum(r["bytes"] for r in rows), dest=dest)
    real_folder(root, "the source")
    real_folder(out, "the report's folder")
    for r in rows:
        r["src"], r["dst"] = f"{root}/{r['path']}", f"{dest}/{r['path']}"
        r["why"], r["key"], r["read"] = "", None, "-"
        try:
            st = plain_file(r["src"], r["bytes"], "source")
        except Stop as e:
            other(r, e)                                          # it is never opened
            continue
        r["key"], r["atime"] = key(st), st.st_atime_ns
    need(any(r["key"] for r in rows), "none of the sources is the recorded file")
    parent = os.path.dirname(dest)
    real_folder(parent, "the target's parent")
    need(not os.path.lexists(f"{parent}/{OLD_COPY}"), f"{parent}/{OLD_COPY} exists")
    if mode == "first":
        need(not os.path.lexists(dest), f"{dest} exists; a first run needs a new folder")
    elif os.path.lexists(dest):
        real_folder(dest, "the target")
        need(os.lstat(dest).st_uid == os.getuid(), f"{dest} is not ours")
    for r in rows:
        r["there"] = os.path.lexists(r["dst"])
        if r["there"]:
            plain_file(r["dst"], r["bytes"], "copy")
            got, _ = read_sum(r["dst"])
            need(got == r["sha256"], f"{r['dst']} is already there with a wrong sha256, {got}")
    todo = [r for r in rows if not r["there"] and r["key"]]
    say("checked", already_there=sum(r["there"] for r in rows), to_copy=len(todo))
    room(todo)
    WROTE = True
    if mode == "first" or not os.path.lexists(dest):
        os.mkdir(dest, 0o750)
    for r in rows:
        if not r["key"]:
            continue
        if r["there"]:
            r["read"], st = read_sum(r["src"], os.O_NOATIME)
            need(key(st) == r["key"], f"{r['src']} changed since the first look")
            if r["read"] != r["sha256"]:
                other(r, f"{r['src']}: the sha256 read at the source is {r['read']}, not the accepted one; the copy is the right file")
                continue
        else:
            try:
                copy_one(r, r["src"], r["dst"], dest, job)
            except Other as e:
                other(r, e)
                continue
        say("already there" if r["there"] else "copied", order=int(r["order"]), path=r["path"], bytes=r["bytes"])
    moved = 0
    lines = ["\t".join(REPORT)]
    for r in rows:                                               # the second reading of every copy, and a last look at every source
        back = "-"
        if r["there"] or not r["why"]:
            plain_file(r["dst"], r["bytes"], "copy")
            back, _ = read_sum(r["dst"])
            need(back == r["sha256"], f"{r['dst']}: the second reading gives {back}, not the accepted sha256")
        if r["key"]:
            st = os.lstat(r["src"])
            need(key(st) == r["key"], f"{r['src']} changed during the job")
            moved += st.st_atime_ns != r["atime"]
        lines.append("\t".join([r["order"], r["group"], r["path"], str(r["bytes"]), r["src"], r["dst"], r["read"], back, r["sha256"], r["record"],
                                "NOT THE RECORDED FILE" if r["why"] else "already there" if r["there"] else "copied"]))
    left = sorted(f"{d}/{f}" for d, _, fs in os.walk(dest) for f in fs if ".part-" in f)
    for p in left:
        say("a temporary file of an earlier run stays", path=p)
    report = ("\n".join(lines) + "\n").encode()
    write_new(f"{dest}/REPORT-{job}.tsv", report)
    write_new(f"{out}/REPORT-{job}.tsv", report)
    sync_folder(dest)
    bad = [r for r in rows if r["why"]]
    need(not bad, f"{len(bad)} of {len(rows)} sources are not the recorded files; the copies of all others are right; access_times_moved={moved} "
                  f"report_sha256={hashlib.sha256(report).hexdigest()}; " + "; ".join(r["why"] for r in bad))
    print(f"DONE files={len(rows)} bytes={sum(r['bytes'] for r in rows)} copied={len(todo)} already_there={len(rows) - len(todo)} "
          f"access_times_moved={moved} temporary_left={len(left)} report_sha256={hashlib.sha256(report).hexdigest()}", flush=True)


def main(argv):
    try:
        need(len(argv) == 7, "usage: first|repeat LIST LIST_SHA256 SOURCE_ROOT DEST REPORT_FOLDER JOB_ID")
        run(*argv)
    except (Stop, OSError, ValueError) as e:
        print(f"STOP {'after the first write' if WROTE else 'before anything was written'}: {e}", flush=True)
        return 1 if WROTE else 9
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
END-OF-copy_inputs.py
cat > files.tsv <<'END-OF-files.tsv' || stop "could not write files.tsv"
order	group	path	bytes	sha256	record
1	mc1L	minerva/minerva_large_files/MC/StandardMC/Playlist1L/MasterAnaDev_mc_AnaTuple_run00113000_Playlist.root	20379530036	57ade93c494afc26e9d65462f3a572bb384ee9d345c9f13741004431be19fda5	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
2	mc1L	minerva/minerva_large_files/MC/StandardMC/Playlist1L/MasterAnaDev_mc_AnaTuple_run00113001_Playlist.root	20972724136	ecd1232b26eb48c57b3e641a130024ad03ae2eac10824c167387deef22bcbff6	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
3	mc1L	minerva/minerva_large_files/MC/StandardMC/Playlist1L/MasterAnaDev_mc_AnaTuple_run00113002_Playlist.root	21082235312	19d433ab9719641df7f45c53a071312ae3ad435bfd9746622647fa495ccb6650	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
4	mc1L	minerva/minerva_large_files/MC/StandardMC/Playlist1L/MasterAnaDev_mc_AnaTuple_run00113003_Playlist.root	20747907119	ee16d6bd5be55f0835a31a640650af9849d8586509ab3a9dc21463c111897acd	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
5	mc1L	minerva/minerva_large_files/MC/StandardMC/Playlist1L/MasterAnaDev_mc_AnaTuple_run00113004_Playlist.root	20965992868	613a9970f71ae69f5c949548caceeea0ddd07ecff4fed5f267f3d8b9b3eb37e2	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
6	mc1L	minerva/minerva_large_files/MC/StandardMC/Playlist1L/MasterAnaDev_mc_AnaTuple_run00113005_Playlist.root	20732819731	93a7ede3c4edaa4867b59feef256718e3d795ed3e9ef31aaba885e7a6842eccf	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
7	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111000_Playlist.root	21456672032	7ab6f65c8c612f4f481df24efa588d5c0d3d21e87e0c02a074987233dc3b3ee4	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
8	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111001_Playlist.root	21719130441	6d86dd032eb363db4afb6fd7b82db63cbeb39a61d12688d96f11bc7c8881ea64	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
9	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111002_Playlist.root	21621344900	45a531407e07963a2aeaa7750b2d209d0c337f9c3822c1b1faae17ceab4b001d	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
10	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111003_Playlist.root	21604975871	64ee10994af6fe989ec7dba0d47c62ecea980d1c73ff61cafc2d76dc60fb4a5f	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
11	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111004_Playlist.root	21536173415	38b5dc090afdee890942bc0737a015cf096069efcc8a2f3add3fb63aa5461376	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
12	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111005_Playlist.root	21652613607	3dff49e03738ff0db2325ac87c8698a5a814cea97745d26e938e9ba51383db7b	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
13	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111006_Playlist.root	21540099700	59008ef3d9dec4b1dfc168ada08f2fc920cf480864cf8fbee35773254cfb09e5	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
14	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111007_Playlist.root	21674042524	a0584f4bd95354e855d48d9cd5e6c4eb7d80d34606af2aab15799925856aa573	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
15	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111008_Playlist.root	21482574785	6618c3139273b8cd873464b7f19973c3d18a39f0e9fdd426d3de89257a1a4ba8	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
16	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111009_Playlist.root	21713147162	f645f5520ba935526f1f8b49aca7199bac8fdc8e2cb890d59113e3f5afb92246	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
17	mc1B	minerva/minerva_large_files/MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111010_Playlist.root	21612720072	f268d855f6ed95bcd42af4b148602651857968d70eb358e4f8755a2670cf23fc	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
18	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113375_Playlist.root	20662968485	59493b73bfdddb01cbdc0922b375cd149931a1b8deec939fe4823ca874f75f4a	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
19	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113376_Playlist.root	20413593716	493b0625524b83ed55780d79dcac68feafee832acf3d9dd9b3d8e5a5965515fc	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
20	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113377_Playlist.root	20912139178	68349f1a30dea65a9fc056049c460a435f5faa7c9797afadd407ea4d10bd332b	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
21	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113378_Playlist.root	20812520997	a04998fb40a09bca050f59928407c7a451d4f377cbdcad192d8de14c1bb96b5e	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
22	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113379_Playlist.root	20845899537	2be2302c76bccaaa05a6a145225996ec0617fb01330e4791725af229f2e6ed6e	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
23	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113380_Playlist.root	20958903943	c5979488d1c38584f8da8e8b52dd3ed48dd0f996ee0a847dca91d074d0ebce7a	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
24	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113381_Playlist.root	20810905842	dfb20bf0c4031e4c52df390dbc869f472d1fdec2a686256f8ff50aaf700f8969	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
25	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113382_Playlist.root	19910250837	40fcacb9ea17b0d4e95d34d3be21d8725ca6e40457fe35074360bc0d8e0f1ac5	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
26	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113383_Playlist.root	20973261814	0a9651940bc7f37f613b96505c0713583827775fa1fe8c5069746f9c3dbbfe00	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
27	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113384_Playlist.root	20768376129	597e59031e3064c6db408b7eb4deeef9de2b5d3a52e4f120b6318896803ae109	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
28	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113385_Playlist.root	20872596300	4cc2406cc31cfa0cf8660b75291df475528544c98618f50d2926c7d9aaec7d38	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
29	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113386_Playlist.root	20009494806	99fb2acbd12b72f37b6a0a04da384cd405274ed0b299cc5484bb5b8b9ef99337	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
30	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113387_Playlist.root	20860663084	6e133ee51b574c9ddfdda6c2d9a5470889ab25884a03cdf52b069eb26c04a5e4	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
31	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113388_Playlist.root	20804726915	2957acee62cc2ed0fd70c9e57e9ac98f9e0feabd35fe9db143085065cd684604	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
32	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113389_Playlist.root	20767591445	41e8f4e0905b722c17302ede4e46399674f0b03ede442e455893774874a71851	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
33	mc1O	minerva/minerva_large_files/MC/StandardMC/Playlist1O/MasterAnaDev_mc_AnaTuple_run00113390_Playlist.root	20697948770	f59cb48dd7cc8fc5985d218c045daab6a1ef8e5717b561342494c38e7fb40c35	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
34	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112000_Playlist.root	20328781801	3c0f6cdc7ee7dd3cb37aff207bce1bbe5faa6f6a57c5af3af35f2a37d261f78d	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
35	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112001_Playlist.root	19922251266	95e3e09896eb036ee48fa724bdfe72148e9f639bf50b3ca69a856663de3df356	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
36	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112002_Playlist.root	20905823417	a69bb8b39e69f0e1b636226a3b0ea5fce679de1467246d214aa33765d2968aa9	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
37	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112003_Playlist.root	20852841436	6ded1746556ebdf6a9cefe67204750685daebbc202d266981a18806e3bed3079	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
38	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112004_Playlist.root	21048904408	934efd3ce6da16e033a13462af7ad84e54d9a5ca7a569ba1e8895d26912753aa	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
39	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112005_Playlist.root	21024687200	35aa9a290a06607f5960a261f3f7505b88f45d6403271accb1e774ce55b95799	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
40	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112006_Playlist.root	21063137103	e1584f1777dc1d1e77bc49b9a523e5018f38844c5460ad36b7b66c71e878ca64	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
41	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112007_Playlist.root	21067785942	64ab32f7dd5ade38c4cd1015cdca7d22bcb10206e78952f3e1399901731d2967	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
42	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112008_Playlist.root	20939216974	5042174b5c183ae2a437d61d9afe9f68ca77ec18ccb37694a3af2a268e46834b	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
43	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112009_Playlist.root	20967923928	7014a9b81e4aace96b0a37d884eeaa293a52a076c4db5db58686d811e29654e6	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
44	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112010_Playlist.root	20823454836	505eedb0e62bcc5bd13e0aa91a74613926d2a09de61e3059ab2e6ee01f9ad474	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
45	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112011_Playlist.root	20966979530	7b84c8bfc5fd10b0a440e369ccc5feeaef6faa5454b81a1d140479f0396ce660	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
46	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112012_Playlist.root	20884953063	fec856b0292b21ef9775d978a731737f7ccca0fd0fc56f254644482bff7030c9	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
47	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112013_Playlist.root	20907389401	fcbb9b9b00d1501a568f56fb7a193603626c1f7c6ee57a98ca4f8f12d5e73680	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
48	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112014_Playlist.root	21005898985	886d186a91e1b24a7348adb478cb3848e34344e7ba69fe3bd74be6da2d3c034d	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
49	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112015_Playlist.root	21086400179	febcb9e051bbdfd0cc1dad1e8e21a5a52c79981aed5283127da7320224dcbd22	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
50	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112016_Playlist.root	20676258989	981252578e4ee17137e56be82d2161a0b29696fc0e1268054a4f090bcd91f1e1	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
51	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112017_Playlist.root	20881100137	07001ea859b0c9b6d500f0e27d4fa62d2052927551496da8904b5015e50739c9	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
52	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112018_Playlist.root	21064414547	a92d8b26a4401bcb15180e9d2aadde2b606e409847979c46d7fd299c3fc8fa15	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
53	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112019_Playlist.root	21000187341	1a24fe296d81e41be2cb97786eb14e9b1d2d658ac2a79470c876fe108ba8e579	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
54	mc1P	minerva/minerva_large_files/MC/StandardMC/Playlist1P/MasterAnaDev_mc_AnaTuple_run00112020_Playlist.root	20897338826	a11040bbbea5f65456a79df4842a54a3cc50f76b0f6d5e95c6931c458917a487	docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt
END-OF-files.tsv
cat > job.sh <<'END-OF-job.sh' || stop "could not write job.sh"
#!/bin/bash
# The copy of 54 original event files, run periods 1L, 1B, 1O and 1P, one xfer job: job.sh <run folder> first|repeat <sha256 of code/SHA256SUMS>, sent by submit_remote.sh.
# It checks the four files beside it against their sums and starts copy_inputs.py, which does all reading and writing outside the run folder.
# It leaves run/DONE or run/STOP; if both are missing after the job's end, the job was cut short. Nothing here starts it again.
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
SRC=/pscratch/sd/j/josephrb
DEST=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/permanent-mc-1L-1B-1O-1P-20270101
PW=$1; RUN=$2; SUMS=$3
umask 027
end() { echo "$2" > "$PW/run/$1"; echo "$1 $2"; echo "end=$(date -u +%FT%TZ)"; [ "$1" = DONE ] && exit 0; exit 2; }
echo "host=$(hostname) job=$SLURM_JOB_ID run=$RUN start=$(date -u +%FT%TZ)"
[ "$#" -eq 3 ] && [ -d "$PW/run" ] && [ -d "$PW/code" ] || { echo "STOP usage: <run folder> first|repeat <sha256>"; exit 2; }
[[ $SLURM_JOB_ID =~ ^[0-9]+$ ]] || end STOP "not inside a job"
s=$(sha256sum < "$PW/code/SHA256SUMS") && [ "${s%% *}" = "$SUMS" ] || end STOP "code/SHA256SUMS is not the submitted one"
(cd "$PW/code" && sha256sum -c --strict SHA256SUMS) || end STOP "a file of the package differs"
list=$(awk '$2 == "files.tsv" {print $1}' "$PW/code/SHA256SUMS")
unset "${!PYTHON@}"
"$PY" -I -B -S "$PW/code/copy_inputs.py" "$RUN" "$PW/code/files.tsv" "$list" "$SRC" "$DEST" "$PW/run" "$SLURM_JOB_ID" > "$PW/run/copy.log" 2> "$PW/run/copy.err"
rc=$?
last=$(tail -n 1 "$PW/run/copy.log")
[ "$rc" -eq 0 ] && [[ $last == "DONE files="* ]] && end DONE "job=$SLURM_JOB_ID ${last#DONE }"
end STOP "job=$SLURM_JOB_ID rc=$rc $last"
END-OF-job.sh
cat > test_copy_inputs.py <<'END-OF-test_copy_inputs.py' || stop "could not write test_copy_inputs.py"
#!/usr/bin/env python3
"""Tests of copy_inputs.py with made-up files of a few kilobytes: python3 -I -B test_copy_inputs.py. They run here and again on the login node, in its
memory, before the job is submitted. Nothing outside the test's own folder is read or written; the quota command is a stand-in."""
import contextlib
import hashlib
import importlib.util
import io
import os
import shutil
import signal
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("copy_inputs", HERE / "copy_inputs.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
QUOTA = "Project   Usage  Quota  Percent  Usage  Quota  Percent\n-----  ----\nm3246   {used}   102400   92   {files}   75000000   52\n"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Copy(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(self.clean)
        self.src, self.out, self.dest = self.d / "scratch", self.d / "run", self.d / "project/new"
        for x in (self.src, self.out, self.dest.parent):
            x.mkdir()
        self.files = {"b/z/first.npz": b"1" * 9000, "a/out/second.npz": b"two" * 5000, "a/out/third.json": b"3\n"}
        for n, b in self.files.items():
            (self.src / n).parent.mkdir(parents=True, exist_ok=True)
            (self.src / n).write_bytes(b)
            os.utime(self.src / n, ns=(10**18, 15 * 10**17))                       # read before it was written: any ordinary read would move the time
        self.lines = ["\t".join(C.COLUMNS)] + ["\t".join([str(i), "g", n, str(len(b)), sha(b), "docs/record.json"]) for i, (n, b) in enumerate(self.files.items(), 1)]
        self.quota, self.job = {"used": 94350, "files": 39302257}, 100
        self.addCleanup(setattr, C, "CHUNK", C.CHUNK)
        C.CHUNK = 4096
        self.addCleanup(setattr, C.subprocess, "run", subprocess.run)
        C.subprocess.run = self.cfsquota

    def clean(self):
        subprocess.Popen(["chmod", "-R", "u+w", str(self.d)]).wait()
        shutil.rmtree(self.d)

    def cfsquota(self, argv, **k):
        self.assertEqual(argv, ["cfsquota", "m3246"])
        return subprocess.CompletedProcess(argv, self.quota.get("rc", 0), QUOTA.format(**self.quota), "")

    def go(self, mode="first", want=None):
        raw = ("\n".join(self.lines) + "\n").encode()
        (self.d / "files.tsv").write_bytes(raw)
        self.job += 1
        C.WROTE, text = False, io.StringIO()
        with contextlib.redirect_stdout(text):
            rc = C.main([mode, str(self.d / "files.tsv"), want or sha(raw), str(self.src), str(self.dest), str(self.out), str(self.job)])
        return rc, text.getvalue()

    def stops(self, rc, why, mode="first", **k):
        got, text = self.go(mode, **k)
        self.assertEqual(got, rc, text)
        self.assertIn(why, text.splitlines()[-1])
        self.assertTrue(text.splitlines()[-1].startswith("STOP "))
        return text

    def tree(self, top):
        return {str(p.relative_to(top)): p.read_bytes() for p in sorted(top.rglob("*")) if p.is_file()}

    def state(self):
        out = {}
        for n in self.files:
            s = os.lstat(self.src / n)
            out[n] = (s.st_ino, s.st_size, s.st_mode, s.st_atime_ns, s.st_mtime_ns, s.st_ctime_ns)
        return out

    def killed(self, writes):
        """A first run in a process of its own, killed at its write number `writes`."""
        pid = os.fork()
        if pid == 0:
            real, n = os.write, [0]

            def write(fd, b):
                n[0] += 1
                if n[0] == writes:
                    os.kill(os.getpid(), signal.SIGKILL)
                return real(fd, b)
            C.os.write = write
            with contextlib.suppress(BaseException):
                self.go()
            os._exit(1)
        self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), -signal.SIGKILL)

    def test_a_first_run(self):
        before = self.state()
        rc, text = self.go()
        self.assertEqual(rc, 0, text)
        self.assertRegex(text.splitlines()[-1], r"^DONE files=3 bytes=24002 copied=3 already_there=0 access_times_moved=0 temporary_left=0 report_sha256=[0-9a-f]{64}$")
        self.assertEqual(self.state(), before)                                    # the source: same files, same times, also the access times
        got = self.tree(self.dest)
        report = got.pop("REPORT-101.tsv")
        self.assertEqual(got, self.files)
        self.assertEqual(self.tree(self.out), {"REPORT-101.tsv": report})
        rows = [x.split("\t") for x in report.decode().splitlines()]
        self.assertEqual(rows[0], C.REPORT)
        for i, (r, (n, b)) in enumerate(zip(rows[1:], self.files.items(), strict=True), 1):
            self.assertEqual(r, [str(i), "g", n, str(len(b)), f"{self.src}/{n}", f"{self.dest}/{n}", sha(b), sha(b), sha(b), "docs/record.json", "copied"])
        self.assertEqual([x for x in text.splitlines() if '"copied"' in x][0].split('"path": "')[1].split('"')[0], "b/z/first.npz")   # the list's order
        self.stops(9, "exists; a first run needs a new folder")

    def test_nothing_is_written_when_a_check_before_fails(self):
        def nothing(why, mode="first", **k):
            self.stops(9, why, mode, **k)
            self.assertEqual((self.tree(self.dest.parent), self.dest.exists(), self.tree(self.out)), ({}, False, {}))
        nothing("the list does not have the given sha256", want="0" * 64)
        for q in ({"used": 97280, "files": 1}, {"used": 1, "files": 74249895}, {"used": 1, "files": 1, "rc": 1}):
            self.quota = q
            nothing("cfsquota gave no" if "rc" in q else "the project space has")
        self.quota = {"used": 97279, "files": 74249894}                            # just enough room, so the next checks decide
        for bad in ("../x.npz", "/a/x.npz", "a//x.npz", "a/./x.npz", "a/x y.npz"):
            keep, self.lines[2] = self.lines[2], self.lines[2].replace("a/out/second.npz", bad)
            nothing("is not a plain relative path")
            self.lines[2] = keep
        self.lines.append(self.lines[1].replace("1\t", "4\t", 1))
        nothing("names a path twice")
        self.lines.pop()
        (self.dest.parent / C.OLD_COPY).mkdir()
        self.stops(9, C.OLD_COPY + " exists")
        (self.dest.parent / C.OLD_COPY).rmdir()
        for n in self.files:
            (self.src / n).rename(self.src / (n + ".away"))
        nothing("none of the sources is the recorded file")
        for n in self.files:
            (self.src / (n + ".away")).rename(self.src / n)
        rc, text = self.go()
        self.assertEqual(rc, 0, text)

    def test_a_wrong_sum_at_the_source(self):
        (self.src / "a/out/second.npz").write_bytes(b"TWO" * 5000)
        os.utime(self.src / "a/out/second.npz", ns=(10**18, 15 * 10**17))
        before = self.state()
        text = self.stops(1, "1 of 3 sources are not the recorded files; the copies of all others are right; access_times_moved=0 ")
        self.assertIn(f"{self.src}/a/out/second.npz: the sha256 read at the source is {sha(b'TWO' * 5000)}, not the accepted one", text.splitlines()[-1])
        got = self.tree(self.dest)
        report = got.pop("REPORT-101.tsv")
        self.assertEqual(got, {"b/z/first.npz": b"1" * 9000, "a/out/second.npz.part-101": b"TWO" * 5000, "a/out/third.json": b"3\n"})     # no final name for it
        self.assertEqual((self.tree(self.out), self.state()), ({"REPORT-101.tsv": report}, before))
        rows = [x.split("\t") for x in report.decode().splitlines()[1:]]
        self.assertEqual([r[-1] for r in rows], ["copied", "NOT THE RECORDED FILE", "copied"])
        self.assertEqual(rows[1][6:9], [sha(b"TWO" * 5000), "-", sha(b"two" * 5000)])
        text = self.stops(1, "1 of 3 sources are not the recorded files", "repeat")                     # a repeat leaves it out again and uses no old part
        self.assertIn('"already_there": 2, "to_copy": 1', text)
        self.assertEqual({n: b for n, b in self.tree(self.dest).items() if not n.startswith("REPORT-")}, {**got, "a/out/second.npz.part-102": b"TWO" * 5000})

    def test_sources_that_are_missing_or_another_kind_of_file(self):
        first, second, third = (self.src / n for n in self.files)
        keep = {n: (self.src / n).read_bytes() for n in self.files}
        for why, spoil in (("has 3 bytes, not 2", lambda: third.write_bytes(b"3\n4")), ("No such file", third.unlink),
                           ("is not a plain file, or a link leads to it", lambda: (third.unlink(missing_ok=True), third.symlink_to(self.d / "files.tsv")))):
            with self.subTest(why):
                spoil()
                text = self.stops(1, why)
                self.assertIn("1 of 3 sources are not the recorded files", text.splitlines()[-1])
                got = self.tree(self.dest)
                report = got.pop(f"REPORT-{self.job}.tsv")
                self.assertEqual(got, {n: b for n, b in self.files.items() if not n.endswith("third.json")})      # never opened, so no temporary file
                self.assertEqual(report.decode().splitlines()[3].split("\t")[6:], ["-", "-", sha(b"3\n"), "docs/record.json", "NOT THE RECORDED FILE"])
                subprocess.Popen(["chmod", "-R", "u+w", str(self.dest)]).wait()
                shutil.rmtree(self.dest)
        second.write_bytes(b"TWO" * 5000)
        text = self.stops(1, "2 of 3 sources are not the recorded files")                                       # two at once, of two kinds
        self.assertEqual(text.count('"NOT THE RECORDED FILE"'), 2)
        self.assertEqual(text.splitlines()[-1].count(str(self.src)), 2)

    def test_a_repeat_when_a_source_has_changed_since(self):
        rc, text = self.go()
        self.assertEqual(rc, 0, text)
        (self.src / "b/z/first.npz").write_bytes(b"0" * 9000)
        (self.src / "a/out/third.json").unlink()
        before = {n: b for n, b in self.tree(self.dest).items() if not n.startswith("REPORT-")}
        text = self.stops(1, "the copy is the right file", "repeat")
        self.assertIn("2 of 3 sources are not the recorded files", text)
        self.assertEqual({n: b for n, b in self.tree(self.dest).items() if not n.startswith("REPORT-")}, before)            # the good copies stay
        rows = [x.split("\t") for x in (self.out / f"REPORT-{self.job}.tsv").read_text().splitlines()[1:]]
        self.assertEqual([(r[7] == r[8], r[10]) for r in rows], [(True, "NOT THE RECORDED FILE"), (True, "already there"), (True, "NOT THE RECORDED FILE")])

    def test_a_source_that_changes_while_the_job_runs_stops_everything(self):
        real = C.copy_one

        def copy_one(r, *a):
            if r["order"] == "1":
                os.utime(self.src / "a/out/second.npz")
            return real(r, *a)
        self.addCleanup(setattr, C, "copy_one", real)
        C.copy_one = copy_one
        self.stops(1, "changed since the first look")
        self.assertEqual(set(self.tree(self.dest)), {"b/z/first.npz", "a/out/second.npz.part-101"})

    def test_a_copy_that_reads_back_differently(self):
        real = os.write

        def write(fd, b):                                                          # one byte goes wrong on its way to the disk
            return real(fd, b"X" + bytes(b)[1:] if bytes(b[:3]) == b"two" else b)
        self.addCleanup(setattr, C.os, "write", real)
        C.os.write = write
        self.stops(1, "the copy reads back as")
        self.assertEqual(set(self.tree(self.dest)), {"b/z/first.npz", "a/out/second.npz.part-101"})

    def test_a_copy_that_changes_before_the_second_reading(self):
        real = C.copy_one

        def copy_one(r, *a):
            got = real(r, *a)
            if r["order"] == "3":
                p = self.dest / "b/z/first.npz"
                p.chmod(0o640)
                p.write_bytes(b"0" * 9000)
            return got
        self.addCleanup(setattr, C, "copy_one", real)
        C.copy_one = copy_one
        self.stops(1, "the second reading gives")
        self.assertEqual(self.tree(self.out), {})

    def test_a_repeat_after_a_kill_in_the_middle_of_a_file(self):
        before = self.state()
        self.killed(5)                                                             # three writes for the first file, then inside the second
        there = self.tree(self.dest)
        self.assertEqual(set(there), {"b/z/first.npz", "a/out/second.npz.part-101"})
        self.assertLess(len(there["a/out/second.npz.part-101"]), 15000)
        kept = os.lstat(self.dest / "b/z/first.npz")
        self.stops(9, "a first run needs a new folder")
        self.job += 1
        rc, text = self.go("repeat")
        self.assertEqual(rc, 0, text)
        self.assertIn("copied=2 already_there=1 access_times_moved=0 temporary_left=1 ", text.splitlines()[-1])
        got = self.tree(self.dest)
        self.assertEqual({n: got[n] for n in self.files}, self.files)
        self.assertEqual(got["a/out/second.npz.part-101"], there["a/out/second.npz.part-101"])           # neither used nor deleted
        self.assertEqual(os.lstat(self.dest / "b/z/first.npz"), kept)
        results = [x.split("\t")[-1] for x in got[f"REPORT-{self.job}.tsv"].decode().splitlines()[1:]]
        self.assertEqual(results, ["already there", "copied", "copied"])
        self.assertEqual(self.state(), before)

    def test_a_repeat_with_a_wrong_file_there(self):
        rc, text = self.go()
        self.assertEqual(rc, 0, text)
        p = self.dest / "a/out/third.json"
        p.unlink()
        q = self.dest / "a/out/second.npz"
        for bad, why in ((b"TWO" * 5000, "is already there with a wrong sha256"), (b"two", "has 3 bytes, not 15000")):
            q.chmod(0o640)
            q.write_bytes(bad)
            self.stops(9, why, "repeat")
            self.assertFalse(p.exists())                                           # it stops before it copies the missing one
            self.assertEqual(q.read_bytes(), bad)

    def test_a_repeat_when_the_first_run_wrote_nothing(self):
        rc, text = self.go("repeat")
        self.assertEqual(rc, 0, text)
        self.assertIn("copied=3 already_there=0", text)
        rc, text = self.go("repeat")                                               # and once more, when all is there
        self.assertEqual(rc, 0, text)
        self.assertIn("copied=0 already_there=3", text)


if __name__ == "__main__":
    unittest.main()
END-OF-test_copy_inputs.py
cat > SHA256SUMS <<'END-OF-SHA256SUMS' || stop "could not write SHA256SUMS"
f5d0dfd00836a58039904722341d93019b2cfc3f71b273b3649160e1e2ddaa18  copy_inputs.py
91c826d302a7d041b8e449078f19209f0f9cc9c7f59feceed97963ea8aca0ced  files.tsv
03cc389f646d72a4dc3d3875e9db9ca131d91faf5c6c25e4f9a87f650e310c6d  job.sh
6b048c2ef97efb73937149297c49d845bf15d87d65f5835b260a98fd314df229  test_copy_inputs.py
END-OF-SHA256SUMS
sha256sum -c --strict SHA256SUMS || stop "a file of the package did not arrive as sent"
s=$(sha256sum < SHA256SUMS) && SUMS=${s%% *} && [[ $SUMS =~ ^[0-9a-f]{64}$ ]] || stop "SHA256SUMS"
chmod 0400 ./* && chmod 0500 job.sh . || stop "chmod"
cd / || stop "cd"
TT=$(mktemp -d "$SHM/permcopy7-test.XXXXXX") || { TT=; stop "mktemp"; }
TMPDIR=$TT timeout 300 "$PY" -I -B "$PW/code/test_copy_inputs.py" > "$PW/logs/tests.log" 2>&1; rc=$?
echo "== tests rc=$rc"; tail -n 60 "$PW/logs/tests.log"
[ "$rc" -eq 0 ] && grep -q "^Ran $NTESTS tests " "$PW/logs/tests.log" && [ "$(tail -n 1 "$PW/logs/tests.log")" = OK ] || stop "the tests did not pass; nothing was submitted"
rm -rf -- "$TT"; TT=
fenced
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -q xfer -C cron --licenses=SCRATCH --no-requeue -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$PW/code/job.sh" "$PW" "$RUN" "$SUMS") \
  || stop "sbatch failed and printed [$b]"         # JOB is still empty here and on the next line, so stop cancels by name
b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b]"
JOB=$b
echo "$JOB" > "$PW/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "QOS=xfer" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] || stop "job $JOB is not one held job on one node"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
