#!/bin/bash
# The copy of the products of version 2's new runs: the login step, sent on stdin as `bash -s first` or `bash -s repeat`. submit_remote.sh is written by
# mk_launch.py from submit.tmpl.sh and carries the package's six files as text; there is no clone and no download.
# In order: the queue against the fence, cov2d's jobs, whether the quota command answers, the scratch room, all before the first write; one new run
# folder with the six files, each checked against its sum; their tests, with made-up files; ONE held job (enscopy_perm4, xfer), read back, then
# released. `first` refuses if an earlier run of this copy exists; `repeat` refuses if none does. A repeat is a new step with its own signature.
# Any failure from sbatch on cancels that job, by name if sbatch gave no number. It reads no input file and nothing in the project space.
P=/pscratch/sd/j/josephrb
SHM=/dev/shm
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
J=enscopy_perm4; ACC=m3246; TL=01:00:00
NEED_KIB=20480; NEED_INODES=40                     # 20 MiB, 40 files; it writes far less
MAX_KIB=19756849561; MAX_INODES=9200000            # the director's limits on scratch, this run included
FENCE="cov2d enscopy_"
NTESTS=8
umask 077
[ "$#" -eq 1 ] && [[ $1 =~ ^(first|repeat)$ ]] || { echo "STOP usage: first|repeat"; exit 2; }
RUN=$1; JOB=; SENT=; TT=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
  [[ $TT == "$SHM"/permcopy4-test.* ]] && rm -rf -- "$TT"
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|PYTHON*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
PW=$P/permcopy4-$(date -u +%Y%m%dT%H%M%SZ)
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW run=$RUN"
old=$(compgen -G "$P/permcopy4-*/job.jobid")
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

Exit 0: done, last line DONE. Exit 9: stopped before anything was written. Exit 1: stopped later; what is there stays."""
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
        need(got == r["sha256"], f"{src}: the sha256 read at the source is {got}, not the accepted one; the bytes stay in {part}")
        os.fsync(out)
    finally:
        os.close(out)
    back, _ = read_sum(part)
    need(back == got, f"{part}: the copy reads back as {back}, not {got}")
    os.link(part, dst)                       # never replaces a file
    os.unlink(part)                          # the temporary name only; the file has its final name
    sync_folder(folder)
    return got


def run(mode, list_path, list_sha, root, dest, out, job):
    global WROTE
    need(mode in ("first", "repeat") and re.fullmatch(r"[0-9]+", job), "usage: first or repeat, and a job number")
    rows = read_list(list_path, list_sha)
    say("start", mode=mode, files=len(rows), bytes=sum(r["bytes"] for r in rows), dest=dest)
    real_folder(root, "the source")
    real_folder(out, "the report's folder")
    for r in rows:
        r["src"], r["dst"] = f"{root}/{r['path']}", f"{dest}/{r['path']}"
        st = plain_file(r["src"], r["bytes"], "source")
        r["key"], r["atime"] = key(st), st.st_atime_ns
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
    todo = [r for r in rows if not r["there"]]
    say("checked", already_there=len(rows) - len(todo), to_copy=len(todo))
    room(todo)
    WROTE = True
    if mode == "first" or not os.path.lexists(dest):
        os.mkdir(dest, 0o750)
    for r in rows:
        if r["there"]:
            r["read"], st = read_sum(r["src"], os.O_NOATIME)
            need(key(st) == r["key"], f"{r['src']} changed since the first look")
            need(r["read"] == r["sha256"], f"{r['src']}: the sha256 read at the source is {r['read']}, not the accepted one")
        else:
            r["read"] = copy_one(r, r["src"], r["dst"], dest, job)
        say("already there" if r["there"] else "copied", order=int(r["order"]), path=r["path"], bytes=r["bytes"])
    moved = 0
    lines = ["\t".join(REPORT)]
    for r in rows:                                               # the second reading of every copy, and a last look at every source
        plain_file(r["dst"], r["bytes"], "copy")
        back, _ = read_sum(r["dst"])
        need(back == r["sha256"], f"{r['dst']}: the second reading gives {back}, not the accepted sha256")
        st = os.lstat(r["src"])
        need(key(st) == r["key"], f"{r['src']} changed during the job")
        moved += st.st_atime_ns != r["atime"]
        lines.append("\t".join([r["order"], r["group"], r["path"], str(r["bytes"]), r["src"], r["dst"], r["read"], back, r["sha256"], r["record"],
                                "already there" if r["there"] else "copied"]))
    left = sorted(f"{d}/{f}" for d, _, fs in os.walk(dest) for f in fs if ".part-" in f)
    for p in left:
        say("a temporary file of an earlier run stays", path=p)
    report = ("\n".join(lines) + "\n").encode()
    write_new(f"{dest}/REPORT-{job}.tsv", report)
    write_new(f"{out}/REPORT-{job}.tsv", report)
    sync_folder(dest)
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
1	trial	fv5d-trial-20261227T045455Z/logs/job-0.out	738	db02193b7b20676cb0d2431329fa541d86b37eb6350030a916953967e17cac34	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/trial-products.tsv
2	trial	fv5d-trial-20261227T045455Z/run/log/DONE-0	93	64d39a9ce7a6e86afdfd661972750ef5b29fa85975be306179d2143fe185d0a3	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/trial-products.tsv
3	trial	fv5d-trial-20261227T045455Z/run/log/part-0/SHA256SUMS	154	2d1896e8bfb2ad2a44c811c8653dd577a186149350a7a5c671f88985aa783f34	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/trial-products.tsv
4	trial	fv5d-trial-20261227T045455Z/run/log/part-0/env.log	404	578badda11c8924a1e91751c5d838c426f19ffc43f1f9cab3bede42d564b7417	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/trial-products.tsv
5	trial	fv5d-trial-20261227T045455Z/run/part-0.tar	6225920	1e930e7bdfcc78659dc85f2b85e336efc1ba3fec2bcb35d60fdf1d8166b882dc	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/trial-products.tsv
6	trial	fv5d-trial-20261227T045455Z/run/part-0.tsv	3105	2c06f695955cee4c899eca6146f6d02a98b416d6865ccca79fbec16686185d96	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/trial-products.tsv
7	all	fv5d-all-20261227T064404Z/logs/job-0.out	2310	d48fe123030dcd38f74eff57a1940b1770dc7778f9e70a0c00170386144acc20	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
8	all	fv5d-all-20261227T064404Z/logs/job-1.out	2219	b15369346b1ffdd7fdca10ed20e4f205c09a149cb8e4013526dcec3029e1e814	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
9	all	fv5d-all-20261227T064404Z/logs/job-2.out	2234	7502cecc4fb51662fa8480533dcf016e354ad6afe9d0f2319019a08ba7eefae1	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
10	all	fv5d-all-20261227T064404Z/logs/job-3.out	2353	f2eaa99b16fd88711211165fd297036fc5d249ef58d7024b971dc6e7206316ca	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
11	all	fv5d-all-20261227T064404Z/run/log/DONE-0	93	7f34a53e8417e1dc522f19e0025aab3370f68c50aa606071f2805ff4ee87ae6e	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
12	all	fv5d-all-20261227T064404Z/run/log/DONE-1	93	28137ba26b8db62819637008d857356b50d25331125792391817e0af5cffeb11	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
13	all	fv5d-all-20261227T064404Z/run/log/DONE-2	93	fa2bd3686429c3fef1d081707f16ff2813351195c7a95bc8d3072ce1ffa955b4	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
14	all	fv5d-all-20261227T064404Z/run/log/DONE-3	93	1a2b154a819879da95610c19e079dc7b047090468f6ecf7fd438a128e61d5342	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
15	all	fv5d-all-20261227T064404Z/run/log/part-0/SHA256SUMS	154	c7f4872138161f2cea3461f48878ac58fa4063d0c3709bd6fb507e2cb278fdd9	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
16	all	fv5d-all-20261227T064404Z/run/log/part-0/env.log	396	c7719fda7df4d490896ec70f6c7cad59ffa0f6aa256cba02c014141a29434d78	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
17	all	fv5d-all-20261227T064404Z/run/log/part-1/SHA256SUMS	154	8d43de3577d172a1ced363021127cb7f7a2fda2fbd6b29682f18b6b263b6be5b	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
18	all	fv5d-all-20261227T064404Z/run/log/part-1/env.log	396	c7719fda7df4d490896ec70f6c7cad59ffa0f6aa256cba02c014141a29434d78	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
19	all	fv5d-all-20261227T064404Z/run/log/part-2/SHA256SUMS	154	ee83ed4aef576045b772e72e2ec27bf8127e305df9fc6bc49420a187a1883d7c	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
20	all	fv5d-all-20261227T064404Z/run/log/part-2/env.log	396	c7719fda7df4d490896ec70f6c7cad59ffa0f6aa256cba02c014141a29434d78	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
21	all	fv5d-all-20261227T064404Z/run/log/part-3/SHA256SUMS	154	634146babb4deac9d1211d18ad3b882da274cccb60dce635fa388ba8b074bb97	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
22	all	fv5d-all-20261227T064404Z/run/log/part-3/env.log	396	c7719fda7df4d490896ec70f6c7cad59ffa0f6aa256cba02c014141a29434d78	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
23	all	fv5d-all-20261227T064404Z/run/part-0.tar	33433600	aa7822a166b9e4f735de470000337c310a67db114142e3f753bd06fa7c85691e	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
24	all	fv5d-all-20261227T064404Z/run/part-0.tsv	17594	7d2ea1b7a211dd29e566048b6e93cb8d123a1192df3caf2cec3ccd1893ae429f	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
25	all	fv5d-all-20261227T064404Z/run/part-1.tar	33423360	ae73c12787362066e8f01de605832036989a1d3aee94c50fd5256258b89cfad6	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
26	all	fv5d-all-20261227T064404Z/run/part-1.tsv	17895	695df2ce32edffe8e688a45e0e1ab043a1237c28f6bdd1f2f26a1a5ae00cebbe	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
27	all	fv5d-all-20261227T064404Z/run/part-2.tar	33423360	9f46355e4670ab0973e481bcae2a2165f7e569204e3a8cc8d708bc1f4642874c	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
28	all	fv5d-all-20261227T064404Z/run/part-2.tsv	17925	8d0f0af0a8246136595b2043b5c43f19c8ba8c96625a53c0ca114ba7d8073198	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
29	all	fv5d-all-20261227T064404Z/run/part-3.tar	33423360	a9c801cc56e758ff848f8aee02a89b50aeadd6254260bf4ac64c791cf1eeb236	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
30	all	fv5d-all-20261227T064404Z/run/part-3.tsv	18163	cb57978aa19dabe3b3dd427ae170af2c00acab3edbcc3a98bedaf9bc8c418844	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226/permcopy4/sums/all-products.tsv
END-OF-files.tsv
cat > job.sh <<'END-OF-job.sh' || stop "could not write job.sh"
#!/bin/bash
# The copy of the products of version 2's new runs, one xfer job: job.sh <run folder> first|repeat <sha256 of code/SHA256SUMS>, sent by submit_remote.sh.
# It checks the six files beside it against their sums and starts copy_inputs.py, which does all reading and writing outside the run folder. After it,
# check_weights.py reads the new runs' weight files in the project space and writes only a table into the run folder.
# It leaves run/DONE or run/STOP; if both are missing after the job's end, the job was cut short. Nothing here starts it again.
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
SRC=/pscratch/sd/j/josephrb
DEST=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/permanent139-newruns-20261227
WEIGHTS=/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226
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
[ "$rc" -eq 0 ] && [[ $last == "DONE files="* ]] || end STOP "job=$SLURM_JOB_ID rc=$rc $last"
# The copy is complete. Now the new runs' weight files, which stay where they are: each is read once and compared with its accepted size and sum.
list=$(awk '$2 == "weights.tsv" {print $1}' "$PW/code/SHA256SUMS")
"$PY" -I -B -S "$PW/code/check_weights.py" "$PW/code/weights.tsv" "$list" "$WEIGHTS" "$PW/run/WEIGHTS-$SLURM_JOB_ID.tsv" > "$PW/run/weights.log" 2> "$PW/run/weights.err"
rc=$?
w=$(tail -n 1 "$PW/run/weights.log")
[ "$rc" -eq 0 ] && [[ $w == "DONE weights="* ]] && end DONE "job=$SLURM_JOB_ID ${last#DONE } ${w#DONE }"
end STOP "job=$SLURM_JOB_ID the copy is complete: ${last#DONE }; the weights: rc=$rc $w"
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
        third = self.src / "a/out/third.json"
        third.write_bytes(b"3\n4")
        nothing("has 3 bytes, not 2")
        third.rename(self.d / "elsewhere")
        nothing("No such file")
        third.symlink_to(self.d / "elsewhere")
        nothing("is not a plain file")
        third.unlink()
        (self.d / "elsewhere").write_bytes(b"3\n")
        (self.d / "elsewhere").rename(third)
        rc, text = self.go()
        self.assertEqual(rc, 0, text)

    def test_a_wrong_sum_at_the_source(self):
        (self.src / "a/out/second.npz").write_bytes(b"TWO" * 5000)
        self.stops(1, "the sha256 read at the source is")
        self.assertEqual(set(self.tree(self.dest)), {"b/z/first.npz", "a/out/second.npz.part-101"})     # no final name for it, no later file
        self.assertEqual(self.tree(self.out), {})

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
cat > check_weights.py <<'END-OF-check_weights.py' || stop "could not write check_weights.py"
#!/usr/bin/env python3
"""Read the listed weight files in the project space and compare each with its accepted size and sha256. Read-only: it writes one table, into the run folder.

    python3 -I -B -S check_weights.py LIST LIST_SHA256 FOLDER TABLE

