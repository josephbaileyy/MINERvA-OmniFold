#!/usr/bin/env python3
"""T1's second one-node pilot (T1 erratum 8, section 3): the parts of sbatch_fs4_t1_pilot.sh that need more than a line of
shell.

The pilot runs five named rows of T1's rerun queue on one GPU node, to measure how long they take and how much memory
they need, before the 38-node submit. The first pilot (erratum 7, job 63735228) ran out of memory. It is no result: its products are the same numbers as rows of the full run, so the
job deletes them unread. Nothing here opens a product or a task's log.

    fs4_t1_pilot.py check                                    every input, by sha256; names each missing or different file
    fs4_t1_pilot.py rows --queue <generated queue> --sums <committed fs4_t1_queue.sha256> --out <pilot root>
    fs4_t1_pilot.py report --out <pilot root>                 records/tasks.tsv and records/REPORT from the task records
    fs4_t1_pilot.py clean --out <pilot root>                  delete products/ and logs/, keeping a failed task's log

``check`` and ``rows`` exit 3 on a refusal, before any task starts. ``report`` exits 0 only if every row ended with exit
status 0; it states the time t over both pilots and the line of erratum 8's section 4, and it decides nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

NEW_ROOT = "/pscratch/sd/j/josephrb/fs4-t1-20261222"   # fs4_t1_queue.ROOT: the root the rerun's queue is made at
OLD_ROOT = "/pscratch/sd/j/josephrb/fs4-t1-20261210"   # the stopped root: prep's sets and members.json, read only
RUN_FILE = "run.tsv"  # the 202 main rows; the pilot takes these five, fixed by erratum 8, section 3
RUN_SHA256 = "c05bbe1fca9e62324b1918cef4ad3982f3d59e2f6a06e47539879d7eefb21e87"  # its line in fs4_t1_queue.sha256
PILOT_IDS = ("fs4_T1R_stability_j47", "fs4_T1B0_stability_j16", "fs4_T1B0_stability_j17", "fs4_T1B0_B_P3g", "fs4_T1B0_B_W3")
PEAKS_GIB = {"stability": 44.0, "other": 29.3}  # fs4_t1_queue's
# prep's DONE (job 63622415) records both; its fetched copy is in fs4-t1-fleet-20261220's receipts
PREP_SUMS_SHA256 = "1c865cfa660fdfe0e04375bac0c7304f03c66881c2025b57a657550f18280555"
PREP_FILES = 354
MEMBERS_SHA256 = "5d54103493ef19d384a125a2542a9a96a1bdb771126faab1a4591738db23be5c"
# set S, step (iii)'s own: fix-study-20261209/step3/rerun/receipts/fetch-62950872/FETCH-SHA256SUMS.txt, lines 4-7 and 16
SET_S = "/pscratch/sd/j/josephrb/pfbs-20261210/edges"
SET_S_SHA256 = {"E1_clf1.json": "1433e2e34eece26408e376a98d7179b77762ace593f48c4afd37ddc631a36713",
                "E1_clf2.json": "be6bca99bc180145fa4aafa9a3c701dd1748884f6b4f3d6f4accb348e5780099",
                "E1_ref.json": "292cbff327e89aa01f109d910ae7c02864633838f1e1cbc48eeb9940f4758583",
                "E1_reg.json": "12ef3d99d923356178522299ec681f89d27d35d8a8da7c7c0470d7ca623bf424",
                "INDEX.json": "8c9e81f5e40be6d3d08e92bd3d222c1d2b07d5957b8ef4b8c52cab68ce659927"}
# erratum 8, section 4: t = (the longest finished task of both pilots + PRE_S) x SPREAD; above T_45 it is a STOP
PRE_S, SPREAD, T_45 = 77.0, 1.016, 2160.0
FIRST_PILOT_S = 999.84  # fs4_T1R_stability_j46 of job 63735228: receipts/fetch-pilot-20261223T052137Z/root/records/tasks.tsv


class Refusal(Exception):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def compare(files: dict[Path, str]) -> list[str]:
    """One line for every file that is missing, is a link, or has another sha256."""
    bad = []
    for p, want in files.items():
        if p.is_symlink() or not p.is_file():
            bad.append(f"MISSING {p}")
        elif sha256(p) != want:
            bad.append(f"DIFFERENT {p}")
    return bad


def check(old: Path, set_s: Path, sums_sha: str = PREP_SUMS_SHA256, n: int = PREP_FILES,
          members_sha: str = MEMBERS_SHA256, s_sha: dict | None = None) -> str:
    """Every file prep built, members.json and set S, against committed sha256s. All bad files are named, then refused."""
    sums = old / "log-prep" / "SHA256SUMS"
    bad = compare({sums: sums_sha, old / "members.json": members_sha})
    if not bad:
        rows = [ln.split("  ", 1) for ln in sums.read_text().splitlines()]
        if len(rows) != n or any(len(r) != 2 or not re.fullmatch(r"(sets|prep)/[A-Za-z0-9._/-]+", r[1])
                                 or ".." in r[1].split("/") for r in rows):
            raise Refusal(f"{sums} is not {n} lines of files under sets/ and prep/")
        bad = compare({old / p: h for h, p in rows})
    s = compare({set_s / f: h for f, h in (s_sha or SET_S_SHA256).items()})
    if bad or s:
        raise Refusal("\n".join([f"{len(bad) + len(s)} input files are missing or different", *bad, *s]))
    return f"{n} prep files, members.json and set S's {len(s_sha or SET_S_SHA256)} files are at their sha256s"


def pilot_rows(text: str, new: str, old: str, out: str) -> list[list[str]]:
    """The queue's rows with the value of --root changed to the stopped root and the root of --out to the pilot's
    products directory. Refuses a row where that is not exactly the two places the new root appears."""
    rows = []
    for ln in text.splitlines():
        c = ln.split("\t")
        if c[2:5] != ["fs4_t1_entry.py", "run", "--root"] or c[5] != new or c[6:8] != ["--task-id", c[0]]:
            raise Refusal(f"row {c[0]} is not `fs4_t1_entry.py run --root {new} --task-id {c[0]} ...`")
        outs = [i for i, x in enumerate(c) if x == "--out"]
        if len(outs) != 1 or not c[outs[0] + 1].startswith(new + "/runs/"):
            raise Refusal(f"row {c[0]} does not have one --out under {new}/runs/")
        if sum(new in x for x in c) != 2:
            raise Refusal(f"row {c[0]} names the root somewhere besides --root and --out")
        c[5] = old
        c[outs[0] + 1] = out + c[outs[0] + 1][len(new):]
        rows.append(c)
    return rows


def row_class(tid: str) -> str:
    m = re.fullmatch(r"fs4_T1(R|B0)_(.+)", tid)
    if not m:
        raise Refusal(f"{tid} is not a T1 row")
    return "stability" if m[2].startswith("stability_") else "other"


def make_rows(queue: Path, sums: Path, out: Path, pin: str = RUN_SHA256) -> str:
    """records/rows.tsv: the five rows of erratum 8 from the generated run.tsv, which must be at its committed sha256."""
    want = [ln.split()[0] for ln in sums.read_text().splitlines() if ln.split()[1:] == [RUN_FILE]]
    if want != [pin] or sha256(queue / RUN_FILE) != pin:
        raise Refusal(f"{RUN_FILE}, or its line in {sums.name}, is not at the sha256 {pin}")
    lines = [ln for ln in (queue / RUN_FILE).read_text().splitlines() if ln.split("\t")[0] in PILOT_IDS]
    if sorted(ln.split("\t")[0] for ln in lines) != sorted(PILOT_IDS):
        raise Refusal(f"{RUN_FILE} does not hold each of the pilot's rows once: {', '.join(PILOT_IDS)}")
    rows = pilot_rows("\n".join(lines), NEW_ROOT, OLD_ROOT, f"{out}/products")
    (out / "records" / "rows.tsv").write_text("".join("\t".join(r) + "\n" for r in rows))
    return f"{len(rows)} rows of {RUN_FILE}"


def seconds(text: str) -> float:
    """GNU time's h:mm:ss or m:ss.ss."""
    s = 0.0
    for part in text.split(":"):
        s = 60 * s + float(part)
    return s


