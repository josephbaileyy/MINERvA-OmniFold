#!/usr/bin/env python3
"""The refree leg's measurement readout (ENSEMBLE-DECLARATION.md §6, "What it measures").

It reads two committed fetch OUTs, the refree submit's and pilot-c's submit's, and prints for every refree RUN record
the writer's seconds_unfold, the producer time, the time to write the column and the side file, the peak RSS, and
the sacct step's ElapsedRaw and MaxRSS. A per-writer summary and pilot-c's m1-float32 (the same writer and dtype)
follow.

It fails closed (exit 2, nothing on stdout) unless:
- every "== FILE" section's body matches the sha256 and byte count in its header;
- there are exactly the 8 refree RUN records main/r1..r4 and repeat/r1..r4, each named once;
- every RUN record has every field, each of the right type (numbers finite, not bool), with verdict PASS;
- every RUN record's sacct step is present, COMPLETED 0:0, named after the attempt, in the job its pass names;
- pilot-c's main and repeat m1-float32 RUN records pass the same field checks.
The whole table is built before anything is printed, so no partial table is ever printed.
"""
import argparse
import hashlib
import json
import math
import re
import statistics
import sys

RC_FAIL = 2
REFREE_ATTEMPTS = ("r1", "r2", "r3", "r4")
PASSES = ("main", "repeat")
PILOT_C_ATTEMPT = "m1-float32"
NUMBERS = ("seconds_unfold", "seconds_producer", "seconds_write_column", "seconds_write_union", "peak_rss_kib")
STRINGS = ("writer", "definition", "mode", "stem", "dtype", "slurm_job", "slurm_step", "verdict")
FIELDS = NUMBERS + STRINGS + ("data_classes",)
FILE_HEADER = re.compile(r"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)$")
RUN_PATH = re.compile(r"/(main|repeat)/([^/]+)/run\.json$")
JOB_LINE = re.compile(r"^(main|repeat) job (\d+)$")


class ReadoutError(Exception):
    pass


def sections(raw):
    """Split a fetch s.out into its FILE sections and its sacct rows, checking each FILE body's digest."""
    lines = raw.split(b"\n")
    files, sacct, jobs = {}, None, {}
    i = 0
    while i < len(lines):
        line = lines[i].decode("utf-8", "strict")
        m = JOB_LINE.match(line)
        if m:
            if m.group(1) in jobs:
                raise ReadoutError(f"two '{m.group(1)} job' lines")
            jobs[m.group(1)] = m.group(2)
        if line.startswith("== sacct "):
            if sacct is not None:
                raise ReadoutError("two sacct blocks")
            j = i + 1
            while j < len(lines) and lines[j] and not lines[j].startswith(b"== "):
                j += 1
            sacct = [x.decode("utf-8", "strict") for x in lines[i + 1:j]]
            i = j
            continue
        m = FILE_HEADER.match(line)
        if line.startswith("== FILE") and not m:
            raise ReadoutError(f"malformed FILE header: {line[:120]}")
        if m:
            j = i + 1
            while j < len(lines) and not lines[j].startswith(b"== "):
                j += 1
            # The fetch prints the header, cats the file and echoes a newline, so the body ends at the last newline.
            body = b"\n".join(lines[i + 1:j])
            if j == len(lines):
                body = body[:-1] if body.endswith(b"\n") else body
            if hashlib.sha256(body).hexdigest() != m.group(2) or len(body) != int(m.group(3)):
                raise ReadoutError(f"FILE {m.group(1)}: body does not match its header's sha256/bytes")
            if m.group(1) in files:
                raise ReadoutError(f"FILE {m.group(1)} appears twice")
            files[m.group(1)] = body
            i = j
            continue
        i += 1
    if sacct is None:
        raise ReadoutError("no sacct block")
    return files, sacct_rows(sacct), jobs


def sacct_rows(block):
    if not block:
        raise ReadoutError("empty sacct block")
    head = block[0].split("|")
    need = ("JobID", "JobName", "State", "ExitCode", "ElapsedRaw", "MaxRSS")
    if any(h not in head for h in need):
        raise ReadoutError(f"sacct header lacks one of {need}")
    rows = {}
    for line in block[1:]:
        cells = line.split("|")
        if len(cells) != len(head):
            raise ReadoutError(f"sacct row has {len(cells)} cells, header {len(head)}: {line[:120]}")
        row = dict(zip(head, cells))
        if row["JobID"] in rows:
            raise ReadoutError(f"sacct row {row['JobID']} appears twice")
        rows[row["JobID"]] = row
    return rows


