#!/usr/bin/env python3
"""Compare the report of each permanent copy, as it was fetched, with the list that was signed. Reads only files of this folder.

    python3 -B check_report.py            exit 0: every copy is complete and right; exit 1: it says what isn't

For each copy: the sent list is the committed one; the report has the sha256 that the job printed; it has the list's paths in the list's order, with the same sizes and
accepted sums; for each file the sum read at the source, the sum read from the copy and the accepted one are equal; each source and target is the expected full path; the job
ended with DONE and exit code 0, moved no access time and left nothing temporary. For permcopy4 also the second table: each listed weight file was read once in the project space
and has its accepted sha256, and its size where one is on record."""
import csv
import hashlib
import re
import sys
from pathlib import Path

import mk_perm as MP

HERE = Path(__file__).resolve().parent
FETCHES = {"permcopy1": "receipts/fetch-20261226T040215Z", "permcopy2": "receipts/permcopy2/fetch-20261227T042840Z", "permcopy3": "receipts/permcopy3/fetch-20261227T045137Z",
           "permcopy4": "permcopy4/receipts/fetch-20261227T221436Z", "permcopy5": "receipts/permcopy5/fetch-20261228T153746Z"}
TARGET = "/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/"


def rows(raw):
    return list(csv.DictReader(raw.decode("ascii").splitlines(), delimiter="\t"))


def block(raw, name):
    """The bytes of one file that the fetch printed; its size and sha256 stand in the line above it."""
    found = list(re.finditer(rb"^== cat " + name + rb" sha256=([0-9a-f]{64}) bytes=(\d+)\n", raw, re.M))
    if len(found) != 1:
        raise ValueError(f"{len(found)} blocks {name.decode()}")
    m = found[0]
    body = raw[m.end():m.end() + int(m[2])]
    if hashlib.sha256(body).hexdigest() != m[1].decode():
        raise ValueError(f"{name.decode()} is not what was sent")
    return body


def problems(raw, code, listed, dest, weights=None):
    """What is wrong with one fetched output, the job's number, files and bytes, and what it says about the weights."""
    bad = []
    need = lambda ok, why: None if ok else bad.append(why)
    need(code.strip() == b"0" and re.search(rb"^end=\S+ rc=0\n\Z", raw, re.M), "the fetch didn't end with 0")
    [job] = {m.decode() for m in re.findall(rb"^== cat run/REPORT-(\d+)\.tsv ", raw, re.M)}
    need(re.search(rb"^" + job.encode() + rb"\|enscopy_\w+\|m3246\|xfer\|COMPLETED\|0:0\|", raw, re.M), "Slurm doesn't say COMPLETED 0:0")
    need(b"\n== ABSENT run/STOP\n" in raw, "there is a STOP file")
    need(f"{hashlib.sha256(listed).hexdigest()}  files.tsv\n".encode() in block(raw, b"code/SHA256SUMS"), "the job had another list")
    report, want = block(raw, b"run/REPORT-%s.tsv" % job.encode()), rows(listed)
    done = (f"job={job} files={len(want)} bytes={sum(int(r['bytes']) for r in want)} copied={len(want)} already_there=0 access_times_moved=0 temporary_left=0 "
            f"report_sha256={hashlib.sha256(report).hexdigest()}")
    more = ""
    if weights is not None:
        need(f"{hashlib.sha256(weights).hexdigest()}  weights.tsv\n".encode() in block(raw, b"code/SHA256SUMS"), "the job had another list of weights")
        asked, read = rows(weights), rows(block(raw, b"run/WEIGHTS-%s.tsv" % job.encode()))
        need([(r["path"], r["sha256_accepted"]) for r in read] == [(r["path"], r["sha256"]) for r in asked], "the weights' rows are not the list's")
        for r, a in zip(read, asked):
            need(r["sha256_read"] == a["sha256"] and r["result"] == "right" and a["bytes"] in ("-", r["bytes"]), f"{a['path']}: not the accepted weights")
        more = f"weights={len(asked)} weight_bytes={sum(int(r['bytes']) for r in read if r['bytes'] != '-')} wrong=0"
        need(block(raw, b"run/weights.log") == f"DONE {more}\n".encode(), "the weights' last line is another one")
        done += f" {more}"
    need(block(raw, b"run/DONE") == f"{done}\n".encode(), "the job's last line is another one")
    got = rows(report)
    need([(r["order"], r["group"], r["path"], r["bytes"], r["sha256_accepted"], r["record"]) for r in got]
         == [(r["order"], r["group"], r["path"], r["bytes"], r["sha256"], r["record"]) for r in want], "the report's rows are not the list's")
    for r in got:
        need(r["sha256_read_at_source"] == r["sha256_read_from_copy"] == r["sha256_accepted"], f"{r['path']}: the sums differ")
        need((r["source"], r["copy"], r["result"]) == (MP.SCRATCH + r["path"], f"{dest}/{r['path']}", "copied"), f"{r['path']}: another source, target or result")
    return bad, job, len(got), sum(int(r["bytes"]) for r in got), more


def main():
    rc = 0
    for copy, folder in FETCHES.items():
        dest = TARGET + MP.COPIES[copy][2]
        raw, code = ((HERE / folder / n).read_bytes() for n in ("s.out.txt", "s-rc.txt"))
        weights = (HERE / copy / "weights.tsv").read_bytes() if copy in MP.WEIGHTS else None
        bad, job, files, size, more = problems(raw, code, (HERE / copy / "files.tsv").read_bytes(), dest, weights)
        print(f"{copy}: job {job}: {files} files, {size} bytes in {dest}{more and ', ' + more}: {'; '.join(bad[:5]) or 'complete, every sum equal'}")
        rc |= bool(bad)
    return rc


if __name__ == "__main__":
    sys.exit(main())