def task(rec: Path, tid: str) -> dict:
    """One task's record: its exit status as the lane saw it, its start and end, and GNU time's peak and elapsed time.
    GNU time prints "Exit status: 0" for a task a signal ended, so the lane's own status is the one that counts."""
    def read(suffix):
        p = rec / f"{tid}.{suffix}"
        return p.read_text() if p.is_file() else ""
    t = read("time")
    peak = re.search(r"Maximum resident set size \(kbytes\): (\d+)", t)
    wall = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): ([0-9:.]+)", t)
    rc = read("rc").strip()
    return {"task": tid, "class": row_class(tid), "exit": int(rc) if rc.isdigit() else None,
            "elapsed_s": seconds(wall[1]) if wall else None, "peak_gib": int(peak[1]) / 2**20 if peak else None,
            "start": read("start").strip() or None, "end": read("end").strip() or None}


def verdict(tasks: list[dict]) -> tuple[bool, dict]:
    """(every task ended with exit status 0 and has its measurements, the report). Erratum 8's line, not a decision."""
    bad = [t["task"] for t in tasks if t["exit"] != 0 or None in (t["elapsed_s"], t["peak_gib"], t["start"], t["end"])]
    doc = {"schema": "fs4-t1-pilot/2", "tasks": len(tasks), "not_finished": bad}
    if bad or not tasks:
        return False, {**doc, "t_s": None, "line": "STOP to the director: a task failed or did not finish"}
    longest = max(t["elapsed_s"] for t in tasks)
    t = (max(longest, FIRST_PILOT_S) + PRE_S) * SPREAD
    over = sorted(x["task"] for x in tasks if x["peak_gib"] > PEAKS_GIB[x["class"]])
    line = ("STOP to the director: a task is over its declared peak" if over else "run jobs of 0:45" if t <= T_45
            else "STOP to the director: too slow for 0:45")
    return True, {**doc, "longest_s": longest, "first_pilot_longest_s": FIRST_PILOT_S, "t_s": round(t, 5), "line": line,
                  "tasks_over_declared_peak": over}