LIST has path (below FOLDER), bytes ("-" if no size is on record) and sha256. The reading is copy_inputs.py's, from the file beside this one, and never changes an access
time. It looks at every file, also after a bad one. Exit 0: all are right, last line DONE. Exit 1: some aren't, and the table says which. Exit 9: nothing was read."""
import csv
import hashlib
import importlib.util
import os
import re
import sys

spec = importlib.util.spec_from_file_location("copy_inputs", os.path.join(os.path.dirname(os.path.realpath(__file__)), "copy_inputs.py"))
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def main(argv):
    try:
        C.need(len(argv) == 4, "usage: LIST LIST_SHA256 FOLDER TABLE")
        with open(argv[0], "rb") as fh:
            raw = fh.read()
        C.need(hashlib.sha256(raw).hexdigest() == argv[1], "the list does not have the given sha256")
        rows = list(csv.DictReader(raw.decode("ascii").splitlines(), delimiter="\t"))
        C.need(rows and all(re.fullmatch(r"[A-Za-z0-9_.+-]+(/[A-Za-z0-9_.+-]+)+", r["path"]) and ".." not in r["path"].split("/") for r in rows), "the list's paths")
        C.real_folder(argv[2], "the weights' folder")
        with open(argv[3], "x") as table:
            table.write("path\tbytes\tsha256_read\tsha256_accepted\tresult\n")
            bad = size = 0
            for r in rows:
                path, got, n = f"{argv[2]}/{r['path']}", "-", "-"
                try:
                    st = os.lstat(path)
                    C.plain_file(path, st.st_size if r["bytes"] == "-" else int(r["bytes"]), "weights")
                    got, st = C.read_sum(path, os.O_NOATIME)
                    n = st.st_size
                    size += n
                    result = "right" if got == r["sha256"] else "another sha256"
                except (C.Stop, OSError) as e:
                    result = str(e)
                bad += result != "right"
                table.write("\t".join([r["path"], str(n), got, r["sha256"], result]) + "\n")
    except (C.Stop, OSError, ValueError, KeyError) as e:
        print(f"STOP: {e}", flush=True)
        return 9
    print(f"{'STOP' if bad else 'DONE'} weights={len(rows)} weight_bytes={size} wrong={bad}", flush=True)
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
END-OF-check_weights.py
cat > weights.tsv <<'END-OF-weights.tsv' || stop "could not write weights.tsv"
path	bytes	sha256
fv5d-trial-20261227T045455Z/starting-shape/ms139_tune_v1.w.npz	131399672	d2069a3f9d8dfadda815c97e3b415c9e91643aea046037f0cf864d19077b2ae5
fv5d-trial-20261227T045455Z/starting-shape/ms139_tune_v1.push.txt	-	7731542cc389e5d6229760657ac48af79eb751c52f10cee3f75df219ca5a2556
fv5d-trial-20261227T045455Z/starting-shape/ms139_genie_mec.w.npz	131399672	feff7c7126ffe10a93ac2e62dbfe8e135ec7b287ff2d7fe6415e894b30755663
fv5d-trial-20261227T045455Z/starting-shape/ms139_genie_mec.push.txt	-	5ee4cba4e6a5edff2f982ab49f86c4583ef03406fafeac39505d690ae95c3a9e
fv5d-trial-20261227T045455Z/starting-shape/ms139_nuwro.w.npz	131399672	173f6516df9548460f53e11dbca53473365b2cf003de687291c13f62ce1444a5
fv5d-trial-20261227T045455Z/starting-shape/ms139_nuwro.push.txt	-	463d9b477fb0efe87e5abf8c3c2d7fc8c6d5c3da2797a82b2ad1244cb717772b
fv5d-trial-20261227T045455Z/starting-shape/ms139_gibuu.w.npz	131399672	0be6e98c4282e300b04e22b59e4961c74990bd76e4d764e06e279f611f10e059
fv5d-trial-20261227T045455Z/starting-shape/ms139_gibuu.push.txt	-	55127c76c725bf8e31b47c6831e9c845f24f59b6bfd0997e08bf9a2da23e0be3
fv5d-trial-20261227T045455Z/old-weights/S1_Flux_0.w.npz	131399672	fde3adcbb481fa1e3c7a7f0f9d4136234bfc44da67a60f9aec12377f0cb19bd7
fv5d-trial-20261227T045455Z/old-weights/S1_Flux_0.push.txt	-	794eb9b4d610308bd2389133d77246e591e5747d8a25d23b2b64ffad7d467ebe
fv5d-trial-20261227T045455Z/detector/S1_GEANT_Neutron_0.w.npz	131399672	22650e14d7802710c6fc5097610c5eb7e378f6435854311e05c5a5c58f73d5e1
fv5d-trial-20261227T045455Z/detector/S1_GEANT_Neutron_0.push.txt	-	b5896fc5889e896af48da94b5d85cddf9496c0047717b62167c728c34517e14e
fv5d-trial-20261227T045455Z/own-weights/S1_Flux_0.w.npz	131399672	5f84f16db5cf2263a28b264112438ecbac17019bfcec2af2d808adb6db6c3212
fv5d-trial-20261227T045455Z/own-weights/S1_Flux_0.push.txt	-	1814ac986936d11854969b561ec5a6e432cb4f11e77d08a886ca19286db7b43c
fv5d-trial-20261227T045455Z/own-weights/S1_MaRES_0.w.npz	131399672	7cd8ae1beb027e7a9267f270bcd222be7fcdb8b71391737702bbe65a7d738fa0
fv5d-trial-20261227T045455Z/own-weights/S1_MaRES_0.push.txt	-	20139ced784fa9eebc7fb77038b29f5c9c1945bc52644480b700ca13bcfc7f10
fv5d-all-20261227T064404Z/detector/S1_GEANT_Neutron_1.w.npz	131399672	825a734cd0f70a16a8410b505750478fc1716d6719ecbd653f7f09cb88c6f386
fv5d-all-20261227T064404Z/detector/S1_GEANT_Neutron_1.push.txt	-	c426444cd6c4ced1c9e292983d873f45150078d34d36a5218b2ae6ba77fe8829
fv5d-all-20261227T064404Z/detector/S1_GEANT_Pion_0.w.npz	131399672	c543814957c4d5ba45b72bbdc029015478c1a269104c0d42ffe2417ba5d6cb3c
fv5d-all-20261227T064404Z/detector/S1_GEANT_Pion_0.push.txt	-	a65f46179e46809ee4cb0beeb585810171794349b161c74fac52701fc6e931af
fv5d-all-20261227T064404Z/detector/S1_GEANT_Pion_1.w.npz	131399672	bc82421d197c6190df4c7d4078db3ea5ec4dff718f1fa9366a9160916fa1e874
fv5d-all-20261227T064404Z/detector/S1_GEANT_Pion_1.push.txt	-	ae2aef50e3305b3e2c92d11427ed650c5e6be9352f84c728214b53eb934a7003
fv5d-all-20261227T064404Z/detector/S1_GEANT_Proton_0.w.npz	131399672	95bc995b93896ad5f80b6824ceaf91365c25a44b1db52975b5fb068d633a1b5e
fv5d-all-20261227T064404Z/detector/S1_GEANT_Proton_0.push.txt	-	d0ed6acd7b91ffb6047be64c9779bdd0e2fbde2daadc8ddfbe9f1d2b8e5d1b49
fv5d-all-20261227T064404Z/detector/S1_GEANT_Proton_1.w.npz	131399672	890216db79b463f1ed501790edac389d6cf2d7e73030d87a1dd7de63e18db01c
fv5d-all-20261227T064404Z/detector/S1_GEANT_Proton_1.push.txt	-	859ba8fb7e3e1594ea1f672562860701885ade99358095a0c5a22026c1ca5e4f
fv5d-all-20261227T064404Z/detector/S1_MinosEfficiency_0.w.npz	131399672	fa7042d64b1619bbff14f03a8b2fb1d54500da38ec436f5f1a6dae816e764a56
fv5d-all-20261227T064404Z/detector/S1_MinosEfficiency_0.push.txt	-	d186f01c5e35fc5970398aa19029ef894b9135816d2e9391f36f11a90da3582b
fv5d-all-20261227T064404Z/detector/S1_MinosEfficiency_1.w.npz	131399672	73a5493de784fb7f4a6084a315e17d8d94162a12f38c3f819a3c2826084a550b
fv5d-all-20261227T064404Z/detector/S1_MinosEfficiency_1.push.txt	-	baafa3c105d5fd52fab55483303bae4eb457c53e29976b07671493011599b3dd
fv5d-all-20261227T064404Z/own-weights/S1_2p2h_0.w.npz	131399672	ce3c041012ab236ef29897da22014e2e686dd7118c339c80cc3e158296604e54
fv5d-all-20261227T064404Z/own-weights/S1_2p2h_0.push.txt	-	38031966f1326db9822dcb55ad50e905026fb2e6821bfa9f4f16bf89126be4f4
fv5d-all-20261227T064404Z/own-weights/S1_2p2h_1.w.npz	131399672	b82eba8277d11eccf6e01fa712957424d4f809e7403630e43dbedd5d8a0c2f3f
fv5d-all-20261227T064404Z/own-weights/S1_2p2h_1.push.txt	-	80ab0b456f8606734b1575d71af8c82ec9c3a3632c5e44083fbf09a30323f8c0
fv5d-all-20261227T064404Z/own-weights/S1_2p2h_2.w.npz	131399672	b197f8db7bbb391e1f3395371076cf5273d9cbc491868b65ac00f1198014c318
fv5d-all-20261227T064404Z/own-weights/S1_2p2h_2.push.txt	-	f8028d44f845773b91a67a58e131325decfe318ebb9c752b97ff53ed078a4159
fv5d-all-20261227T064404Z/own-weights/S1_AGKYxF1pi_0.w.npz	131399672	4bf9914ae90e0690a34b7d76e0bd913e920342305a45b276ae6279f905353ceb
fv5d-all-20261227T064404Z/own-weights/S1_AGKYxF1pi_0.push.txt	-	ee43ba586481dcd771495c181a58bea41cf5d73238d188c37ee3814003091c91
fv5d-all-20261227T064404Z/own-weights/S1_AGKYxF1pi_1.w.npz	131399672	e29df63b429bc6292c7ba9413f556513e265ab72b8e5904b49f96edfe8932811
fv5d-all-20261227T064404Z/own-weights/S1_AGKYxF1pi_1.push.txt	-	f940fa69673466e512dd29aa680b2c485a64c91e5a232fc418d2065bb880916f
fv5d-all-20261227T064404Z/own-weights/S1_AhtBY_0.w.npz	131399672	f5fd35079503bb26bccba4ee1bd837e0a78ec1fa8e9003d3f76c92aed8af8432
fv5d-all-20261227T064404Z/own-weights/S1_AhtBY_0.push.txt	-	e76993f7cd2d6f655fc7c7e5fcc8c481658870d1f85a2f2b15a6fa6edd6187b8
fv5d-all-20261227T064404Z/own-weights/S1_AhtBY_1.w.npz	131399672	1fd5eeaf9685b2ed8d14a6f787343956a309a14b37849a2a199549e45403a220
fv5d-all-20261227T064404Z/own-weights/S1_AhtBY_1.push.txt	-	6c669e65bb78aecb701e9973436976ab9d2c9c93f0c7cb8733c2e68d4c43f306
fv5d-all-20261227T064404Z/own-weights/S1_BhtBY_0.w.npz	131399672	4f40f5dab4a6c2537f8d8351619ffa6e2b2e568883d04f065effb459ea5d19fb
fv5d-all-20261227T064404Z/own-weights/S1_BhtBY_0.push.txt	-	da246b0775ebb645a837b30362f31986a33f1c5058e56b945690d4eff6723fcb
fv5d-all-20261227T064404Z/own-weights/S1_BhtBY_1.w.npz	131399672	fa1e02b1be8f095b8d42d5a4c16bce10b2523832d82e7c8d7bfbd84d66af1a59
fv5d-all-20261227T064404Z/own-weights/S1_BhtBY_1.push.txt	-	6697b4887035644dc58d715d91cffb200ab6200fc7e2ae3bee02c678a35896eb
fv5d-all-20261227T064404Z/own-weights/S1_CCQEPauliSupViaKF_0.w.npz	131399672	f9b4f9b7912669cb592e8527e7e99134b9c4be509e699587103853febd98d96f
fv5d-all-20261227T064404Z/own-weights/S1_CCQEPauliSupViaKF_0.push.txt	-	f506bb9f1ebb686452c2fbff32efa455319594b5695a8e2c2ead0269886b4671
fv5d-all-20261227T064404Z/own-weights/S1_CCQEPauliSupViaKF_1.w.npz	131399672	83d965f5b2d3e70317303f8b62bc3be6794c4b8250e4fc15a7a48cb6af03bfec
fv5d-all-20261227T064404Z/own-weights/S1_CCQEPauliSupViaKF_1.push.txt	-	9b864b1851e7eb7e7c4f4b0a6f361dab1b8403ae75ad5409c3ab47c8eeb8767b
fv5d-all-20261227T064404Z/own-weights/S1_CV1uBY_0.w.npz	131399672	2d383114460641a182e88256f3f5c6c9328b8b618dec109b4db9cb649a0d1a84
fv5d-all-20261227T064404Z/own-weights/S1_CV1uBY_0.push.txt	-	eee330f4ca0ebbabaf8ed60319bb6073a18b5edb581e812ec3ad2f82e43da668
fv5d-all-20261227T064404Z/own-weights/S1_CV1uBY_1.w.npz	131399672	e15c8de9ca334d220f545e176dfce33f306296edb1febe3c978ffea48d519065
fv5d-all-20261227T064404Z/own-weights/S1_CV1uBY_1.push.txt	-	d8469b4748c7d4206d56b526601d939df27922ed212215ec5392786e840e5686
fv5d-all-20261227T064404Z/own-weights/S1_CV2uBY_0.w.npz	131399672	ff20e3447bfb9f7168eaf57c013ccb2c93784bd86b8d6cde43ddf046a238d49d
fv5d-all-20261227T064404Z/own-weights/S1_CV2uBY_0.push.txt	-	120ce8409546c31054cdd362a0407347deda34ca16ac81a4057242aa66690d28
fv5d-all-20261227T064404Z/own-weights/S1_CV2uBY_1.w.npz	131399672	740a21d167996b4fb885001be13a7b93f762c212f00a36af46d57f573d6e784e
fv5d-all-20261227T064404Z/own-weights/S1_CV2uBY_1.push.txt	-	38ae793738d32e4feb648ac4a8832d8151eb3530b5a9ab9accf1cd250780876e
fv5d-all-20261227T064404Z/own-weights/S1_EtaNCEL_0.w.npz	131399672	13f8b259f7b5da1967fa6f68b1a889ba9f30f3fdb21e7b74706963a131e1face
fv5d-all-20261227T064404Z/own-weights/S1_EtaNCEL_0.push.txt	-	222edb209e788d788a0c1702babd765fac28582ccab4e73422668e8ebddf9ba0
fv5d-all-20261227T064404Z/own-weights/S1_EtaNCEL_1.w.npz	131399672	df0f4ce0445c4115e03dba9d09b21f5dcfa1b2af164e7fa70256a4bbe42890ef
fv5d-all-20261227T064404Z/own-weights/S1_EtaNCEL_1.push.txt	-	f12b06d75a16de526f2a8510f0b0653dfd6c6392b1a469fd587c126cc9fef2f9
fv5d-all-20261227T064404Z/own-weights/S1_Flux_1.w.npz	131399672	d622bbc8abbde97e849427f6612785ffc9bea2b7c8980064e8d0f6fc5b2ee4f6
fv5d-all-20261227T064404Z/own-weights/S1_Flux_1.push.txt	-	fa64f2f19f3323c9ed7d48714825357c1614a23eb946762ac0a98c2c53062e79
fv5d-all-20261227T064404Z/own-weights/S1_Flux_10.w.npz	131399672	c080032860e13d8f4e21bdbb184a115c1816b56ee1689546ce592380b642521d
fv5d-all-20261227T064404Z/own-weights/S1_Flux_10.push.txt	-	c19b5081fcd647245f3ad6297a6083205fbbd1e824f1931edb1af0e2a8710d7e
fv5d-all-20261227T064404Z/own-weights/S1_Flux_11.w.npz	131399672	342797425002c6d1150d48275fcaf9c86e256747955d96d24c502c0d0b4bb726
fv5d-all-20261227T064404Z/own-weights/S1_Flux_11.push.txt	-	8818df304e5127fb180e801973137bc4f758abbedcdae11ee976d060fbd44da1
fv5d-all-20261227T064404Z/own-weights/S1_Flux_12.w.npz	131399672	b031ca0d8ebc13e421ca18539ca998b1727790306fd7336b6644fb4fc70123c9
fv5d-all-20261227T064404Z/own-weights/S1_Flux_12.push.txt	-	59a08d2dfeb5efc1617b5934a6cdeacfe8e341b8222e845b267cac8e55fc1ffd
fv5d-all-20261227T064404Z/own-weights/S1_Flux_13.w.npz	131399672	1634f34a70a36c24889e81bbeeb502a3f9aef5c9eb5f4d4f2b9fb60d5ba82119
fv5d-all-20261227T064404Z/own-weights/S1_Flux_13.push.txt	-	d0d2192ecdb05b68832fde2689e6d001072eac89ac72f60cca95759a07f337ed
fv5d-all-20261227T064404Z/own-weights/S1_Flux_14.w.npz	131399672	51d13f5ff39f6611e764e50e4b8ce5c76bbafc91628545543637f26b6abb335a
fv5d-all-20261227T064404Z/own-weights/S1_Flux_14.push.txt	-	b634175389e57aee41ddd61bca8f7ed356cf9df05325bca692f2a9c54c0f976c
fv5d-all-20261227T064404Z/own-weights/S1_Flux_15.w.npz	131399672	edd0ca9e5c4d66b5269f210333e7f37728ebba93fbb8cb2ba6a0cf63fcedfbd6
fv5d-all-20261227T064404Z/own-weights/S1_Flux_15.push.txt	-	0a57b393695d6b85147000af4f9df7b8096a6c0aefa14a30d3e7af259c7241c1
fv5d-all-20261227T064404Z/own-weights/S1_Flux_16.w.npz	131399672	b5332822988487759920a11611481d1e9eb3263c270aa877e7f1ceb5c2abbd72
fv5d-all-20261227T064404Z/own-weights/S1_Flux_16.push.txt	-	17d99d22faf83136039976cd67a282c60705c83a74541be211ef09f8060193c0
fv5d-all-20261227T064404Z/own-weights/S1_Flux_17.w.npz	131399672	9567c2d3772df205723eafdda9923a45b7b12934f85683ab4098664aef7868f3
fv5d-all-20261227T064404Z/own-weights/S1_Flux_17.push.txt	-	8aa265165b0b08752de2f58f3397d9798a501955b7023b369618d564847ebfe7
fv5d-all-20261227T064404Z/own-weights/S1_Flux_18.w.npz	131399672	4cd978696c89f2a8b21574bdf0c6c016fd7d400fceb8b9ce59987494ba620ae8
fv5d-all-20261227T064404Z/own-weights/S1_Flux_18.push.txt	-	8808190490e908fe727a5652f90c14070da00ec679c52e40482420fd6bb67507
fv5d-all-20261227T064404Z/own-weights/S1_Flux_19.w.npz	131399672	d24c0f901c052d266a03bcf60b67311d6896f2e6d948bfac8dcea4f135597bd0
fv5d-all-20261227T064404Z/own-weights/S1_Flux_19.push.txt	-	2e79a53d92dc8ade17c99c4d0fbc864b895a0ea0d190293b9caf8edca2d0bf5c
fv5d-all-20261227T064404Z/own-weights/S1_Flux_2.w.npz	131399672	dc68e3d5318b5f7eaf7f254c7683b32cd394e01b15dfaf42cb4d29fd8237e6db
fv5d-all-20261227T064404Z/own-weights/S1_Flux_2.push.txt	-	dc1d21c4e4c5a264b1914ca8954723414e9fc7a43dd6c0f4ddc7c77a8d77959e
fv5d-all-20261227T064404Z/own-weights/S1_Flux_20.w.npz	131399672	8d994ec9d796784f8887a52086951d1b17bbe5e1f0c762e6a159b19f7890c402
fv5d-all-20261227T064404Z/own-weights/S1_Flux_20.push.txt	-	ce5f1cc93b53f2fc8be0135b121ee4d359b4f5248781b00b52ccff14c8eed028
fv5d-all-20261227T064404Z/own-weights/S1_Flux_21.w.npz	131399672	9394ef24e8eed3c6f098195d0bc80dc3e049855384bd5911a83c2136856860e1
fv5d-all-20261227T064404Z/own-weights/S1_Flux_21.push.txt	-	694a9046c79f75fa1f6234ff1614c84f20837283dbcbe1b3145518c70231c1e8
fv5d-all-20261227T064404Z/own-weights/S1_Flux_22.w.npz	131399672	58f5569ddbce3149124e4de8ff9c513817ce7351a0520915c2ec065449ea27e6
fv5d-all-20261227T064404Z/own-weights/S1_Flux_22.push.txt	-	63305d4adc94ca92c590de74bd77f6f31421f3a7d5d62f4c7c3b48518a8ba487
fv5d-all-20261227T064404Z/own-weights/S1_Flux_23.w.npz	131399672	d30a30131df6ab807e37c143c90ac84811418ec8f049e59ec3331395dcf9c29c
fv5d-all-20261227T064404Z/own-weights/S1_Flux_23.push.txt	-	bfc5aaf287d3b790ab6e00a40aa493524484a70d51f45a1ab08f931fe4d3d5b6
fv5d-all-20261227T064404Z/own-weights/S1_Flux_24.w.npz	131399672	bff0501888d6e9ca97e496dfe8b711491e580481a4feae1dfc8eee6eac2ddb29
fv5d-all-20261227T064404Z/own-weights/S1_Flux_24.push.txt	-	8dd86845aefe04bc4870f85020cbf0286e122fec57493a2facb6cadf36d62251
fv5d-all-20261227T064404Z/own-weights/S1_Flux_25.w.npz	131399672	44977593f2f5a8d8b4c49e399bebef5151368b4cf7bb4e42b44b1e47a1e1c6a0
fv5d-all-20261227T064404Z/own-weights/S1_Flux_25.push.txt	-	c0ff107a8263b03cb8290be79e25a6239092a97612069dcbab9973e9e44d2591
fv5d-all-20261227T064404Z/own-weights/S1_Flux_26.w.npz	131399672	0a865385e1fa53bc3f1b0d163961bed694359fd1de8603a62c9515b0adb788ef
fv5d-all-20261227T064404Z/own-weights/S1_Flux_26.push.txt	-	0ede509bbdf6715c66f95995c2214f3db778b1c553e50d19699ed39ae6e20181
fv5d-all-20261227T064404Z/own-weights/S1_Flux_27.w.npz	131399672	bc7ce23c3b0b0e2e030a41ab7a9e8b5612ff9ba9e6722951007dd439ed9c37c3
fv5d-all-20261227T064404Z/own-weights/S1_Flux_27.push.txt	-	01e84d9a484b62f7aa38c5edebc03c7b51aa608fe69da8cc3ff0101eb3f617d4
fv5d-all-20261227T064404Z/own-weights/S1_Flux_28.w.npz	131399672	ac0f84b9b189bbc1f534561fe59decb8a669cd623261fe682a491414533cc85f
fv5d-all-20261227T064404Z/own-weights/S1_Flux_28.push.txt	-	72b0a9646474e5217cea442ceeb9f6a2f184b1ad1e78e868ad0e38e57f813a9d
fv5d-all-20261227T064404Z/own-weights/S1_Flux_29.w.npz	131399672	1443268495d30f1184da91dc12628be81c1f6bae041ff454fd758e778339fe24
fv5d-all-20261227T064404Z/own-weights/S1_Flux_29.push.txt	-	2426fa79b41cbaf2e5b177f49d3f020e22516a2ab1f38e4b0d4e96abb43851ca
fv5d-all-20261227T064404Z/own-weights/S1_Flux_3.w.npz	131399672	617075b54b4afeec131dee55a2eb920d0f507b78267844f27d8c1147ef16bbe8
fv5d-all-20261227T064404Z/own-weights/S1_Flux_3.push.txt	-	933fe4474b911d34577604f18490435934b99f231eb70eddac5ca5459f116acf
fv5d-all-20261227T064404Z/own-weights/S1_Flux_30.w.npz	131399672	ee99971899996ae4f6f1dc71c6c0b87ab5c2448b5b5bf7b40cbc199c48abb7cd
fv5d-all-20261227T064404Z/own-weights/S1_Flux_30.push.txt	-	2e72801774a66bda7e723f3f9753adb49131c65bbfa2b0f492c8d240a6b49b55
fv5d-all-20261227T064404Z/own-weights/S1_Flux_31.w.npz	131399672	97da7ba015174326476b110f9255a3b95fae2377227408d00e6445b6532774d3
fv5d-all-20261227T064404Z/own-weights/S1_Flux_31.push.txt	-	beca2b715e49082ecd874782006787a451a00deb5082c396e35cbf7d8378a998
fv5d-all-20261227T064404Z/own-weights/S1_Flux_32.w.npz	131399672	db61d0f7c4ddb22b4209f50e56f8bd4196cf2373a9d83db5482b83c32cd06de8
fv5d-all-20261227T064404Z/own-weights/S1_Flux_32.push.txt	-	bd93a8c5b216de5c1371ede589ae9de252888eca064f42a1c3d87eacf146cb5a
fv5d-all-20261227T064404Z/own-weights/S1_Flux_33.w.npz	131399672	5cc543e2edf754ce99e2d7e77c5c58de48389a31969b47c485c31a2dbf5a5e3a
fv5d-all-20261227T064404Z/own-weights/S1_Flux_33.push.txt	-	46f356569231cfa9078f05e3292fd40f91b12f4ba5ca0a0f2ff4d2d6ec442e83
fv5d-all-20261227T064404Z/own-weights/S1_Flux_34.w.npz	131399672	ac5f85403b6197c231948348fcdebc95da6aec35e5f0e8b92cd221111724f8dc
fv5d-all-20261227T064404Z/own-weights/S1_Flux_34.push.txt	-	6f373543ba6127596fa77eca593866b535597aa2768bf63121facf6e4ea2f425
fv5d-all-20261227T064404Z/own-weights/S1_Flux_35.w.npz	131399672	d43506485cd56eff62b2826e7fbd01a0bf0024f6167c88ae77e893cb495087c6
fv5d-all-20261227T064404Z/own-weights/S1_Flux_35.push.txt	-	040a4db14281ea8c8014c99e1355400d90298651befd1cb0e51c824666a77332
fv5d-all-20261227T064404Z/own-weights/S1_Flux_36.w.npz	131399672	a451c3919eb1205a5beab114634bdc44fd93592107814a79cc8c522508395989
fv5d-all-20261227T064404Z/own-weights/S1_Flux_36.push.txt	-	462d88b3c8a69273896d5c78b435860d905c75946145bb2f89f918772fafbf7e
fv5d-all-20261227T064404Z/own-weights/S1_Flux_37.w.npz	131399672	893526d3fdb4ff3b8e726d0d7263080daafd12c99d94967a5350aba993ca6b13
fv5d-all-20261227T064404Z/own-weights/S1_Flux_37.push.txt	-	c3b817738eb3af3d338844837988b5e954dd589fcc4e33c5465b14bb8e6ab3f2
fv5d-all-20261227T064404Z/own-weights/S1_Flux_38.w.npz	131399672	7bba6847c8c63e0075650d757d62b52158a90dd9eaff0288e8d4c9382bb3c058
fv5d-all-20261227T064404Z/own-weights/S1_Flux_38.push.txt	-	d92b3d5cdee904afaad950bf6f43f6cf93b858eb3c4df2e52ddd61577febb57f
fv5d-all-20261227T064404Z/own-weights/S1_Flux_39.w.npz	131399672	ce1ef421e5e11ea84e6a4d6d6ce491f5287c46998fdf4d31368f37ed45a0e2c5
fv5d-all-20261227T064404Z/own-weights/S1_Flux_39.push.txt	-	a55192a039e0b8f8ddf3104dfd764321ea81aa688fc0c9788b45b7b74b121495
fv5d-all-20261227T064404Z/own-weights/S1_Flux_4.w.npz	131399672	8ea740db1db2eeed60ac4b32390964478ca51b426baeffa856623322e17d3b11
fv5d-all-20261227T064404Z/own-weights/S1_Flux_4.push.txt	-	2dbf3da5ee38b88754ce1766eaf9fdd649fdccc1b0c93530eafe1398aaef5f49
fv5d-all-20261227T064404Z/own-weights/S1_Flux_40.w.npz	131399672	4b5df64c420e1b32babb4886eba8c54a2bfa96d582026758a71495911e6153a5
fv5d-all-20261227T064404Z/own-weights/S1_Flux_40.push.txt	-	0cb030047826aacffd99216ceb95de7109a0329fbe7c7d7d3245b079c12b23eb
fv5d-all-20261227T064404Z/own-weights/S1_Flux_41.w.npz	131399672	83dbc37033edaebe429e01701a8f204ac715c1b4fd20d0a3b4073f706635e80e
fv5d-all-20261227T064404Z/own-weights/S1_Flux_41.push.txt	-	720a24d010e89360729088359bd715b37a19effa86668c7d7c85bb01d1b06cb2
fv5d-all-20261227T064404Z/own-weights/S1_Flux_42.w.npz	131399672	f072165e08367b4573b62f38f43f611aed3cbdc4c19931bc3712ba2d572f165a
fv5d-all-20261227T064404Z/own-weights/S1_Flux_42.push.txt	-	d889f5bcd197f2391de8cf49d92a133cab836f075e2e17ea357c66f36f20e490
fv5d-all-20261227T064404Z/own-weights/S1_Flux_43.w.npz	131399672	7a05ceda7274e0bb7cf2800ffbb485cf416543ce5299ff09a34908a80ca3000c
fv5d-all-20261227T064404Z/own-weights/S1_Flux_43.push.txt	-	0b046ad6c98426069bb4fc575b0d0a391e5f7eef9aaa2adde4dbebf6934e7ee4
fv5d-all-20261227T064404Z/own-weights/S1_Flux_44.w.npz	131399672	7e6dd2bc7ac4c97b8ace5cc1d39ca80c9b1559f910159e710dd4d46e4a0746e4
fv5d-all-20261227T064404Z/own-weights/S1_Flux_44.push.txt	-	f115be59829a2b5da1b5be0c41e2bcefcafb42b3b50fcc11d367a4f7eb37859d
fv5d-all-20261227T064404Z/own-weights/S1_Flux_45.w.npz	131399672	b3908f33cf902f5820c7605394c9b84c02c8878fd563ba6ec2a555fd0474b44f
fv5d-all-20261227T064404Z/own-weights/S1_Flux_45.push.txt	-	7537e7ffde72fbd9bc5be45692289f680998c0befe9dd24428da761883891e24
fv5d-all-20261227T064404Z/own-weights/S1_Flux_46.w.npz	131399672	01265af2b5d32c0efe79f201ae505b56c2aa0b132dc077f31eda729eb2601ce9
fv5d-all-20261227T064404Z/own-weights/S1_Flux_46.push.txt	-	d1ea4ac76588efe3832faee44fbf8bf67afb2e8696c11451a356632b92718098
fv5d-all-20261227T064404Z/own-weights/S1_Flux_47.w.npz	131399672	c9701d5a8d2f3a627faa7259c5722475a0f54a5e14acf84b8d625e0d82005241
fv5d-all-20261227T064404Z/own-weights/S1_Flux_47.push.txt	-	c440942c5e4d3931a75bbc249bddb88bf87c96eddef4f8c538181ea59d84b6a5
fv5d-all-20261227T064404Z/own-weights/S1_Flux_48.w.npz	131399672	e264f6394ce8b7fd905c0654bace92b8238a18dfe80865806594e6d5b2b5073c
fv5d-all-20261227T064404Z/own-weights/S1_Flux_48.push.txt	-	7376b08e786aafbb0dafc63c7d69e260fe76f624ebe70b8b7b6f4736917e63f8
fv5d-all-20261227T064404Z/own-weights/S1_Flux_49.w.npz	131399672	51da5565a61db2dbf050494a833c64ecd2243405c4b7ab574a617b9865e845c5
fv5d-all-20261227T064404Z/own-weights/S1_Flux_49.push.txt	-	3bada3743ee6e300f2ee8d423f474af8eb733fa35248a17cc45f9807ec080434
fv5d-all-20261227T064404Z/own-weights/S1_Flux_5.w.npz	131399672	9b8aadcd879098c1c542c4866b028cb79a99d5916221b67306813b62031b3ca6
fv5d-all-20261227T064404Z/own-weights/S1_Flux_5.push.txt	-	cea0e156465eda37ca6739bb8a25a2ae2e41e106fc03dded85dd9e68e5606f1a
fv5d-all-20261227T064404Z/own-weights/S1_Flux_50.w.npz	131399672	cc94e588f744360a3f6b800532d5bbd6f53f1e7f0aca2d4575167b6d7b43291a
fv5d-all-20261227T064404Z/own-weights/S1_Flux_50.push.txt	-	702290d9ca91d3dd1d166267e5107b0091bffd1b91224814abb4d310779b7900
fv5d-all-20261227T064404Z/own-weights/S1_Flux_51.w.npz	131399672	d66da9759bd72927c1ba6073985a0800783aa3b07f7c4c3fa79f22c81b542ce8
fv5d-all-20261227T064404Z/own-weights/S1_Flux_51.push.txt	-	745a1c04fd0c9bf09f243a73bc3dfc95878e5374aa23b9e35bca98b803c5267d
fv5d-all-20261227T064404Z/own-weights/S1_Flux_52.w.npz	131399672	ac6f48fb3c20930984be4f133c6b8bae8c65153341657c02ad61a6f778339e2b
fv5d-all-20261227T064404Z/own-weights/S1_Flux_52.push.txt	-	01c2c95fcc4fd2016a59bd7e318527e0fd2eb196e3cc9d57d028043539146ec2
fv5d-all-20261227T064404Z/own-weights/S1_Flux_53.w.npz	131399672	bfc1e4be1ba263d80a96b7b101ca5d957a268bca7090e9fa4bbcaebd281640b6
fv5d-all-20261227T064404Z/own-weights/S1_Flux_53.push.txt	-	69a25936f9cbf4350c96d86fe4765a6df92e13a79dbad421914ddb49e85d6be5
fv5d-all-20261227T064404Z/own-weights/S1_Flux_54.w.npz	131399672	92b9ead14e6233a89d945ebbec6d8fc37aec40e34e3bd649fe7978c3e29a3a13
fv5d-all-20261227T064404Z/own-weights/S1_Flux_54.push.txt	-	6f8c86adba76b0dc183145126eba1dece5885b79fbcaa7cbc0e4935c0315caf5
fv5d-all-20261227T064404Z/own-weights/S1_Flux_55.w.npz	131399672	29731dcfd9e301f78d5b45944cf54b82d35db4fbc5bce1171f46311b3f9eb849
fv5d-all-20261227T064404Z/own-weights/S1_Flux_55.push.txt	-	793b002156bfb698b677d519f0be4c03037086df72ec1f2a47ad3741076a9c19
fv5d-all-20261227T064404Z/own-weights/S1_Flux_56.w.npz	131399672	e1b65c32994517b3ad7cc63812816e5d703936407410e5afcb56229101bc4377
fv5d-all-20261227T064404Z/own-weights/S1_Flux_56.push.txt	-	70c61b6d1ce7cecd85cd6da6f70e7aea0baa5ed1014a088449b7b76e7723fb4a
fv5d-all-20261227T064404Z/own-weights/S1_Flux_57.w.npz	131399672	0dd0a5f0537317ec71792b4c2e70d2f7c685435dcee2248a1814dc695f1ae9d8
fv5d-all-20261227T064404Z/own-weights/S1_Flux_57.push.txt	-	18e3aeb20d6d46e8b3a91d317a8ecf6b67070fa58656d92bec5889df293fa9c1
fv5d-all-20261227T064404Z/own-weights/S1_Flux_58.w.npz	131399672	48ffc27417e2e5d6de7653fb289a6b6b2a8a9f100f321761f5bd53f43e2cdd0c
fv5d-all-20261227T064404Z/own-weights/S1_Flux_58.push.txt	-	9e25949703d77287a3f69dee9fe0c12b517ba2de648dc0b4c05029f8c65c7cf4
fv5d-all-20261227T064404Z/own-weights/S1_Flux_59.w.npz	131399672	4cebcd0a692f12fd44796424bf5fa79c4fc164bd99392aaf52837a9aeae13e8f
fv5d-all-20261227T064404Z/own-weights/S1_Flux_59.push.txt	-	94932450f29c9c11d158ca2f2d7754c7dcd857ac0934c597317692a980f1b480
fv5d-all-20261227T064404Z/own-weights/S1_Flux_6.w.npz	131399672	d10e42bad094d6bac98de917f84c6dab4ed8341bc5088cc2ee2cf0fd19e1f932
fv5d-all-20261227T064404Z/own-weights/S1_Flux_6.push.txt	-	fd942974b21a22d6442c26e4ed56febcc76b4528badd8bc23b9d42f1042bf1c5
fv5d-all-20261227T064404Z/own-weights/S1_Flux_60.w.npz	131399672	a51ea0bf9b3fe664f5c35013da22d85f38628ceea2a50460742a68c51eaa7829
fv5d-all-20261227T064404Z/own-weights/S1_Flux_60.push.txt	-	def3edc0e00c399b085b4b31007161a5d75878b8d04ed788826c34d72b6e422f
fv5d-all-20261227T064404Z/own-weights/S1_Flux_61.w.npz	131399672	4f7ba7a55b6eff8261d332259247b456b6f53d6d3f6d1bffa6d39230fbe81276
fv5d-all-20261227T064404Z/own-weights/S1_Flux_61.push.txt	-	b1e64e949f5798b4400681d3b71277c36a501fc80fc1cb6f3e8cee676f70a634
fv5d-all-20261227T064404Z/own-weights/S1_Flux_62.w.npz	131399672	0269c8296ed59cc1957f9c2681be58f769f3e0e201b3fbd7b30b602238f7c767
fv5d-all-20261227T064404Z/own-weights/S1_Flux_62.push.txt	-	276245ea4aa567498e0bdbeb8c88778b33229887e53f24f7b1d951fea44313ab
fv5d-all-20261227T064404Z/own-weights/S1_Flux_63.w.npz	131399672	763396392236dd2ef91d4f4229ce15aa66a49a62c7838336717865a3f26ab60d
fv5d-all-20261227T064404Z/own-weights/S1_Flux_63.push.txt	-	e93959fa589513f4c1a257856dc129bf5ebd04586e1f0419249c1d2f76aa6ec5
fv5d-all-20261227T064404Z/own-weights/S1_Flux_64.w.npz	131399672	165cddd649969cfa2f59f5cf3877369a542dfed0940bb6a6550dd1f3aac6f995
fv5d-all-20261227T064404Z/own-weights/S1_Flux_64.push.txt	-	46ecd550c10607ff30e87fe08a6b0303c082c6ee8f67fd3b6a65ddfef253a166
fv5d-all-20261227T064404Z/own-weights/S1_Flux_65.w.npz	131399672	2a1245b544db001eaa8852097f087e15fe938e842189b41150ec19c18feb9aed
fv5d-all-20261227T064404Z/own-weights/S1_Flux_65.push.txt	-	8181793141cb5baca13c36a338fba0a8fbb959175a506d4713438099adecd401
fv5d-all-20261227T064404Z/own-weights/S1_Flux_66.w.npz	131399672	dee97761ac2f0d8720db8d65ca14d45e348b5ca4a414a03f5f567abc419b5e74
fv5d-all-20261227T064404Z/own-weights/S1_Flux_66.push.txt	-	65224eace4ec623fa98d2a95463e1a651c81bd7d069032cc8cb94cf49dc5d7b0
fv5d-all-20261227T064404Z/own-weights/S1_Flux_67.w.npz	131399672	7e40da9b8d58abf3333247874e592db856ed9aa7e163f6b2c05e8733a7595d8a
fv5d-all-20261227T064404Z/own-weights/S1_Flux_67.push.txt	-	6c24c440c4e28df051d65d0c5da33421e5d2fe75d5f61b3d81ce3000d262cf98
fv5d-all-20261227T064404Z/own-weights/S1_Flux_68.w.npz	131399672	3b34726532e52f38b689d654d8dbfdd451e4b744b60d95583fd5fee69942c059
fv5d-all-20261227T064404Z/own-weights/S1_Flux_68.push.txt	-	9d3aa82fde2b2232dea54729d11661ae8fb7ce514d0cd018935a7ebc888514e3
fv5d-all-20261227T064404Z/own-weights/S1_Flux_69.w.npz	131399672	75df25b8f7ce9b4846fc75e8710d32725f3d2d05422d9b318bd1988df71eea35
fv5d-all-20261227T064404Z/own-weights/S1_Flux_69.push.txt	-	e96cb992d99a8fff1175727eed4101d36cc30ff18a51457c6b900e683a828e34
fv5d-all-20261227T064404Z/own-weights/S1_Flux_7.w.npz	131399672	ab7f4b0a8f892d802ebd8311c83cccdf1128853839b70279e1ae0c1e49e323b8
fv5d-all-20261227T064404Z/own-weights/S1_Flux_7.push.txt	-	ca6a9bd09d913f9fd60cf86aa3647c1ece152abde2faa4fea4f99b7d1a132acd
fv5d-all-20261227T064404Z/own-weights/S1_Flux_70.w.npz	131399672	9f6489b5a7061b01650e8b7e9811fc9c3eb202d29fafc98c519267e163b811b6
fv5d-all-20261227T064404Z/own-weights/S1_Flux_70.push.txt	-	e8223f9a0506199cb78c2422a5fdcfd57174341b0716a7ac64945d616940a859
fv5d-all-20261227T064404Z/own-weights/S1_Flux_71.w.npz	131399672	6dcaf7e16e8248f3f42c7ddb5789e6caf9f78b5fed9f04fdabc23ac60973d174
fv5d-all-20261227T064404Z/own-weights/S1_Flux_71.push.txt	-	f7ddd5c42013bd2bae1ef57046a5fca3326c1e5410f57754af215913aaed2927
fv5d-all-20261227T064404Z/own-weights/S1_Flux_72.w.npz	131399672	70a5089b1518fe42cce489f89dea184272f25f5c80673fefacfcb5749de637b2
fv5d-all-20261227T064404Z/own-weights/S1_Flux_72.push.txt	-	09d9fada264f93486e0f96231724f8200f5928ebe8ecb14785c74fa053990884
fv5d-all-20261227T064404Z/own-weights/S1_Flux_73.w.npz	131399672	abcc972610c0a6940f7d434baec12d4db50610bcfeed0dd80a47e7117093a459
fv5d-all-20261227T064404Z/own-weights/S1_Flux_73.push.txt	-	cb4d61feb78a0b84c8a0f23c8bc4920df8db0561812602d933cd2671d7d806f5
fv5d-all-20261227T064404Z/own-weights/S1_Flux_74.w.npz	131399672	9dcf6f59606e02f38f8fd6e5b82544c9b6b15b22c8ce9b464a84fdc15b3638ae
fv5d-all-20261227T064404Z/own-weights/S1_Flux_74.push.txt	-	5f434891b34b30c9ddd7821c3e2638ad98fea19b5f902c489e69a5d3a7893f82
fv5d-all-20261227T064404Z/own-weights/S1_Flux_75.w.npz	131399672	6faf68e501eaef10f30749ee35ca50cfaf689bd8d43030dc4ceac50973fa6ba0
fv5d-all-20261227T064404Z/own-weights/S1_Flux_75.push.txt	-	ad9fe7569d99e9095d5759edd5e744fb93467a0b2f8d9415e2092fcbc92bb418
fv5d-all-20261227T064404Z/own-weights/S1_Flux_76.w.npz	131399672	8f023136f4d796f8c379d2bb6161c3ce2ebfbeb9fb1669bac2cfe775daf18975
fv5d-all-20261227T064404Z/own-weights/S1_Flux_76.push.txt	-	5e17b0d7b1a33cc72515f68a67ec96effaa4d41ac8d424c29bf345e42b8fe6cb
fv5d-all-20261227T064404Z/own-weights/S1_Flux_77.w.npz	131399672	f3d83a653918b34340c2866044094bb8120d9ce17f65192fd519bcad8742dbf0
fv5d-all-20261227T064404Z/own-weights/S1_Flux_77.push.txt	-	2198adc20cec583e1804eeb67ef79fe14a31c0e9176a5aecc28170883e3849aa
fv5d-all-20261227T064404Z/own-weights/S1_Flux_78.w.npz	131399672	8f9845b95ece333db7b2f94484a2dfe7adfa82354ec9498f7f34d06017a5712d
fv5d-all-20261227T064404Z/own-weights/S1_Flux_78.push.txt	-	f4d0c20a55bff1dead52dd2e66ba845a34f02480e0ed3c6805ade98529ba7e2b
fv5d-all-20261227T064404Z/own-weights/S1_Flux_79.w.npz	131399672	099ed91a1955b3fac7d5d929067b2e66049f92d7487242f26ce4ae0756420cab
fv5d-all-20261227T064404Z/own-weights/S1_Flux_79.push.txt	-	14d155a143031d13060958e8fb83d27a61a23e2f5d3dddbab1a3431c5c086156
fv5d-all-20261227T064404Z/own-weights/S1_Flux_8.w.npz	131399672	592fb9c343c1981a6e27a23ec13844f6bf71754fd69ee89598fc24204f93f270
fv5d-all-20261227T064404Z/own-weights/S1_Flux_8.push.txt	-	c1f9cb490c2ad7bc3d9e92424962729ca62ab2690beffb6beffbb73ebf40ed55
fv5d-all-20261227T064404Z/own-weights/S1_Flux_80.w.npz	131399672	4fc552e94c8e217ab5cddefdc6d80ecc4cb279b044dc6f48cf69b6d15070b69e
fv5d-all-20261227T064404Z/own-weights/S1_Flux_80.push.txt	-	a96806c2c7a254ac8f0bfc0d236ad00590b294fb28f2cd8838f1e1c0d2cc66af
fv5d-all-20261227T064404Z/own-weights/S1_Flux_81.w.npz	131399672	7259ac27d5f40f8ef2217cb6c1700027dd794a24f77b0e7df5a76c622af2c552
fv5d-all-20261227T064404Z/own-weights/S1_Flux_81.push.txt	-	867b6a040fef807225bbbe40ba08282fad0a7f150df3db0a827ceab2236897a9
fv5d-all-20261227T064404Z/own-weights/S1_Flux_82.w.npz	131399672	9c2629aacbf37e4aa99452a0d3ed25228b1e1c9d7973f183533eacf51549270a
fv5d-all-20261227T064404Z/own-weights/S1_Flux_82.push.txt	-	4800e4b0cbdc650e5c4a3bfdf47cdd76f4f60571cd517b8573a3a4a43b278b7b
fv5d-all-20261227T064404Z/own-weights/S1_Flux_83.w.npz	131399672	5d16aee4b0ab4f1ce1ada0fde12c4c055334dfe6bf769af08c6585da430f0382
fv5d-all-20261227T064404Z/own-weights/S1_Flux_83.push.txt	-	cc4df89dc8e21b68079f61dfbf5e5f1da8b3c1edc0246b8c68f1822a2b17da99
fv5d-all-20261227T064404Z/own-weights/S1_Flux_84.w.npz	131399672	e9f2a4ec2991343c3db52915df95c940da8c024b4c4b39c57f583ee525889d22
fv5d-all-20261227T064404Z/own-weights/S1_Flux_84.push.txt	-	f65d7902277dfe407a3dd04a74d822f6f6bc9b1e7f9fe5c348906607a96e15fd
fv5d-all-20261227T064404Z/own-weights/S1_Flux_85.w.npz	131399672	1a29068b22cd500f9add3a119d334295827c0520bfd567ed6550aa0e9f3a8aff
fv5d-all-20261227T064404Z/own-weights/S1_Flux_85.push.txt	-	51ee130f0398f90e1fe7296519331a5ad020e44f7f6359fccdc17afbc1be3b10
fv5d-all-20261227T064404Z/own-weights/S1_Flux_86.w.npz	131399672	6bfb8cfb3f7993e1ddbd5ebfa76cfbb440003980a41bda4ca674b503a5e3dd5b
fv5d-all-20261227T064404Z/own-weights/S1_Flux_86.push.txt	-	d67143262abf6eb9e38f84c7d5b1e2b98f65c2e63463e0091f7c40a836dfdc75
fv5d-all-20261227T064404Z/own-weights/S1_Flux_87.w.npz	131399672	b8405a4b7144a95a460d127fe8e7ad841f95b0d4701aa40f41539f8ff3af61b7
fv5d-all-20261227T064404Z/own-weights/S1_Flux_87.push.txt	-	af0e1bd3d0926716a50e84d3e81fac2e031a3629526fce4eb6ffaa544250c7f2
fv5d-all-20261227T064404Z/own-weights/S1_Flux_88.w.npz	131399672	90900623747a32aa0cecf24533762685c7a8a9b54378c8bb547908f01a9ef607
fv5d-all-20261227T064404Z/own-weights/S1_Flux_88.push.txt	-	c501839b29c7630a64cb26e1221fa11567c918dd6616117ea7fd9340f9ab7825
fv5d-all-20261227T064404Z/own-weights/S1_Flux_89.w.npz	131399672	e5a902bd22bd08c09ba8190bb8aaa844f454e2cb3b1595b1ef27703a0a49b663
fv5d-all-20261227T064404Z/own-weights/S1_Flux_89.push.txt	-	f6126481a76ee1ddf809f7fdcabc70e18e317b23365be15efe4fda024ec50976
fv5d-all-20261227T064404Z/own-weights/S1_Flux_9.w.npz	131399672	46263b8761584250e32e2f63bd0367238c922f655c46a6c981906422e6ccc3c1
fv5d-all-20261227T064404Z/own-weights/S1_Flux_9.push.txt	-	ac7eb6248610d58995dfa873727e454fbef3a38b04f1dccabad02eba095a27e1
fv5d-all-20261227T064404Z/own-weights/S1_Flux_90.w.npz	131399672	6ce6fcd31ef3e1b0870b8245220107e176a918001b37040722daf16727cd8fe0
fv5d-all-20261227T064404Z/own-weights/S1_Flux_90.push.txt	-	2f8988bd094842e333c23240fc8b6869e96c0fd3f066a1c1cee73c15a95e0ee8
fv5d-all-20261227T064404Z/own-weights/S1_Flux_91.w.npz	131399672	e6f410a4424db894701b4d146e89ac38f63327035665617825e567dd4fef8f70
fv5d-all-20261227T064404Z/own-weights/S1_Flux_91.push.txt	-	00c530bdb8207770bb72a2a244320ce11736beb80d62136a300f147669e3fc83
fv5d-all-20261227T064404Z/own-weights/S1_Flux_92.w.npz	131399672	cf62435fdf9be68eacd0c83fc97b0be03407d460d159c08b777b5aed44de5d6e
fv5d-all-20261227T064404Z/own-weights/S1_Flux_92.push.txt	-	a8a20e30f7bb8f38933a5adb6ccdcee7fadce46966d2d640c6fb1e61f734f657
fv5d-all-20261227T064404Z/own-weights/S1_Flux_93.w.npz	131399672	084a8a3b54f7505028bbee902b2ef3c080206114d6c3a85beb2149f4d00c1c78
fv5d-all-20261227T064404Z/own-weights/S1_Flux_93.push.txt	-	7d77800b83610dd5bd69f8fafe5bde416b7b3477a7ba805c7f6f1402b989ff71
fv5d-all-20261227T064404Z/own-weights/S1_Flux_94.w.npz	131399672	03d3b20eb2a2600a9842685ab608ec49d440a7d0606b15f770c33e6a136cc8c2
fv5d-all-20261227T064404Z/own-weights/S1_Flux_94.push.txt	-	cf32d78ae2d6763b2ef8d274b0850371e27e18b1f16ea50768fbd0bd4bebcb98
fv5d-all-20261227T064404Z/own-weights/S1_Flux_95.w.npz	131399672	48fda24adc98d57ee1f52f6cf186be5ffb9ba95e1acd88aa5c931f6fb4ccb38b
fv5d-all-20261227T064404Z/own-weights/S1_Flux_95.push.txt	-	0743167ec647871c34eb870c5f71c3bd699c28db90a89d7af1f06bef03edf232
fv5d-all-20261227T064404Z/own-weights/S1_Flux_96.w.npz	131399672	c09415deeabe153968a56f2c58bb29494aecebb77be51ed6e950164472302064
fv5d-all-20261227T064404Z/own-weights/S1_Flux_96.push.txt	-	cc9c1c89a6d61bebafe63d52575bd62e3727b09f96cf68ecb11cbc6f6128b99f
fv5d-all-20261227T064404Z/own-weights/S1_Flux_97.w.npz	131399672	92b788904ed2b7baf13bf1be0dc2b14c69e3010bece421c27ece8c460120cc73
fv5d-all-20261227T064404Z/own-weights/S1_Flux_97.push.txt	-	9d98a67e4ae61ea3f3b32d94d4f40e1ec435c2856cb9fb5bb6f86a3e4357a99e
fv5d-all-20261227T064404Z/own-weights/S1_Flux_98.w.npz	131399672	ae3db75d14908d6762ac3a5adde7fe70ecd6900094cd122eb352ef3c8e30347b
fv5d-all-20261227T064404Z/own-weights/S1_Flux_98.push.txt	-	09617b786a10c0d6271fa6744cd1429fa248662a45086ee2a25a3742961793a6
fv5d-all-20261227T064404Z/own-weights/S1_Flux_99.w.npz	131399672	a6e8c91034e448a44d1a097c2fe3b1bd83a1415d3cc6e4fa30f42ad0f2a1e66d
fv5d-all-20261227T064404Z/own-weights/S1_Flux_99.push.txt	-	12358724dcea1181a76a459fa8a6c085c65a5ef0733a78ac3889e3970a011d9e
fv5d-all-20261227T064404Z/own-weights/S1_FrAbs_N_0.w.npz	131399672	38c76684c77056a440d977787e98a41dc376e82a0256419796ff8b5275c46195
fv5d-all-20261227T064404Z/own-weights/S1_FrAbs_N_0.push.txt	-	0cf3a1906c49bb3242919354eeeb9ad4303405c912253c1f74b64ed17219e8a4
fv5d-all-20261227T064404Z/own-weights/S1_FrAbs_N_1.w.npz	131399672	69f703b9f1c65a2d1d056fb609cb65a02c743f09977ba2f7910da1ed69883fa0
fv5d-all-20261227T064404Z/own-weights/S1_FrAbs_N_1.push.txt	-	eb2b42d6f26c3752ad9cbe0d47a1d54f9748d5e8456535f01f61140c29a91a46
fv5d-all-20261227T064404Z/own-weights/S1_FrAbs_pi_0.w.npz	131399672	d5973a4410a98c9c3b69903b832fa260ad110542ab9662988623c5c3031d49b3
fv5d-all-20261227T064404Z/own-weights/S1_FrAbs_pi_0.push.txt	-	0313d4512691578a05de161f556a8b99335d9b32742d5c3cdcd1ac6e8f7cddf4
fv5d-all-20261227T064404Z/own-weights/S1_FrAbs_pi_1.w.npz	131399672	7b4199b715c953a8e8887630c97b54c3346ef4fce029765c8955d8ec607b96dc
fv5d-all-20261227T064404Z/own-weights/S1_FrAbs_pi_1.push.txt	-	8a1d1d5028207b763193930abe83ebedf040ddce1b64a3fb583124146ddfb3be
fv5d-all-20261227T064404Z/own-weights/S1_FrCEx_N_0.w.npz	131399672	45dee35332cf16be2db949bfc76b85ac60047cb49523ec419fbc151d1c9d8896
fv5d-all-20261227T064404Z/own-weights/S1_FrCEx_N_0.push.txt	-	17ed5f0769f6730d4ecf0eaf3a04053a0f724c01e59fe5de2caaadc707ac80cb
fv5d-all-20261227T064404Z/own-weights/S1_FrCEx_N_1.w.npz	131399672	39d18d399a6c497d99fd4f5134aad8422cf7c2ea772e63fddfb1acde1d4dc80a
fv5d-all-20261227T064404Z/own-weights/S1_FrCEx_N_1.push.txt	-	993fd44fc76b75feb4a82f09dc634f834ba7581e687e6cfb6eda9eea6c8cfd37
fv5d-all-20261227T064404Z/own-weights/S1_FrCEx_pi_0.w.npz	131399672	476b95d21d50fe6d0ed394a72a0653bb4fabaccd89526534d1ed35a5ad20d350
fv5d-all-20261227T064404Z/own-weights/S1_FrCEx_pi_0.push.txt	-	a8f098cc6eb2b61087234ed6204f74d3120d4d4d7b48a0dce5a4e2ee9c9feff6
fv5d-all-20261227T064404Z/own-weights/S1_FrCEx_pi_1.w.npz	131399672	7e1a0ba72e1c280dbb6151be280c4adc3062d8068d1512641ed503d42a334a63
fv5d-all-20261227T064404Z/own-weights/S1_FrCEx_pi_1.push.txt	-	3127cda52b290ad5cd6328f270659b16881435a3b17d6716086a390b4306cabb
fv5d-all-20261227T064404Z/own-weights/S1_FrElas_N_0.w.npz	131399672	339ba27c2ea43ba32d3b1453aa8d02d3f4e6c740bd6f45ab6370cf81a16ab70b
fv5d-all-20261227T064404Z/own-weights/S1_FrElas_N_0.push.txt	-	dadff8ab1a7d1bbf19276000892e09d4a7213be90c5a5fdfb78e7daea8920005
fv5d-all-20261227T064404Z/own-weights/S1_FrElas_N_1.w.npz	131399672	9c606b101e3838e4bbe92d85d077cb92c84d8a1db0c2ead5f653b0cfce21aac3
fv5d-all-20261227T064404Z/own-weights/S1_FrElas_N_1.push.txt	-	46b2de93a87d07197f5d45672946ba706b610d30aaa3f6f85f8ec9ca80803e1a
fv5d-all-20261227T064404Z/own-weights/S1_FrElas_pi_0.w.npz	131399672	083ebcfac138a695a5e0c955749009ceb1f1f056d8e95f917ad26709c38869a7
fv5d-all-20261227T064404Z/own-weights/S1_FrElas_pi_0.push.txt	-	1b7b9141ac38db74c9488174af4561f8fe8afa4204ec8cdea017e73208862670
fv5d-all-20261227T064404Z/own-weights/S1_FrElas_pi_1.w.npz	131399672	ee5c80248d37d413551ea1b86326a1519e9a75862f1a8df07534dfb09c76c9bc
fv5d-all-20261227T064404Z/own-weights/S1_FrElas_pi_1.push.txt	-	9a0e0b6988bde5df5447f443dfac342989889bdae602f390b79ab3d82e78b79e
fv5d-all-20261227T064404Z/own-weights/S1_FrInel_N_0.w.npz	131399672	8e22a160567317e714873b21261e9462462f99358a7f0838114440f4a5cd0dd7
fv5d-all-20261227T064404Z/own-weights/S1_FrInel_N_0.push.txt	-	3d3f0ead687c6446fa4931c89541ef50cfd8742f8b2baed2a01cd91d51b3eb54
fv5d-all-20261227T064404Z/own-weights/S1_FrInel_N_1.w.npz	131399672	31d3d20cc92948ca909e4b2ff742efc1856e0978a46a6443f6b03b35b31fdf15
fv5d-all-20261227T064404Z/own-weights/S1_FrInel_N_1.push.txt	-	f197fbf58409ae55ed8ee75990bf326f363e07482ffeee083febe17570d90207
fv5d-all-20261227T064404Z/own-weights/S1_FrPiProd_N_0.w.npz	131399672	e96bd496d04d45d4a236f0c9221e3d025a8fa57aa7cb08095ca27d35fb8ae845
fv5d-all-20261227T064404Z/own-weights/S1_FrPiProd_N_0.push.txt	-	3cbd3f4de5cbb69049fb40e7b00aca1eb33400eab1d82269db572513421d35cd
fv5d-all-20261227T064404Z/own-weights/S1_FrPiProd_N_1.w.npz	131399672	9d79f2a0d038b2ed12608c84c420e69358d7050c79c845d13629e426849f92e4
fv5d-all-20261227T064404Z/own-weights/S1_FrPiProd_N_1.push.txt	-	13e69c230c2e2e406ef861b1092d22ef35cc7f5c1fdb3ec13c68645a157f8e05
fv5d-all-20261227T064404Z/own-weights/S1_FrPiProd_pi_0.w.npz	131399672	d04f2b8ac7fa7fa83f71af86bed1c3fa42d8c932e1d5478626e8a58528d19a4e
fv5d-all-20261227T064404Z/own-weights/S1_FrPiProd_pi_0.push.txt	-	22ead8afa5bacfed7a0d862d91f4474151c2d9fb55d1df5b5b23119004624456
fv5d-all-20261227T064404Z/own-weights/S1_FrPiProd_pi_1.w.npz	131399672	72415a0e7e57d817781401a9397bfbb34241f3c9ab27bc4ab0a706ca2b2830fb
fv5d-all-20261227T064404Z/own-weights/S1_FrPiProd_pi_1.push.txt	-	d78ce071f796b12cf243b05c02cba973656c6128e5c71736c31d351c0377bd17
fv5d-all-20261227T064404Z/own-weights/S1_HighQ2_0.w.npz	131399672	79e880331817287e48e7513292bf75b771c890572c7a2e7834baaedc1fecf88f
fv5d-all-20261227T064404Z/own-weights/S1_HighQ2_0.push.txt	-	87212e9187580472c1170926de512ed46f7d5e16db7cadb7b43e78f25cff19ef
fv5d-all-20261227T064404Z/own-weights/S1_HighQ2_1.w.npz	131399672	2e994fa30110fb4127557e6d85ea787e14fd568f329abff378c11b2ed42fca05
fv5d-all-20261227T064404Z/own-weights/S1_HighQ2_1.push.txt	-	2994f5173ed25d26dd6201f39b47f9ec499823c2887aa5c368f2addd3d237519
fv5d-all-20261227T064404Z/own-weights/S1_LowQ2_0.w.npz	131399672	65f62a86a647cc96d3b17bf24bb19815ae1d8106db1bcfe7f1189d424d157db6
fv5d-all-20261227T064404Z/own-weights/S1_LowQ2_0.push.txt	-	916d9c522973c3a80bca78f7e930e04d41f1e99abcc3c3a76f15cdcf36158204
fv5d-all-20261227T064404Z/own-weights/S1_LowQ2_1.w.npz	131399672	78a2a9cd03ee7d8ba8dffadaa9b8329136532554e2a1dc1de5acae790801a66b
fv5d-all-20261227T064404Z/own-weights/S1_LowQ2_1.push.txt	-	bdc062ca6bebc582439b9c22d81f5ba53dbb639cd71a5643a65913e72371ad37
fv5d-all-20261227T064404Z/own-weights/S1_MFP_N_0.w.npz	131399672	e3eececd25da45a1a3c36803bc2a17f7ba6e5c76a18ac55ef889c2315962c911
fv5d-all-20261227T064404Z/own-weights/S1_MFP_N_0.push.txt	-	7b780cc6fd842164d1c5cdfd078f09ca710c77ae9239a16151f6dc790ddf17c9
fv5d-all-20261227T064404Z/own-weights/S1_MFP_N_1.w.npz	131399672	10799d4410aa4046d85f5b6ff026e8b9ef5e8129720311d80bf586d11f948da6
fv5d-all-20261227T064404Z/own-weights/S1_MFP_N_1.push.txt	-	10a490e727960856217c44dc911e6b391e0379311b652abb42cd84ed0f2d8a14
fv5d-all-20261227T064404Z/own-weights/S1_MFP_pi_0.w.npz	131399672	cccb00bda68cc7e8d9c067814639d16cc669630787023851221636a97d02127e
fv5d-all-20261227T064404Z/own-weights/S1_MFP_pi_0.push.txt	-	d8fd2bf6e0722a9c82df909d1daff2fac00712d829c828974155b3eee8f7e1e1
fv5d-all-20261227T064404Z/own-weights/S1_MFP_pi_1.w.npz	131399672	7f834a524784951f229146f224fb931180e914e34eec36214e29aee380fcd079
fv5d-all-20261227T064404Z/own-weights/S1_MFP_pi_1.push.txt	-	819ffb34a6054b7272b91982f886b334560c980463e077aee81399017a3cb556
fv5d-all-20261227T064404Z/own-weights/S1_MaCCQE_0.w.npz	131399672	53462b23cd8341afdd15a7682193e56996fa7c9499c93b9efba02c393fb3313b
fv5d-all-20261227T064404Z/own-weights/S1_MaCCQE_0.push.txt	-	fbb9f4c66243b085085caa13e35a320688853557eea8991f00cae4db60951eab
fv5d-all-20261227T064404Z/own-weights/S1_MaCCQE_1.w.npz	131399672	8e383addcef84cb353e00d7d07afa0be5706a41f7aaa2b218bfee9452d08936f
fv5d-all-20261227T064404Z/own-weights/S1_MaCCQE_1.push.txt	-	5ae21b97e66805be6006e834c6f93857e52fa18d519bd6f049015a72298e3376
fv5d-all-20261227T064404Z/own-weights/S1_MaNCEL_0.w.npz	131399672	6caaa588cad49d4dcc1343bfab8dbdc71fd558aaae2d6aff2561c44a9e2bdd42
fv5d-all-20261227T064404Z/own-weights/S1_MaNCEL_0.push.txt	-	a91569e5444e31647f05fca3911075845c15c53d932e04a119fc86119972271a
fv5d-all-20261227T064404Z/own-weights/S1_MaNCEL_1.w.npz	131399672	1322d6f55d1b346d0c8c3b1e3d0e0fe66a71e51d5954f1969b7ba494e72ffa45
fv5d-all-20261227T064404Z/own-weights/S1_MaNCEL_1.push.txt	-	8bac79e927237e97808c0cee2a2a444ea60722860be8caecf82388024194abcc
fv5d-all-20261227T064404Z/own-weights/S1_MaRES_1.w.npz	131399672	706a2f9c66cbcb4a15f88f52846a1358fd62eda481622561e18377913cf556e6
fv5d-all-20261227T064404Z/own-weights/S1_MaRES_1.push.txt	-	ee8617622051f04ae7119a01968f19dca71dbb304c886699c1dd110940d6cb79
fv5d-all-20261227T064404Z/own-weights/S1_MvRES_0.w.npz	131399672	2dff3e338bf81fe22475afc1626650e6070e3de493500e170fa10ef96cd8d2be
fv5d-all-20261227T064404Z/own-weights/S1_MvRES_0.push.txt	-	680568193fa63f9e293a25004f9b7b0887261a88785e1938fe6f1d6ac0034c03
fv5d-all-20261227T064404Z/own-weights/S1_MvRES_1.w.npz	131399672	f666f1ecc8e78937e7a72d47c8b69c35e3c3c704fa41d95cc782df5f85c3555e
fv5d-all-20261227T064404Z/own-weights/S1_MvRES_1.push.txt	-	0c9ddbfbdb294871d4938503ab429b17640bec903b77d2c9beed9ddf28fe85d3
fv5d-all-20261227T064404Z/own-weights/S1_NormDISCC_0.w.npz	131399672	5cc97efda83d4e2cc11d69aa8a45d3dc0f5a6fbcd525a485f03d72f7150489a1
fv5d-all-20261227T064404Z/own-weights/S1_NormDISCC_0.push.txt	-	915987169ac305903a74d907ef5e8c5319924b34c205cdbfe5238db6c121bce7
fv5d-all-20261227T064404Z/own-weights/S1_NormDISCC_1.w.npz	131399672	2c549c55f3b7bcf6c7fe90ea50203c6bf3e78374b50065d014315af132d7fb04
fv5d-all-20261227T064404Z/own-weights/S1_NormDISCC_1.push.txt	-	915987169ac305903a74d907ef5e8c5319924b34c205cdbfe5238db6c121bce7
fv5d-all-20261227T064404Z/own-weights/S1_NormNCRES_0.w.npz	131399672	466bdd5d6d2753f4b7b695bcf8f061492b733ab56e55dbd66638c56ed90889e9
fv5d-all-20261227T064404Z/own-weights/S1_NormNCRES_0.push.txt	-	ea9812fbcea75f124a753cb04bf7f76a0a086601b92d1b5a07f30ddabfedbf90
fv5d-all-20261227T064404Z/own-weights/S1_NormNCRES_1.w.npz	131399672	a2d446a412dd5f37fff0186d53462ab39363e706f7fd90ee47eff6c145eedcc3
fv5d-all-20261227T064404Z/own-weights/S1_NormNCRES_1.push.txt	-	b46c50fc69b2967c0da9edde56e3f413955b244cff94ca1869ed90a4ffe235d3
fv5d-all-20261227T064404Z/own-weights/S1_RDecBR1gamma_0.w.npz	131399672	703ee8a75c0830f1e37ac50812ae7a090e286aa2ea0282b1bc5ab08c487cecbd
fv5d-all-20261227T064404Z/own-weights/S1_RDecBR1gamma_0.push.txt	-	094a1b59d014130e33449f4dcd3be6fc852ebd3ba9ff2a48627bd531c6b31263
fv5d-all-20261227T064404Z/own-weights/S1_RDecBR1gamma_1.w.npz	131399672	123cb94b34965a0f6cc7f2a7ab655c5ba024b325924e2ba1ab7830f1ca9cb384
fv5d-all-20261227T064404Z/own-weights/S1_RDecBR1gamma_1.push.txt	-	498b8096dfa9c913a00553a02d084d69b43e6ca81c4d0ba7448177289c166665
fv5d-all-20261227T064404Z/own-weights/S1_Rvn1pi_0.w.npz	131399672	cd04249e93e7cff90c84e9455d38bd713b252a88892a14e5853e65fa9092facf
fv5d-all-20261227T064404Z/own-weights/S1_Rvn1pi_0.push.txt	-	7c016e9ea5b49d7c78931795ec6fe4a41fe7e6ffaeb5ebd2ba08b69afa8c27a5
fv5d-all-20261227T064404Z/own-weights/S1_Rvn1pi_1.w.npz	131399672	56f74aa90c15cecbc53cc08f01190e5cc9ae713e2f6819287fb7cb4f8d47a6ba
fv5d-all-20261227T064404Z/own-weights/S1_Rvn1pi_1.push.txt	-	61875a32f26d632c771bba317b9919e67f18a385130e7f049d039256f1f157ef
fv5d-all-20261227T064404Z/own-weights/S1_Rvn2pi_0.w.npz	131399672	6195815423c8c68e736c64079853539bcc031ff7b3bd0b015fa1c539765beef9
fv5d-all-20261227T064404Z/own-weights/S1_Rvn2pi_0.push.txt	-	d5adbebe771070c1329fc324c0c1a5733330793c791ecbe10151de87eb8d3b68
fv5d-all-20261227T064404Z/own-weights/S1_Rvn2pi_1.w.npz	131399672	acb6b53a308498a416f48d08b1a49f8507545b7524377bd332e2a8607f7cbe52
fv5d-all-20261227T064404Z/own-weights/S1_Rvn2pi_1.push.txt	-	68fc062a29aa7be6a5cfac833f8b070085141381d2b17d2ea1411d73696798c5
fv5d-all-20261227T064404Z/own-weights/S1_Rvp2pi_0.w.npz	131399672	a8a98989825b6b1a8ae668783f41f996557d07428d8bf1ef6f5c28523c873163
fv5d-all-20261227T064404Z/own-weights/S1_Rvp2pi_0.push.txt	-	b9fe6785ab97521b4f0f99d8703bdc12b023c1e53174860a5f156e8bb92bef01
fv5d-all-20261227T064404Z/own-weights/S1_Rvp2pi_1.w.npz	131399672	b550a99c5ed5d41f7654b779f9858c974bb802d093996f31089af47d2d6ed823
fv5d-all-20261227T064404Z/own-weights/S1_Rvp2pi_1.push.txt	-	637a775f057c6f70ed6702d9a45fff5592ef0ff775c8bbb12d494036db716280
fv5d-all-20261227T064404Z/own-weights/S1_Theta_Delta2Npi_0.w.npz	131399672	3db3f37bcc5af086dad7d6611c692504ace3a80736f2564e361fe52b39a1e465
fv5d-all-20261227T064404Z/own-weights/S1_Theta_Delta2Npi_0.push.txt	-	f077422fb14cbc274e0eb81f935968041fac1268326b35fcba88f95ea51aba2c
fv5d-all-20261227T064404Z/own-weights/S1_Theta_Delta2Npi_1.w.npz	131399672	fa2eb8b1a03da6b31c234de4d224f624d34302c160c47fd7de0a069c72ba0937
fv5d-all-20261227T064404Z/own-weights/S1_Theta_Delta2Npi_1.push.txt	-	bbac489af2f874adbcee23e4ced6cb72ceb074b86873779046c5daa52c8f8dc2
fv5d-all-20261227T064404Z/own-weights/S1_VecFFCCQEshape_0.w.npz	131399672	84276545abda8258550548ae0880a24f8dca04406cd8f595a0fcec5616f9ee37
fv5d-all-20261227T064404Z/own-weights/S1_VecFFCCQEshape_0.push.txt	-	d5d40ba1eb8b6716f914a8dab2d46cda2978f42fddfb635654b63d90334c45d3
fv5d-all-20261227T064404Z/own-weights/S1_VecFFCCQEshape_1.w.npz	131399672	013d080be2058818b4a8ced97a88e2ceac989d13c33d71cc733effdd2af1c178
fv5d-all-20261227T064404Z/own-weights/S1_VecFFCCQEshape_1.push.txt	-	19d95e898bbf8876ee03318b7287962c4d36161c6acf8a1dd39ca4ff3a7b079d
END-OF-weights.tsv
cat > SHA256SUMS <<'END-OF-SHA256SUMS' || stop "could not write SHA256SUMS"
f1a09193d2a62bac966cfe9c503b87a43483b904d9b09f999f5e74e4ce6604b2  copy_inputs.py
634bc35182c362df7635051f2798127f3ec4e0db4205b574ec589256252bc167  files.tsv
5fba830aeaaa9acd31b981694e77d9c3443fab36a75c35b13d9f24728c88a2df  job.sh
4aff87d50f118afa8897614b2830786e04a70301b91bdd433871b4a13fe855d8  test_copy_inputs.py
277d0489c48762bf22e50e1a3b301f144a8293e1d529581c02cbd70d9720a841  check_weights.py
1f80c30b33eca9bd46acacd73ce504f576806339e6a88213ddb48749d6053d2d  weights.tsv
END-OF-SHA256SUMS
sha256sum -c --strict SHA256SUMS || stop "a file of the package did not arrive as sent"
s=$(sha256sum < SHA256SUMS) && SUMS=${s%% *} && [[ $SUMS =~ ^[0-9a-f]{64}$ ]] || stop "SHA256SUMS"
chmod 0400 ./* && chmod 0500 job.sh . || stop "chmod"
cd / || stop "cd"
TT=$(mktemp -d "$SHM/permcopy4-test.XXXXXX") || { TT=; stop "mktemp"; }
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
