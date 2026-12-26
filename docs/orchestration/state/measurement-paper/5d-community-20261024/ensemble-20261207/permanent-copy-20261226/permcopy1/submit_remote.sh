#!/bin/bash
# The copy of 49 of version 2's oldest files: the login step, sent on stdin as `bash -s first` or `bash -s repeat`. submit_remote.sh is written by
# mk_launch.py from submit.tmpl.sh and carries the package's four files as text; there is no clone and no download.
# In order: the queue against the fence, cov2d's jobs, whether the quota command answers, the scratch room, all before the first write; one new run
# folder with the four files, each checked against its sum; their tests, with made-up files; ONE held job (enscopy_perm1, xfer), read back, then
# released. `first` refuses if an earlier run of this copy exists; `repeat` refuses if none does. A repeat is a new step with its own signature.
# Any failure from sbatch on cancels that job, by name if sbatch gave no number. It reads no input file and nothing in the project space.
P=/pscratch/sd/j/josephrb
SHM=/dev/shm
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
J=enscopy_perm1; ACC=m3246; TL=01:00:00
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
  [[ $TT == "$SHM"/permcopy1-test.* ]] && rm -rf -- "$TT"
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|PYTHON*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
PW=$P/permcopy1-$(date -u +%Y%m%dT%H%M%SZ)
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW run=$RUN"
old=$(compgen -G "$P/permcopy1-*/job.jobid")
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
1	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_s42/xsec.root	60732	9e59f456ceb0f8eda7b6477829fb114da92c2570fb5cf5fff3f384d4bb48a5c0	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
2	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_s43/xsec.root	60725	28907430e5b958a1bae4cc1779238bbc1e03784bb48e637baf2b1bf5f25dcd56	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
3	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b01/xsec.root	60895	e20e031a53a52f2d8d73ac151d18e640255bf9644e5bea056fd0c302b4772adc	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
4	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b02/xsec.root	60898	854e79a8f035ce9d4512475d790b357efca0c9e2278e8564583126e09722669a	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
5	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b03/xsec.root	60879	6886a0a5ea98b05e0c841dc052dc752a8d6642fc5c2374c53caa70cca1b8d7ed	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
6	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b04/xsec.root	60892	db26bb318beb0f84ac3a07a9299524ff6e7b66397c1cd666b900acc4a4009d52	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
7	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b05/xsec.root	60885	d802236eb835b1aed238b75196312fc76ee12fac4c18b0aadf80eaaacf9216c9	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
8	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b06/xsec.root	60889	3c4350572a806320a1ea5e1c113e214d2d32f97e1d55218f6ff7a072dc787029	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
9	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b07/xsec.root	60895	fdc9d8dc79dfd7d990fda8f93282be3312c84f468b69c402e85114185d70d814	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
10	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b08/xsec.root	60870	d8b990b6342e017eb187ef4810d1f530db02224791501581780973bf42b2aa19	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
11	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b09/xsec.root	60915	0ca233e22b6629aea4ac0e5893cdeb0c8807efb3ca4ae5e37fa2aaffd891f930	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
12	period2d	2d-closeout-period-unfold-20261014/out/pu_PA_b10/xsec.root	60883	d86752199f3d107e1eaec251804b58d27a3a1b3be561c6e473a6b46171738139	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
13	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_s42/xsec.root	60673	194db1b92b4f5c6dde283a2c8f38101791acd86b64ef158ac49768e0569268a1	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
14	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_s43/xsec.root	60709	99d6f61f5f3100876c5aa2ae2c316727816cc2e9c2676bb3e1a64616a3b5f6e1	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
15	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b01/xsec.root	60804	083a451509f93941194b06a70a4507ee75dec34faa0141750d6873d128fffb37	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
16	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b02/xsec.root	60780	f0ca57672f267071d5e119c13138b2030cbec2ac25e61a74127483ec074888c0	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
17	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b03/xsec.root	60783	a375965da72f3de6cbf5c7db129a876800947045a9d2c0a54de59424b2d141f7	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
18	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b04/xsec.root	60783	1efdaadbab67788e7c7c1d90112130366f99d16771fac1a4a827b622642f085c	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
19	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b05/xsec.root	60787	d093632e1cd8ccba9bd869844878fe9ae7ce85f7fc7916ae82f63c37a6353b8b	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
20	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b06/xsec.root	60805	8f4846a1e78de70188925593685ac4b27317a78ac3824e0795411879ebebd3bb	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
21	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b07/xsec.root	60805	e37587f8da256c3bedc1dc86ce17de477abdd0ddd23eaeb1714ce0aa3c67aa2d	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
22	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b08/xsec.root	60795	93484bd4e0453c1a3c357689bfd17ae9e1b5e633bff96e6ebc85d4982e731a52	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
23	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b09/xsec.root	60818	df477bd199ec7d5d04d87ec77317341cd1bd026607ab494f2639866db816d16a	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
24	period2d	2d-closeout-period-unfold-20261014/out/pu_PB_b10/xsec.root	60768	3e4cad35950b9167ee2e41bdedcf7678a8190f6b20f5ff3a750f5d4208c0fad3	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
25	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_s42/xsec.root	60626	8216fccca49776d073d8ddbacf836d8872c6488e74a4ce6d09996e5a8b676dfc	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
26	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_s43/xsec.root	60645	68db869a9662580e019a47d72853a142306c6c48a5cc0624d1e49cd94a216b45	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
27	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b01/xsec.root	60798	a142b241d80689586c5dfb2fe29c3193fa331a05966bb98291b921a6b9ddabfd	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
28	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b02/xsec.root	60842	607343c7a8b5cc0dc792148233ec2bab99642607c4e8b0b78e77b9d37f7abe9d	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
29	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b03/xsec.root	60793	5e9a6604db5d5c7aec80a6dbcab10a6cb35e801e9afa32691eb15292171032c0	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
30	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b04/xsec.root	60766	af852c75f0802b2fa28fd646341fee5dd64a198b877b3279462074b0805b65ab	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
31	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b05/xsec.root	60779	0d48c32481f50edbc6e176b38125f8235ccb2a92d29a1764d1a7119ab2e31c6a	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
32	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b06/xsec.root	60780	3d4b9db5549d74ad2ef52f9bfb5611ae679760458fb98438069dfdb906b75e3e	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
33	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b07/xsec.root	60777	c3cd7b4471a9bdb0fcafe824c0ea533b3d03783a77a49d6adb41b3d1af877d67	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
34	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b08/xsec.root	60756	1a00b1bd88d7a2939df3c1dbbd763f693091ec546624f08d270f255207f442bc	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
35	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b09/xsec.root	60781	e9207ec8dcde879802f947e822370faf5418e50c83b2b6d65bd20b8794580b15	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
36	period2d	2d-closeout-period-unfold-20261014/out/pu_PC_b10/xsec.root	60813	836f2da6ec65b818efe38384b819ac49549865717e5032ae098d6837a281b739	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/period2d-20261222T100615Z/s.err.txt
37	run5a	ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz	95589	91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/run5a-20261222T095516Z/s.err.txt
38	run5a	tmp-playlist-term-20261016/out/playlist_term.npz	1417546	c1723cb5e185ae7a6176fbbe523432ab87877c8cddcfe721eaed71f0a43b9476	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/run5a-20261222T095516Z/s.err.txt
39	run5a	s1-20261024/s1_assembly.npz	119273	db000707780d4d6da65389be9adedfd9a3ba6552a255f6ce81ccbdd0b8eb72a4	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/run5a-20261222T095516Z/s.err.txt
40	run5a	cresp-20261026/out/cresp.npz	12952	4d8b579732b79cbbb8e6c9a4f6335c4bda4eae6dd4194241a0d8cd6e7ea8a20a	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/run5a-20261222T095516Z/s.err.txt
41	run5a	s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz	224713	bf7bd27873427d4b1ff9864403b895529931f113440acec3daa28479f958466c	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/run5a-20261222T095516Z/s.err.txt
42	dnrepeat	ibu1-20261022/run/products/D_N.npz	17305	a160dbea95006f552f3f724302d30c0da852bf7747907268e712a2251ccf593b	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/dnrepeat-20261222T095825Z/s.err.txt
43	dnrepeat	ensemble-refree-leg-20261211/repeat/r1/product/data_b-_j-.npz	95584	a6ddba5baacf2ca1147b5f94c0d67c9b75558682de117bb2e56996b8256c6e4d	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/dnrepeat-20261222T095825Z/s.err.txt
44	pool	measurement-paper/phase1/mp5/run/pool/pool_b0.npy	75162272	587358a997860d61533dac0610c2098ad2e999b861858c8756714cdb440518d3	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/pool-20261222T050401Z/s.err.txt
45	pool	measurement-paper/phase1/mp5/run/pool/pool_b1.npy	357617280	71545c153416b7da9e89b47321a5d04e9e005f0ad43b8eed60f5eeea27916761	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/pool-20261222T050401Z/s.err.txt
46	pool	measurement-paper/phase1/mp5/run/pool/pool_b2.npy	824090624	98c57cecc1606fdf5246a833792cf9fbc381b9d1fdf808944f1f02a5c1d5b64b	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/pool-20261222T050401Z/s.err.txt
47	pool	measurement-paper/phase1/mp5/run/pool/pool_b3.npy	245415520	7ac7b6f8af5a65dc4ec46421c0d4c0debd5bd89af8a90f355f1155d7c0dab8fb	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/pool-20261222T050401Z/s.err.txt
48	pool	measurement-paper/phase1/mp5/run/pool/pool_b4.npy	66180736	f0e1db5e3e4a259c08953c5496c9f599e341fead3d5f2dbe31bf9f8a970e4936	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/pool-20261222T050401Z/s.err.txt
49	pool	measurement-paper/phase1/mp5/run/pool/pool_b5.npy	28529792	722dbcc61c1905b830588ece61a48169a26cc380d057387b4cade6a91d72783b	docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/receipts/pool-20261222T050401Z/s.err.txt
END-OF-files.tsv
cat > job.sh <<'END-OF-job.sh' || stop "could not write job.sh"
#!/bin/bash
# The copy of 49 of version 2's oldest files, one xfer job: job.sh <run folder> first|repeat <sha256 of code/SHA256SUMS>, sent by submit_remote.sh.
# It checks the four files beside it against their sums and starts copy_inputs.py, which does all reading and writing outside the run folder.
# It leaves run/DONE or run/STOP; if both are missing after the job's end, the job was cut short. Nothing here starts it again.
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
SRC=/pscratch/sd/j/josephrb
DEST=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/permanent139-1-20261226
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
cat > SHA256SUMS <<'END-OF-SHA256SUMS' || stop "could not write SHA256SUMS"
f1a09193d2a62bac966cfe9c503b87a43483b904d9b09f999f5e74e4ce6604b2  copy_inputs.py
79c27c4e2d482399372eb69090f12c1a3e094ba235ea5bacc497825ed77a310b  files.tsv
88a35449efe4e19bebc12f4bd964ad2c84cf49892c818b51b70562db5d855707  job.sh
4aff87d50f118afa8897614b2830786e04a70301b91bdd433871b4a13fe855d8  test_copy_inputs.py
END-OF-SHA256SUMS
sha256sum -c --strict SHA256SUMS || stop "a file of the package did not arrive as sent"
s=$(sha256sum < SHA256SUMS) && SUMS=${s%% *} && [[ $SUMS =~ ^[0-9a-f]{64}$ ]] || stop "SHA256SUMS"
chmod 0400 ./* && chmod 0500 job.sh . || stop "chmod"
cd / || stop "cd"
TT=$(mktemp -d "$SHM/permcopy1-test.XXXXXX") || { TT=; stop "mktemp"; }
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