def report(out: Path) -> int:
    rec = out / "records"
    tasks = [task(rec, i) for i in PILOT_IDS]  # erratum 8's five, whatever rows.tsv holds: one that never ran has no record
    keys = ["task", "class", "exit", "elapsed_s", "peak_gib", "start", "end"]
    text = "\t".join(keys) + "\n" + "".join(
        "\t".join(f"{t[k]:.3f}" if isinstance(t[k], float) else str(t[k]) for k in keys) + "\n" for t in tasks)
    (rec / "tasks.tsv").write_text(text)
    ok, doc = verdict(tasks)
    lines = (rec / "memavailable.tsv").read_text().splitlines() if (rec / "memavailable.tsv").is_file() else []
    mem = [int(m[1]) for m in (re.fullmatch(r"\d+\t(\d+)", ln) for ln in lines) if m]
    doc["memavailable_lines_skipped"] = len(lines) - len(mem)  # a reading can come back empty on a node short of memory
    doc["memavailable_readings"], doc["memavailable_min_gib"] = len(mem), round(min(mem) / 2**20, 2) if mem else None
    (rec / "REPORT").write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(text + json.dumps(doc, sort_keys=True))
    return 0 if ok else 1


def clean(out: Path) -> str:
    """Delete products/ and every log of a task that ended with exit status 0, unread. Any other task's log stays."""
    rec, kept = out / "records", []
    for d in ("products", "logs"):
        if (out / d).is_symlink():
            raise Refusal(f"{out / d} is a link")
    n = sum(len(files) for _, _, files in os.walk(out / "products"))  # 0 if there is no such directory
    if (out / "products").exists():
        shutil.rmtree(out / "products")
    for log in sorted((out / "logs").glob("*.log")) if (out / "logs").exists() else []:
        if (rec / f"{log.stem}.rc").is_file() and (rec / f"{log.stem}.rc").read_text().strip() == "0":
            log.unlink()
        else:
            kept.append(log.name)
    if not kept and (out / "logs").exists():
        shutil.rmtree(out / "logs")
    text = f"deleted unread: products/ ({n} files) and the logs of finished tasks; logs kept unopened: {kept or 'none'}"
    (rec / "DELETED").write_text(text + "\n")
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("check")
    r = sub.add_parser("rows")
    r.add_argument("--queue", type=Path, required=True)
    r.add_argument("--sums", type=Path, required=True)
    for p in (r, sub.add_parser("report"), sub.add_parser("clean")):
        p.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.mode == "report":
            return report(a.out)
        print(check(Path(OLD_ROOT), Path(SET_S)) if a.mode == "check" else
              make_rows(a.queue, a.sums, a.out) if a.mode == "rows" else clean(a.out))
        return 0
    except (Refusal, OSError) as exc:
        print(f"[fs4pilot] refusing: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