def run_records(files, wanted_attempts, exact):
    """One RUN record per (pass, attempt) in wanted_attempts. With exact, no other RUN record may exist."""
    found = {}
    for path, body in files.items():
        m = RUN_PATH.search(path)
        if not m:
            continue
        key = (m.group(1), m.group(2))
        if key in found:
            raise ReadoutError(f"RUN record {key} appears twice")
        found[key] = (path, body)
    want = {(p, a) for p in PASSES for a in wanted_attempts}
    if exact and set(found) != want:
        raise ReadoutError(f"RUN records {sorted(found)} are not exactly {sorted(want)}")
    if not want <= set(found):
        raise ReadoutError(f"RUN records {sorted(want - set(found))} are missing")
    return {k: found[k] for k in want}


def checked(path, body):
    try:
        rec = json.loads(body)
    except ValueError as exc:
        raise ReadoutError(f"{path}: not JSON ({exc})") from None
    if not isinstance(rec, dict):
        raise ReadoutError(f"{path}: not an object")
    for f in FIELDS:
        if f not in rec:
            raise ReadoutError(f"{path}: missing field {f}")
    for f in NUMBERS:
        v = rec[f]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise ReadoutError(f"{path}: field {f} is not a finite non-negative number: {v!r}")
    for f in STRINGS:
        if not isinstance(rec[f], str) or not rec[f]:
            raise ReadoutError(f"{path}: field {f} is not a non-empty string: {rec[f]!r}")
    if not isinstance(rec["data_classes"], list) or not rec["data_classes"] or \
            not all(isinstance(c, str) and c for c in rec["data_classes"]):
        raise ReadoutError(f"{path}: data_classes is not a non-empty list of strings")
    if rec["verdict"] != "PASS":
        raise ReadoutError(f"{path}: verdict {rec['verdict']!r}, not PASS")
    return rec


def kib(maxrss):
    m = re.fullmatch(r"(\d+)K", maxrss)
    if not m:
        raise ReadoutError(f"sacct MaxRSS {maxrss!r} is not <n>K")
    return int(m.group(1))


def step_of(rec, rows, attempt, job):
    if rec["slurm_job"] != job:
        raise ReadoutError(f"{attempt}: slurm_job {rec['slurm_job']} is not the pass's job {job}")
    row = rows.get(f"{job}.{rec['slurm_step']}")
    if row is None:
        raise ReadoutError(f"{attempt}: no sacct row {job}.{rec['slurm_step']}")
    if row["JobName"] != attempt or row["State"] != "COMPLETED" or row["ExitCode"] != "0:0":
        raise ReadoutError(f"{attempt}: sacct row {row['JobID']} is {row['JobName']} {row['State']} {row['ExitCode']}")
    if not row["ElapsedRaw"].isdigit():
        raise ReadoutError(f"{attempt}: ElapsedRaw {row['ElapsedRaw']!r}")
    return int(row["ElapsedRaw"]), kib(row["MaxRSS"])


def load(path, attempts, exact):
    with open(path, "rb") as fh:
        raw = fh.read()
    files, rows, jobs = sections(raw)
    if set(jobs) != set(PASSES):
        raise ReadoutError(f"{path}: job lines {sorted(jobs)} are not main and repeat")
    out = []
    for (pas, att), (fpath, body) in sorted(run_records(files, attempts, exact).items(),
                                           key=lambda kv: (PASSES.index(kv[0][0]), kv[0][1])):
        rec = checked(fpath, body)
        elapsed, maxrss = step_of(rec, rows, att, jobs[pas])
        out.append(dict(rec, pass_=pas, attempt=att, step_elapsed=elapsed, step_maxrss_kib=maxrss))
    return hashlib.sha256(raw).hexdigest(), len(files), out


def stats(values):
    return f"min {min(values):.3f} mean {statistics.fmean(values):.3f} max {max(values):.3f}"


def render(refree_path, refree, pilot_path, pilot):
    r_sha, r_files, rows = refree
    p_sha, p_files, prows = pilot
    lines = [
        "refree leg measurement readout (ENSEMBLE-DECLARATION.md §6, \"What it measures\")",
        f"refree submit s.out {refree_path} sha256={r_sha} ({r_files} FILE sections, each matching its header)",
        f"pilot-c submit s.out {pilot_path} sha256={p_sha} ({p_files} FILE sections, each matching its header)",
        f"RUN records: {len(rows)} (main and repeat x {', '.join(REFREE_ATTEMPTS)}), every one verdict PASS",
        "",
        "pass|attempt|writer|definition|mode|class|stem|dtype|seconds_unfold|seconds_producer|seconds_write_column"
        "|seconds_write_side|peak_rss_kib|step_elapsed_s|step_maxrss_kib",
    ]
    for r in rows:
        lines.append("|".join([r["pass_"], r["attempt"], r["writer"], r["definition"], r["mode"],
                               ";".join(r["data_classes"]), r["stem"], r["dtype"], f"{r['seconds_unfold']:.3f}",
                               f"{r['seconds_producer']:.3f}", f"{r['seconds_write_column']:.4f}",
                               f"{r['seconds_write_union']:.4f}", str(r["peak_rss_kib"]), str(r["step_elapsed"]),
                               str(r["step_maxrss_kib"])]))
    lines.append("")
    for writer in sorted({r["writer"] for r in rows}):
        group = [r for r in rows if r["writer"] == writer]
        lines.append(f"writer {writer} (n={len(group)}):")
        for f, label in (("seconds_unfold", "seconds_unfold"), ("seconds_producer", "seconds_producer"),
                         ("seconds_write_column", "seconds_write_column"), ("seconds_write_union", "seconds_write_side"),
                         ("step_elapsed", "step_elapsed_s")):
            lines.append(f"  {label}: {stats([float(r[f]) for r in group])}")
        lines.append(f"  peak_rss_kib: max {max(r['peak_rss_kib'] for r in group)}; "
                     f"step_maxrss_kib: max {max(r['step_maxrss_kib'] for r in group)}")
        for mode in sorted({r["mode"] for r in group}):
            sub = [r for r in group if r["mode"] == mode]
            lines.append(f"  mode {mode} ({', '.join(r['pass_'] + '/' + r['attempt'] for r in sub)}): "
                         f"seconds_unfold {stats([r['seconds_unfold'] for r in sub])}")
    lines.append("")
    lines.append(f"pilot-c {PILOT_C_ATTEMPT} (the comparison, from its submit):")
    for r in prows:
        lines.append(f"  {r['pass_']}: writer {r['writer']} definition {r['definition']} mode {r['mode']} dtype "
                     f"{r['dtype']} seconds_unfold {r['seconds_unfold']:.3f} seconds_write_column "
                     f"{r['seconds_write_column']:.4f} seconds_write_side {r['seconds_write_union']:.4f} "
                     f"peak_rss_kib {r['peak_rss_kib']} step_elapsed_s {r['step_elapsed']}")
    same = [r for r in rows if r["writer"] == prows[0]["writer"] and r["dtype"] == prows[0]["dtype"]]
    if same:
        ratio = statistics.fmean(r["seconds_unfold"] for r in same) / statistics.fmean(r["seconds_unfold"] for r in prows)
        lines.append(f"  refree {prows[0]['writer']} {prows[0]['dtype']} mean seconds_unfold / pilot-c's: {ratio:.4f} "
                     f"(n={len(same)} vs n={len(prows)})")
    lines.append("READOUT COMPLETE")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("refree_s_out")
    ap.add_argument("pilot_c_s_out")
    a = ap.parse_args(argv)
    try:
        refree = load(a.refree_s_out, REFREE_ATTEMPTS, exact=True)
        pilot = load(a.pilot_c_s_out, (PILOT_C_ATTEMPT,), exact=False)
    except (ReadoutError, OSError, UnicodeDecodeError) as exc:
        print(f"readout_refree: FAIL: {exc}", file=sys.stderr)
        return RC_FAIL
    for r in pilot[2]:
        if r["writer"] != "s5p_numerics" or r["dtype"] != "float32":
            print(f"readout_refree: FAIL: pilot-c {r['attempt']} is {r['writer']} {r['dtype']}", file=sys.stderr)
            return RC_FAIL
    sys.stdout.write(render(a.refree_s_out, refree, a.pilot_c_s_out, pilot))
    return 0


if __name__ == "__main__":
    sys.exit(main())
