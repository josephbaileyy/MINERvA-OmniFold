#!/usr/bin/env python3
"""F0 pre-verdict gate (D02; eav139, 2026-12-19; rev 3 after the CRITICAL delta read): per member of F0 rows 1-4, does
the committed production evidence show a reproduction of exactly its roster reference, at definition 135, from exactly
its pinned inputs and code?

The director's D02 ruling (2026-12-18) found that the release class verifier's (B) path binds neither F0's definition
nor its inputs, and never opens the rerun result (red test ``a65ed7de``). This gate checks those per member before any
F0 class verdict. It is written from the F0 package (``f0-members.json``, ``f0_gates.py job``, ``fetch_f0.sh``'s output
form), the producer (``ens_capture.py``: ``split_run_args``, ``code_guard``, ``finish_run``, ``rerun_check``; the three
wrappers' records) and the consumer contract in ``check_ms135_validation.py`` (C-BIND), never from the release verifier.
Every JSON value is checked for its type: ``True == 1`` in Python, so no count or rc is compared by ``==`` alone.

Input: the COMMITTED production fetch receipt (``s.out``, ``s-rc.txt``, as ``connect_f0.sh fetch`` writes them), the
COMMITTED production submit receipt (its ``s.out``), this checkout's ``gates/tables/f0-members.json`` (pinned to the
digest the submit's login printed) and ``stage/tables/f0-references.tsv``, and this checkout's git objects at the deploy
commit M and the producer commits (read only, through each commit's own tree: ``--no-replace-objects``, no inherited
GIT_* variable, no system or global config; each pin an object of type commit; a digest only for a regular file, mode
100644 or 100755). At M it reads ``f0-producers.json`` (each producer group's whole reference code record),
``f0-read-set.tsv``, ``step4-20261218/params.json`` and ``f0_gates.py``. A second fetch of the same PW, pinned apart
(the ANCHOR, ``--anchor-fetch``: the 20261218 legacy fetch), supplies independent digests. Nothing on NERSC is read; no
npz is opened.

Once for the run:

* R-FETCH    rc file 0; ``end=... rc=0``; no FETCH-ERROR, SKIPPED or unparsed line; every binding tag the line's first
             word (a bare tag is malformed); the sections in fetch_f0.sh's order (host; jobids.txt; the bound lines;
             ``== sacct`` with exactly the bound ids, in order, then its header; the FILE sections; the run-record FILE
             sections; the RUN RECORDS line; MANIFEST; end); every FILE path of a form fetch_f0.sh prints (none under
             deploy/, no ``.npz`` in any case) and of a bound job or member, its bytes hashing to its header and equal
             to its MANIFEST row; the sacct rows exactly the bound jobs'; the PW the submit's; jobids.txt at its
             MANIFEST row and exactly the submit's EAV139-LOG pairs in order; census.sha256 and census.json the submit's
             census digest, census.json holding exactly the preflight's file count; the submit's host lines one launcher
             line (PW=) first, naming the submitted PW, and at least one login line; its plan line once, the PW's
             job/plan.json; its preflight exactly {preflight OK, files, census = the PW's census.json, census_sha256};
* R-ROSTER   the members table is the one the submit used, names distinct, class counts summing to its members; the
             fetch binds exactly the roster's members, each to one job; the bound jobs are the submit's pairs once each;
             each bound job's members, in order, are its ``logs/sbatch-lines.txt`` line's (the login's sbatch argv: this
             PW, the deploy M, the producer commit of the members' pkey, pool gpu) and its ``job/jobs.tsv`` row (``<NNN>
             <name> <class> <pkey>``) is the members' one class and pkey; job/plan.json REBUILT at M (``f0_gates.py
             production`` from its bytes at M, on the pinned table and the params at M) hashes to the submit's plan
             line, jobs.tsv is exactly its rows in order, sbatch-lines.txt exactly its argv after sbatch with {PW} and
             {M} filled, in order, and the submitted names its, in order;
* R-DEPLOY   the submit's ``producer <pkey>`` lines are exactly the table's producer_commit map, each clean at its
             commit, and its wrapper line and host lines name one clean M;
* R-RUNREC   the fetch has the (B) ``== RUN RECORDS v2`` line, and its counts equal the run-record FILE sections printed
             (each under 64 KiB), three per roster member (the legacy 20261218 fetch has none: FAIL).

Per member (pool ``gpu``):

* R-ANCHOR     the seven bound digests (product, side, record, done, sums, rerun, tsv) are the ANCHOR fetch's MANIFEST
               rows, and the bound job's end-of-job hash lines list the product, done marker, SHA256SUMS, rerun and
               manifest once each at those digests (a coherent replacement after the job fails here);
* R-JOB        one bound job; a submitted pair; its sacct rows are exactly the job, ``.batch``, ``.extern`` and one step
               per packed member (``.0``, ``.1``), each once, all COMPLETED 0:0, the job row named the job;
* R-STATUS     ``status/member-gpu-<m>.rc`` is exactly ``rc=0 end=<a real UTC time>``;
* R-LOG        the member log's JSON lines (every line that opens an object or array after JSON whitespace, parsed
               strictly: no NaN, Infinity or overflowing float) are exactly four: the writer's result in its writer's
               exact form (rc int 0, out = the product, each field of its type: out str, rc int,
               seconds/seconds_unfold/clipped_fraction finite numbers, refined_over_signed a number or null,
               completeness_guard an object or null), the ``ens_<writer>`` PASS line, the rerun PASS line, and the job
               summary of this member, pool, out dir and rerun file (run_rc, rerun_rc int 0; census_files an int);
* R-INPUT      census.json (the submit's census) holds every read the job checks (``f0_gates.census_check``: the staged
               reference, each counted read, each staged dir's names, as many as the table says, each a file of the read
               set under that dir at the read set's digest; every path distinct), at the table's digests; each repo read
               a regular file at M at its table digest; the summary's census_files equals that count; the run record's
               input checks are the reproduction mode's (``{"pass": true, "mode": "reproduction"}``, before and after
               the writer: constants, so no record shows which bytes the writer opened; KI-163);
* R-MANIFEST   ``out-gpu-<m>/`` holds exactly the product, its union npz, and one run stem's done marker, SHA256SUMS and
               run record, each at a sha256 (not size-only, hard-linked or error); the stem's job is the bound job;
* R-RERUNFILE  ``rerun-gpu-<m>.json`` and ``manifest-gpu-<m>.tsv`` at their MANIFEST rows; the manifest is exactly
               ``<product>\\t<roster reference sha256>``;
* C-BIND       the rerun is exactly a PASS ensemble-rerun/1 of exactly the product (keys, types, member set empty, one
               row, the writer's exact array set all true, members equal, meta equal minus PER_RUN with no presence
               difference, a3 empty); path_content is the writer's PATH_FIELDS, absent ones exactly ``{"pass": true,
               "why": "absent in both"}``, each present exactly when the member's argv names it (``--hypothesis``,
               ``--alternative``, ``--ratio``), then one path = that argv value at one digest = the member's read of
               that path; remade = the product's MANIFEST digest; saved = the roster reference = the f0-references.tsv
               row of its staged path;
* R-RUN        the run record (its FILE section) is ensemble-run/1, verdict PASS, reproduction, definition 135, this
               writer, the F0 class, refused null, writer_rc int 0, complete exactly ens_capture.complete's record (1/1
               of the product, every flag True, stop False), slurm_job the bound job, a node, producer_repo the PW's
               ``deploy/producer-<the pkey's commit>``, the module origins after the writer exactly origins_after's
               record (passing, n_modules the origins' count > 0, nothing untracked or not from the producer, every
               origin a file under producer_repo);
* R-ARGV       writer_argv is the table argv after its FIRST ``--`` (``split_run_args``), with {OUT} the out dir;
* R-CODE       code_sha256's keys are exactly ``code_digests``': ens_capture.py, ensemble_common.py, ensemble_data.py,
               evw5d.py, ess_capture.py and the wrapper, each at its blob at M; the code guard is one passing row for
               the member's ``--code-reference`` (its staged reference), its file map EXACTLY the member's producer
               group's whole reference code record in f0-producers.json at M (that group's producer_commit the member's,
               the member among its members), n_files equal to it and differ empty, and each file the unique blob of
               that basename at the member's producer commit, at that digest;
* R-PRODUCT    one side row: the product at its MANIFEST digest and its union npz (``ensemble-union/<stem>.union.npz``)
               at that file's MANIFEST digest;
* R-DONE       the done marker is exactly ensemble-capture/1 PASS whose products are the product, the side file and the
               run record at their MANIFEST digests, naming the SHA256SUMS at its digest and the run record; the
               SHA256SUMS is exactly those three lines (``finish_run``'s form).

Then ``C-BIND-CLASS``; one BIND line per roster member, in sorted member order, exactly ``BIND <m> product=<v> side=<v>
record=<v> done=<v> sums=<v> rerun=<v> tsv=<v>`` (fields in that order; <m> matches ``NAME`` and is its product's stem,
``<m>.npz`` (a table where it is not is refused); each <v> is 64 lowercase hex, the file's MANIFEST sha256, or ``-``
when it has none): the digests a consumer must hold the gate to; ``MEMBER <m> PASS|FAIL (<passed>/13 criteria)``;
``FAILED criteria:``; ``VERDICT``; and last ``GATE-RESULT code=<sha256 of this f0_preverdict.py> fetch=<sha256 of
the fetch s.out> submit=<sha256 of the submit s.out> anchor=<sha256 of the anchor fetch s.out> bind=<sha256 of the BIND
lines, each with its newline> verdict=<PASS|FAIL>``.

R-RUN's module-origins and producer_repo, R-ARGV's and R-CODE's forms are PROVISIONAL until checked against a real F0
run record from the (B) fetch; the gate re-runs on the real records at the (B) fetch commit + 4 h (KI-163, owner
eav139).

    python3 -I -B f0_preverdict.py --fetch <receipt dir> --expect-fetch-sha256 <s.out sha256> \\
        --submit <receipt dir> --expect-submit-sha256 <s.out sha256> \\
        --anchor-fetch <receipt dir> --expect-anchor-sha256 <s.out sha256> [--repo <checkout>]

rc 0 VERDICT PASS, 1 VERDICT FAIL, 2 refused (an unreadable input, a malformed submit, a pin that does not hold, an
anchor that is not a readable fetch of the submit's PW, or no git commit).
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import io
import json
import os
import types
import re
import subprocess
import sys
from pathlib import Path

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213"
MEMBERS = f"{PKG}/gates/tables/f0-members.json"
REFS = f"{PKG}/stage/tables/f0-references.tsv"
PRODUCERS = f"{PKG}/gates/tables/f0-producers.json"    # read at M: each group's whole reference code record (B1)
READSET = f"{PKG}/stage/tables/f0-read-set.tsv"        # read at M: each staged file and its digest (B2)
PARAMS = f"{PKG}/step4-20261218/params.json"          # read at M: the submit's params (f0-step4-params/2)
GATES_PY = f"{PKG}/gates/f0_gates.py"                   # run from M's bytes: production_lines, the plan's generator
POOL = "gpu"
JOB_RX = re.compile(r"eav139_f0p_gpu_[0-9]{3}")
NAME = r"[A-Za-z0-9_.-]+"
# the wrappers' PATH_FIELDS at the deploy commit (ens_pvl_unfold.py:134, ens_s5p_nullexp.py:146; s5n has none) and
# the argv option whose value each records (s5p_nullexp's --hypothesis/--alternative, pvl_unfold's --ratio, read as
# ``str(a.ratio)``); test_f0_preverdict pins the fields against the wrapper files
PATH_FIELDS = {"s5n_pseudo": (), "pvl_unfold": ("ratio_file",), "s5p_nullexp": ("hypothesis.path", "alternative.path")}
PATH_OPTION = {"ratio_file": "--ratio", "hypothesis.path": "--hypothesis", "alternative.path": "--alternative"}
# each writer's arrays in its rerun row (the 20261218 receipt: s5n and pvl write shape, s5p does not)
ARRAYS = {"s5n_pseudo": {"shape", "xsec_flat", "xtrue_flat"}, "pvl_unfold": {"shape", "xsec_flat", "xtrue_flat"},
          "s5p_nullexp": {"xsec_flat", "xtrue_flat"}}
# each writer's own result line (its main's last print; the 20261218 receipt)
RESULT_KEYS = {"s5n_pseudo": {"out", "rc", "seconds_unfold", "refined_over_signed", "clipped_fraction"},
               "pvl_unfold": {"out", "rc", "seconds_unfold", "completeness_guard", "refined_over_signed"},
               "s5p_nullexp": {"out", "rc", "seconds"}}
SUMMARY_KEYS = {"census_files", "member", "pool", "out", "rerun", "rerun_json", "rerun_rc", "run_rc"}
RERUN_KEYS = {"member_set", "n_checked", "pass", "rows", "schema"}
ROW_KEYS = {"a3", "arrays", "members_equal", "meta_equal_minus_per_run", "pass", "path_content",
            "per_run_presence_differs", "product", "remade_sha256", "saved_sha256"}
DONE_KEYS = {"schema", "verdict", "products", "sha256sums", "sha256sums_sha256", "run_record"}
GUARD_ROW_KEYS = {"reference", "pass", "n_files", "differ", "files"}
# each writer result field's type (the 20261218 receipt; a number is a finite int or float, never a bool)
RESULT_TYPES = {"out": "str", "rc": "int", "seconds_unfold": "num", "seconds": "num", "clipped_fraction": "num",
                "refined_over_signed": "num?", "completeness_guard": "obj?"}
# ens_capture.code_digests(extra): the wrapper's own files, ensemble_common and C-UNION (b)'s files (UNION_B_FILES),
# plus the wrapper ("ens_<writer>.py"); each recorded value must be that path's blob at M
WRAPPER_CODE = {"ens_capture.py": "nd-unfolding/ensemble/ens_capture.py",
                "ensemble_common.py": "nd-unfolding/ensemble/ensemble_common.py",
                "ensemble_data.py": "nd-unfolding/ensemble/ensemble_data.py",
                "evw5d.py": "nd-unfolding/evw5d/evw5d.py", "ess_capture.py": "nd-unfolding/ess_e/ess_capture.py"}
# ens_capture.complete's passing row (every flag True, stop False) and its record; origins_after's record
COMPLETE_KEYS = {"pass", "n_expected", "n_pass", "rows", "unexpected_products"}
COMPLETE_TRUE = {"has_product", "has_side", "recorded", "product_bytes_recorded", "side_bytes_recorded",
                 "link_matches", "definition_matches", "no_raw_sha", "xtrue_matches", "mode_meta_matches",
                 "inputs_recorded", "normalization_matches", "pass"}
ORIGINS_KEYS = {"pass", "n_modules", "not_from_producer", "origins", "tracked"}
REPRO_CHECK = {"pass": True, "mode": "reproduction"}           # RunMode.check_inputs / recheck_inputs, reproduction
STEM_HAS_PRODUCT = {"pvl_unfold"}        # its run stem carries the product stem (ens_pvl_unfold.py:120)
SIDE_DIR, SIDE_SUFFIX = "ensemble-union", ".union.npz"            # ens_capture.py:125-126
HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
FILE_HDR = re.compile(rb"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=([0-9]+)")
JOBIDS_HDR = re.compile(rb"== FILE jobids\.txt sha256=([0-9a-f]{64}) lines=([0-9]+)")
MAN_HDR = (b"== MANIFEST (every file under PW except the deploy; sha256 under 64 MiB, size only above; "
           b"hard-linked: listed, not read)")
MAN_ROW = re.compile(rb"([0-9a-f]{64}|size-only|hard-linked-not-read|error)\t([0-9]+)\t([^\t\n]+)")
END = re.compile(rb"end=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z rc=([0-9]+)")
HOST = re.compile(rb"host=\S+ start=\S+ PW=(/\S+)")
BOUND = re.compile(rb"job ([0-9]+) (eav139_f0p_gpu_[0-9]{3}) bound to this PW \(members ([^)]*)\)")
SACCT_LINE = re.compile(rb"== sacct ([0-9]+(?: [0-9]+)*)")
SACCT_HEAD = b"JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"
SACCT_ID = re.compile(r"([0-9]+)(\.(?:batch|extern|[0-9]+))?")
RUNREC = re.compile(rb"== RUN RECORDS v2 files=([0-9]+) bytes=([0-9]+) \(bound members' RUN-\*\.done, RUN-\*\.SHA256SUMS, "
                    rb"ensemble-union/RUN-\*\.json; plain, single-link, under 64 KiB; counted as printed\)")
RR_CAP = 65536
STATUS = re.compile(rb"rc=0 end=([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})Z\n")
# the FILE paths fetch_f0.sh prints (its logs, status, rerun/manifest, census, jobs and run-record lists)
LOGIN_FILES = ("logs/login.log", "logs/cancel.txt", "logs/sbatch-lines.txt", "logs/submit-journal.txt", "logs/tee.rc",
               "census.json", "census.sha256", "job/jobs.tsv")
JOB_FILE = re.compile(r"logs/(eav139_f0p_gpu_[0-9]{3})_([0-9]+)\.out|logs/env-gpu-([0-9]+)\.log")
MEMBER_FILE = re.compile(rf"logs/member-gpu-({NAME})\.log|status/member-gpu-({NAME})\.rc|rerun-gpu-({NAME})\.json"
                         rf"|manifest-gpu-({NAME})\.tsv")
RR_FILE = re.compile(rf"out-gpu-({NAME})/(?:RUN-{NAME}\.(?:done|SHA256SUMS)|{SIDE_DIR}/RUN-{NAME}\.json)")
# fetch_f0.sh's plain(): content is never printed from under deploy/ or from a name holding ".npz" (any case)
NOT_PLAIN = re.compile(r"(?:^deploy/|\.[nN][pP][zZ])")
# the submit's binding lines: a line that starts with one of these tags must be exactly its form
# (a line whose first word, up to a space, ``=`` or ``:``, is one of these tags; the preflight by its JSON prefix)
SUB_TAGS = {
    b"SUBMITTED": re.compile(rb"SUBMITTED mode=submit pool=gpu jobs=([0-9]+) first=([0-9]+) last=([0-9]+) "
                             rb"PW=(/\S+) census=([0-9a-f]{64})"),
    b"table": re.compile(rb"table (/\S+/gates/tables/f0-members\.json):([0-9a-f]{64})"),
    b"plan": re.compile(rb"plan (/\S+/job/plan\.json) sha256=([0-9a-f]{64})"),
    b"EAV139-LOG": re.compile(rb"EAV139-LOG ([0-9]+) ([0-9]+) (eav139_f0p_gpu_[0-9]{3})"),
    b"producer": re.compile(rb"producer (\S+) ([0-9a-f]{40}) porcelain=(\S*) head=([0-9a-f]{40})"),
    b"wrapper": re.compile(rb"wrapper porcelain=(\S*) head=([0-9a-f]{40})"),
    b'{"preflight"': re.compile(rb'\{"preflight": .*\}'),
}
SUB_TAG_WORD = re.compile(rb"[^ =:]*")
# the launcher's host line (PW=, first) and the login's (pid=)
SUB_HOST = re.compile(rb"host=\S+ start=\S+ M=([0-9a-f]{40}) mode=submit (?:PW=(/\S+)|pid=[0-9]+)")


class Refused(Exception):
    """An input this gate cannot read faithfully: rc 2, no verdict."""


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def is_int(x, v=None) -> bool:
    """An int that is not a bool (and equals v when given)."""
    return type(x) is int and (v is None or x == v)


def strict_json(raw: bytes):
    """JSON with no duplicate key and no NaN/Infinity; raises ValueError."""
    def pairs(kv):
        d = {}
        for k, v in kv:
            if k in d:
                raise ValueError(f"duplicate key {k!r}")
            d[k] = v
        return d

    def const(x):
        raise ValueError(f"non-finite constant {x}")

    def num(x):
        v = float(x)
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError(f"non-finite number {x}")
        return v
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=const, parse_float=num)


def is_num(x) -> bool:
    """A finite int or float, not a bool."""
    return type(x) in (int, float) and x == x and x not in (float("inf"), float("-inf"))


# fetch_f0.sh's section order: a line of an earlier phase after a later one is out of order
PH_HEAD, PH_JOBIDS, PH_BOUND, PH_SACCT, PH_FILES, PH_RRFILES, PH_RUNREC, PH_MANIFEST, PH_END = range(9)


def parse_fetch(raw: bytes) -> dict:
    """``fetch_f0.sh``'s ``s.out`` -> its parts. A FILE section is read by its byte count; every other line must be one
    of the forms ``fetch_f0.sh`` prints, in its order, else it is a problem (the gate fails closed on it)."""
    out = {"pw": None, "files": {}, "file_order": [], "jobids": None, "jobids_raw": None, "bound": [], "sacct": [],
           "sacct_ids": None,
           "sacct_head": False, "manifest": {}, "errors": [], "skipped": [], "end_rc": None, "problems": [],
           "runrec": None}
    pos, n, phase = 0, len(raw), PH_HEAD

    def enter(p, what):
        nonlocal phase
        if p < phase:
            out["problems"].append(f"{what} out of fetch_f0.sh's order")
        phase = max(phase, p)

    while pos < n:
        nl = raw.find(b"\n", pos)
        if nl < 0:
            out["problems"].append(f"unterminated last line at byte {pos}")
            break
        line = raw[pos:nl]
        pos = nl + 1
        if phase == PH_END:
            out["problems"].append(f"text after the end line: {line[:80]!r}")
            break
        if phase == PH_HEAD:
            h = HOST.fullmatch(line)
            if not h:
                out["problems"].append(f"the first line is not host= start= PW=: {line[:80]!r}")
                break
            out["pw"] = h.group(1).decode()
            phase = PH_JOBIDS
            continue
        if line.startswith(b"FETCH-ERROR"):
            out["errors"].append(line.decode("utf-8", "replace"))
            continue
        if line.startswith(b"== SKIPPED "):
            out["skipped"].append(line.decode("utf-8", "replace"))
            continue
        e = END.fullmatch(line)
        if e:
            enter(PH_END, "the end line")
            out["end_rc"] = int(e.group(1))
            continue
        if phase == PH_MANIFEST:
            r = MAN_ROW.fullmatch(line)
            try:
                rel = r.group(3).decode("utf-8") if r else None
            except UnicodeDecodeError:
                rel = None
            if rel is None:
                out["problems"].append(f"a MANIFEST line that is not <digest>\\t<size>\\t<UTF-8 path>: {line[:80]!r}")
                continue
            if rel in out["manifest"]:
                out["problems"].append(f"MANIFEST lists {rel} twice")
            out["manifest"][rel] = (r.group(1).decode(), int(r.group(2)))
            continue
        if line == MAN_HDR:
            enter(PH_MANIFEST, "the MANIFEST header")
            continue
        j = JOBIDS_HDR.fullmatch(line)
        if j:
            enter(PH_JOBIDS, "jobids.txt")
            k = int(j.group(2))
            body = []
            for _ in range(k):
                nl2 = raw.find(b"\n", pos)
                if nl2 < 0:
                    break
                body.append(raw[pos:nl2])
                pos = nl2 + 1
            if len(body) != k or raw[pos:pos + 1] != b"\n":
                out["problems"].append("jobids.txt: not its stated lines and a blank line")
                break
            pos += 1
            if sha(b"\n".join(body) + b"\n") != j.group(1).decode():
                out["problems"].append("jobids.txt: its lines do not hash to the header digest")
            if out["jobids"] is not None:
                out["problems"].append("jobids.txt printed twice")
            out["jobids"] = [x.decode("utf-8", "replace") for x in body]
            out["jobids_raw"] = (j.group(1).decode(), b"\n".join(body) + b"\n")
            continue
        m = FILE_HDR.fullmatch(line)
        if m:
            rel, digest, size = m.group(1).decode("utf-8", "replace"), m.group(2).decode(), int(m.group(3))
            enter(PH_RRFILES if RR_FILE.fullmatch(rel) else PH_FILES, f"FILE {rel}")
            body = raw[pos:pos + size]
            if len(body) != size or raw[pos + size:pos + size + 1] != b"\n":
                out["problems"].append(f"FILE {rel}: the section is not {size} bytes and a newline")
                break
            if rel in out["files"]:
                out["problems"].append(f"FILE {rel} printed twice")
            out["files"][rel] = (digest, body)
            out["file_order"].append(rel)
            pos += size + 1
            continue
        b = BOUND.fullmatch(line)
        if b:
            enter(PH_BOUND, "a bound line")
            out["bound"].append((b.group(1).decode(), b.group(2).decode(), b.group(3).decode().split(" ")))
            continue
        s = SACCT_LINE.fullmatch(line)
        if s:
            enter(PH_SACCT, "the sacct line")
            if out["sacct_ids"] is not None:
                out["problems"].append("two sacct lines")
            out["sacct_ids"] = s.group(1).decode().split(" ")
            continue
        rr = RUNREC.fullmatch(line)
        if rr:
            enter(PH_RUNREC, "the RUN RECORDS line")
            if out["runrec"] is not None:
                out["problems"].append("two RUN RECORDS lines")
            out["runrec"] = (int(rr.group(1)), int(rr.group(2)))
            continue
        if phase == PH_SACCT:
            if line == SACCT_HEAD:
                if out["sacct_head"] or out["sacct"]:
                    out["problems"].append("the sacct header is not the section's first line, once")
                out["sacct_head"] = True
                continue
            f = line.decode("utf-8", "replace").split("|")
            if len(f) == 10 and SACCT_ID.fullmatch(f[0]):
                if not out["sacct_head"]:
                    out["problems"].append("a sacct row before its header")
                out["sacct"].append(f)
                continue
        out["problems"].append(f"an unparsed line: {line[:80]!r}")
    if phase < PH_MANIFEST:
        out["problems"].append("no MANIFEST section")
    if out["end_rc"] is None:
        out["problems"].append("no end line")
    if out["sacct_ids"] is not None and not out["sacct_head"]:
        out["problems"].append("the sacct section has no header")
    return out


def parse_submit(raw: bytes) -> dict:
    """The submit receipt's binding lines, each matched in full: SUBMITTED (the last line, once), the members table,
    the EAV139-LOG pairs, the preflight census, the producer and wrapper lines and the host lines' M. Any line that
    starts with one of these tags but is not its form refuses; other login diagnostics stay opaque."""
    lines = raw.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    else:
        raise Refused("the submit receipt does not end with a newline")
    got = {k: [] for k in SUB_TAGS}
    hosts, launch_pw, n_login = [], [], 0
    for ln in lines:
        if ln.startswith(b"host"):
            h = SUB_HOST.fullmatch(ln)
            if h is None:
                raise Refused(f"a submit host line is not host= start= M= mode=submit: {ln[:80]!r}")
            hosts.append(h.group(1).decode())
            if h.group(2) is not None:
                launch_pw.append(h.group(2).decode())
            else:
                n_login += 1
            continue
        word = SUB_TAG_WORD.match(ln).group(0)
        tag = b'{"preflight"' if ln.startswith(b'{"preflight"') else word if word in SUB_TAGS else None
        if tag is not None:
            mm = SUB_TAGS[tag].fullmatch(ln)
            if mm is None:
                raise Refused(f"a malformed {tag.decode()} line: {ln[:80]!r}")
            got[tag].append(mm)
    subm, tables, pre, plans = got[b"SUBMITTED"], got[b"table"], got[b'{"preflight"'], got[b"plan"]
    if len(subm) != 1 or not lines or SUB_TAGS[b"SUBMITTED"].fullmatch(lines[-1]) is None:
        raise Refused(f"the submit has {len(subm)} SUBMITTED lines, or it is not the last line")
    if len(tables) != 1 or len(pre) != 1 or len(got[b"wrapper"]) != 1 or len(plans) != 1 or len(launch_pw) != 1 \
            or n_login < 1 or SUB_HOST.fullmatch(next(ln for ln in lines if ln.startswith(b"host"))).group(2) is None:
        raise Refused(f"the submit has {len(tables)} table, {len(pre)} preflight, {len(got[b'wrapper'])} wrapper, "
                      f"{len(plans)} plan, {len(launch_pw)} launcher host and {n_login} login host lines (want 1, 1, "
                      "1, 1, 1 first, >0)")
    s = subm[0]
    jobs, first, last, pw, census = int(s.group(1)), s.group(2).decode(), s.group(3).decode(), s.group(4).decode(), \
        s.group(5).decode()
    if launch_pw[0] != pw:
        raise Refused(f"the launcher's host line names PW {launch_pw[0]}, not the SUBMITTED {pw}")
    if not tables[0].group(1).decode().startswith(pw + "/deploy/"):
        raise Refused("the submit's table line is not under its PW's deploy")
    if plans[0].group(1).decode() != f"{pw}/job/plan.json":
        raise Refused("the submit's plan line is not its PW's job/plan.json")
    pairs = [(mm.group(1).decode(), mm.group(3).decode()) for mm in got[b"EAV139-LOG"]]
    pmap = dict(pairs)
    if len(pmap) != len(pairs) or len(set(pmap.values())) != len(pairs) or len(pairs) != jobs or not pairs:
        raise Refused(f"the submit's EAV139-LOG pairs are not {jobs} distinct ids and names")
    ids = [int(i) for i, _ in pairs]
    if (pairs[0][0], pairs[-1][0]) != (first, last) or (min(ids), max(ids)) != (int(first), int(last)):
        raise Refused(f"the submit's first/last ({first}, {last}) are not its EAV139-LOG pairs' ends")
    try:
        pdoc = strict_json(pre[0].group(0))
    except ValueError as exc:
        raise Refused(f"the preflight line is not strict JSON: {exc}") from exc
    if not (isinstance(pdoc, dict) and set(pdoc) == {"preflight", "files", "census", "census_sha256"}
            and pdoc["preflight"] == "OK" and pdoc["census_sha256"] == census and is_int(pdoc["files"])
            and pdoc["files"] > 0 and pdoc["census"] == f"{pw}/census.json"):
        raise Refused("the preflight is not OK of the PW's census.json at the SUBMITTED census, with a file count")
    producers = {}
    for mm in got[b"producer"]:
        k = mm.group(1).decode()
        if k in producers:
            raise Refused(f"two producer lines for {k}")
        producers[k] = (mm.group(2).decode(), mm.group(3).decode(), mm.group(4).decode())
    wr = got[b"wrapper"][0]
    return {"pw": pw, "table_sha": tables[0].group(2).decode(), "pairs": pmap, "order": [i for i, _ in pairs],
            "census": census, "producers": producers, "m": sorted(set(hosts)),
            "wrapper": (wr.group(1).decode(), wr.group(2).decode()), "plan_sha": plans[0].group(2).decode(),
            "census_files": pdoc["files"]}


def load_repo(repo: Path, table_sha: str) -> dict:
    try:
        traw = (repo / MEMBERS).read_bytes()
        rraw = (repo / REFS).read_bytes()
    except OSError as exc:
        raise Refused(f"cannot read the repository inputs: {exc}") from exc
    if sha(traw) != table_sha:
        raise Refused(f"{MEMBERS} is not the table the submit used ({sha(traw)} != {table_sha})")
    try:
        t = strict_json(traw)
    except ValueError as exc:
        raise Refused(f"{MEMBERS}: {exc}") from exc
    refs = {}
    for row in csv.DictReader(io.StringIO(rraw.decode()), delimiter="\t"):
        at = row.get("reference_at")
        if at in refs:
            raise Refused(f"{REFS} lists {at} twice")
        refs[at] = row.get("sha256")
    members = {}
    for x in t.get("members") or ():
        if not (isinstance(x, dict) and isinstance(x.get("name"), str) and re.fullmatch(NAME, x["name"])):
            raise Refused(f"{MEMBERS}: a member name outside {NAME}: {x.get('name') if isinstance(x, dict) else x!r}")
        if x["name"] in members:
            raise Refused(f"{MEMBERS} names {x['name']} twice")
        if x.get("product") != f"{x['name']}.npz":      # a BIND line's <m> IS its product's stem (the consumer maps by it)
            raise Refused(f"{MEMBERS}: {x['name']}'s product {x.get('product')!r} is not <name>.npz")
        members[x["name"]] = x
    return {"t": t, "members": members, "refs": refs, "table_sha": table_sha, "root": repo, "git": {}}


def git(root, *args) -> subprocess.CompletedProcess:
    """``git`` on this checkout's own repository only: no replace refs (``--no-replace-objects``) and no inherited
    ``GIT_*`` variable (GIT_DIR, GIT_OBJECT_DIRECTORY, GIT_ALTERNATE_OBJECT_DIRECTORIES, ... would select another
    object store), no system or global config."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args], capture_output=True, env=env)


def is_commit(root, c: str) -> bool:
    r = git(root, "cat-file", "-t", c)
    return r.returncode == 0 and r.stdout == b"commit\n"


def git_tree(repo: dict, commit: str) -> dict:
    """path -> (mode, blob id) of every entry of the commit's tree (``git ls-tree -r -z``), cached."""
    key = ("tree", commit)
    if key not in repo["git"]:
        r = git(repo["root"], "ls-tree", "-r", "-z", "--full-tree", commit)
        if r.returncode != 0:
            raise Refused(f"no git tree for {commit} in {repo['root']} (rc {r.returncode})")
        tree = {}
        for ent in r.stdout.split(b"\0"):
            if ent:
                meta, rel = ent.split(b"\t", 1)
                mode, typ, oid = meta.decode().split(" ")
                tree[rel.decode()] = (mode, oid if typ == "blob" else None)
        repo["git"][key] = tree
    return repo["git"][key]


def git_blob(repo: dict, commit: str, path: str) -> str | None:
    """sha256 of ``commit:path`` if it is a REGULAR file there (mode 100644 or 100755; a symlink's blob is its target
    name, not the bytes ``read_bytes()`` follows to), else None (cached)."""
    key = ("blob", commit, path)
    if key not in repo["git"]:
        ent = git_tree(repo, commit).get(path)
        val = None
        if ent and ent[0] in ("100644", "100755") and ent[1]:
            r = git(repo["root"], "cat-file", "blob", ent[1])
            val = sha(r.stdout) if r.returncode == 0 else None
        repo["git"][key] = val
    return repo["git"][key]


def git_bytes(repo: dict, commit: str, path: str) -> bytes:
    """The bytes of a regular file at the commit, or Refused."""
    ent = git_tree(repo, commit).get(path)
    if not (ent and ent[0] in ("100644", "100755") and ent[1]):
        raise Refused(f"{path} is not a regular file at {commit}")
    r = git(repo["root"], "cat-file", "blob", ent[1])
    if r.returncode != 0:
        raise Refused(f"cannot read {path} at {commit}")
    return r.stdout


def git_by_basename(repo: dict, commit: str) -> dict:
    """``code_guard``'s lookup at a commit: basename -> the tracked paths of that name (every tree entry, of any mode:
    git ls-files lists a symlink too, so a second entry of the name makes it not unique)."""
    key = ("names", commit)
    if key not in repo["git"]:
        names: dict[str, list[str]] = {}
        for rel in git_tree(repo, commit):
            names.setdefault(rel.rsplit("/", 1)[-1], []).append(rel)
        repo["git"][key] = names
    return repo["git"][key]


class Report:
    def __init__(self):
        self.lines, self.ok = [], {}

    def add(self, crit: str, who: str, ok: bool, detail: str = "") -> bool:
        self.lines.append(f"{'PASS' if ok else 'FAIL'} {crit} {who}" + (f" : {detail}" if detail else ""))
        self.ok.setdefault(who, []).append(ok)
        return ok


def _file(fetch: dict, rel: str):
    """A FILE section's bytes if they hash to its header and equal its MANIFEST row, else (None, why)."""
    hit = fetch["files"].get(rel)
    man = fetch["manifest"].get(rel)
    if hit is None:
        return None, f"no FILE section for {rel}"
    digest, body = hit
    if sha(body) != digest:
        return None, f"{rel}: FILE bytes do not hash to the header digest"
    if man != (digest, len(body)):
        return None, f"{rel}: FILE digest/size is not the MANIFEST row {man}"
    return body, ""


def _digest(fetch: dict, rel: str) -> str | None:
    """rel's MANIFEST sha256, or None (absent, size-only, hard-linked or error)."""
    row = fetch["manifest"].get(rel)
    return row[0] if row and HEX64.fullmatch(row[0]) else None


def _json_lines(body: bytes) -> list:
    """Every log line that is, after JSON whitespace, an object or array opener: strictly parsed from its original
    bytes (None if it does not parse). A result record indented by a space is still a result record."""
    out = []
    for ln in body.split(b"\n"):
        if ln.lstrip(b" \t\r")[:1] in (b"{", b"["):
            try:
                out.append(strict_json(ln))
            except (ValueError, UnicodeDecodeError):
                out.append(None)
    return out


def typed(v, t: str) -> bool:
    if t.endswith("?") and v is None:
        return True
    t = t.rstrip("?")
    return {"str": isinstance(v, str), "int": is_int(v), "num": is_num(v), "obj": isinstance(v, dict)}[t]


def writer_argv(x: dict) -> list[str]:
    """The writer argv split_run_args hands the wrapper: everything after the FIRST ``--`` (ens_capture.py:603)."""
    a = x["argv"]
    return a[a.index("--") + 1:] if "--" in a else []


def concrete(tokens: list[str], out: str) -> list[str]:
    return [out if t == "{OUT}" else t.replace("{OUT}/", out + "/", 1) if t.startswith("{OUT}/") else t
            for t in tokens]


def option(tokens: list[str], opt: str):
    """The value after ``opt`` in the writer argv; None if absent; False if it is given twice or has no value."""
    k = [i for i, t in enumerate(tokens) if t == opt]
    if not k:
        return None
    return tokens[k[0] + 1] if len(k) == 1 and k[0] + 1 < len(tokens) else False


def path_content_ok(pc, x: dict) -> tuple[bool, str]:
    """path_content is exactly the writer's PATH_FIELDS; a field is absent in both exactly when the member's writer argv
    does not name its option; else one path, the argv value, at one digest equal to the member's read of that path."""
    w = x["writer"]
    want = PATH_FIELDS[w]
    if not isinstance(pc, dict) or set(pc) != set(want):
        return False, f"path_content fields {sorted(pc) if isinstance(pc, dict) else pc} != {list(want)}"
    wargv = writer_argv(x)
    byp = {r.get("path"): r.get("sha256") for r in x.get("reads") or () if isinstance(r, dict) and "sha256" in r}
    for f in want:
        e, val = pc[f], option(wargv, PATH_OPTION[f])
        if val is False:
            return False, f"{PATH_OPTION[f]} is given twice or without a value"
        if val is None:
            if not (isinstance(e, dict) and set(e) == {"pass", "why"} and e["pass"] is True
                    and e["why"] == "absent in both"):
                return False, f"{f}: the argv names no {PATH_OPTION[f]}, but the field is not absent in both"
            continue
        if not (isinstance(e, dict) and set(e) == {"pass", "sha256", "remade_sha256", "remade_path", "saved_path"}
                and e["pass"] is True and e["saved_path"] == e["remade_path"] == val
                and isinstance(e["sha256"], str) and HEX64.fullmatch(e["sha256"])
                and e["sha256"] == e["remade_sha256"] == byp.get(val)):
            return False, f"{f} is not {PATH_OPTION[f]}'s path at the member's read digest of it"
    return True, ""


def census_paths(x: dict, census: dict, readset: dict) -> tuple[list | None, str]:
    """The paths ``f0_gates.census_check`` checks for this member, each with the digest the table pins; a staged dir's
    names must each be a read-set file under that dir, at its read-set digest (the caller requires every path
    distinct); or (None, why)."""
    paths = [(x["reference"]["staged"], x["reference"]["sha256"])]
    for r in x.get("reads") or ():
        if r["kind"] in ("staged", "inplace") or (r["kind"] == "indirect" and r.get("opened") is True):
            paths.append((r["path"], r.get("sha256")))
        elif r["kind"] == "staged-dir":
            names = census.get("dirs", {}).get(r["path"])
            if not isinstance(names, list) or len(names) != r.get("files"):
                return None, f"census lists {len(names) if isinstance(names, list) else names} names for a dir of " \
                             f"{r.get('files')}"
            under = {k: v for k, v in readset.items() if k.startswith(r["path"] + "/")}
            miss = [nm for nm in names if f"{r['path']}/{nm}" not in under]
            if miss:            # with the names distinct (the caller) and as many as the table says: the read set's
                return None, f"census names under {r['path']} that are not read-set files there: {miss[:2]}"
            paths += [(f"{r['path']}/{nm}", under.get(f"{r['path']}/{nm}")) for nm in names]
    return paths, ""


def check_member(rep: Report, fetch: dict, repo: dict, sub: dict, census, name: str, job: str | None,
                 packed: int, anchor: dict) -> tuple[bool, dict]:
    x = repo["members"][name]
    w, prod, ref = x["writer"], x["product"], x["reference"]
    pw, d = sub["pw"], f"out-gpu-{name}"
    m = fetch["manifest"]
    pc = (repo["t"].get("producer_commit") or {}).get(x.get("pkey"))
    # R-JOB
    jbad = []
    if job is None:
        jbad.append("not exactly one bound job")
    else:
        rows = [r for r in fetch["sacct"] if SACCT_ID.fullmatch(r[0]).group(1) == job]
        ids = [r[0] for r in rows]
        want = {job, f"{job}.batch", f"{job}.extern", *(f"{job}.{i}" for i in range(packed))}
        if sub["pairs"].get(job) is None:
            jbad.append(f"job {job} is not a submitted pair")
        if len(ids) != len(set(ids)) or set(ids) != want:
            jbad.append(f"job {job} sacct rows are {sorted(ids)}, not {sorted(want)}")
        if any(r[2:4] != ["COMPLETED", "0:0"] for r in rows):
            jbad.append(f"job {job} rows are not all COMPLETED 0:0")
        if not any(r[0] == job and r[1] == sub["pairs"].get(job) for r in rows):
            jbad.append(f"job {job}'s sacct row is not named {sub['pairs'].get(job)}")
    rep.add("R-JOB", name, not jbad, "; ".join(jbad) or f"job {job}")
    # R-STATUS
    body, why = _file(fetch, f"status/member-{POOL}-{name}.rc")
    st = STATUS.fullmatch(body or b"")
    sok = st is not None
    if sok:
        try:
            datetime.datetime.strptime(st.group(1).decode(), "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            sok = False
    rep.add("R-STATUS", name, sok, why or ("" if sok else "not exactly rc=0 end=<a real UTC time>"))
    # R-LOG
    body, why = _file(fetch, f"logs/member-{POOL}-{name}.log")
    lbad = [why] if why else []
    summ = {}
    if body is not None:
        js = _json_lines(body)
        if any(not isinstance(j, dict) for j in js):
            lbad.append("a log line that starts with { is not a strict JSON object")
        js = [j for j in js if isinstance(j, dict)]
        res = [j for j in js if "rc" in j or "out" in j and "census_files" not in j]
        ens = [j for j in js if any(k.startswith("ens_") for k in j)]
        rer = [j for j in js if "rerun" in j and "census_files" not in j]
        sm = [j for j in js if "census_files" in j]
        if len(js) != 4:
            lbad.append(f"{len(js)} JSON lines, not the four of one member run")
        r0 = res[0] if len(res) == 1 else {}
        if not (len(res) == 1 and set(r0) == RESULT_KEYS[w] and is_int(r0.get("rc"), 0) and r0.get("out") == prod
                and all(typed(r0[k], RESULT_TYPES[k]) for k in r0)):
            lbad.append(f"not one {w} result line (its keys and their types, rc int 0, out = the product)")
        e0 = ens[0] if len(ens) == 1 else {}
        if not (len(ens) == 1 and set(e0) == {f"ens_{w}", "writer_rc", "complete", "refused"}
                and e0[f"ens_{w}"] == "PASS" and is_int(e0["writer_rc"], 0) and e0["complete"] == "1/1"
                and e0["refused"] is None):
            lbad.append(f"not one ens_{w} PASS line (writer_rc int 0, complete 1/1, refused null)")
        q = rer[0] if len(rer) == 1 else {}
        if not (len(rer) == 1 and set(q) == {"rerun", "n_checked"} and q["rerun"] == "PASS"
                and is_int(q["n_checked"], 1)):
            lbad.append("not one rerun PASS line (n_checked int 1)")
        summ = sm[0] if len(sm) == 1 else {}
        if not (len(sm) == 1 and set(summ) == SUMMARY_KEYS and is_int(summ["census_files"])
                and summ["member"] == name and summ["pool"] == POOL and summ["out"] == f"{pw}/{d}"
                and summ["rerun"] == "PASS" and summ["rerun_json"] == f"{pw}/rerun-{POOL}-{name}.json"
                and is_int(summ["rerun_rc"], 0) and is_int(summ["run_rc"], 0)):
            lbad.append("not one summary of this member, pool, out dir and rerun file with run_rc and rerun_rc int 0")
    rep.add("R-LOG", name, not lbad, "; ".join(lbad))
    # R-MANIFEST
    stem_rx = rf"RUN-{w}" + (rf"-{re.escape(prod[:-4])}" if w in STEM_HAS_PRODUCT else "") + r"-([0-9]+)-([0-9]+)"
    under = sorted(r for r in m if r.startswith(d + "/"))
    stems = set()
    for r in under:
        g = re.fullmatch(rf"{re.escape(d)}/(?:{SIDE_DIR}/)?({stem_rx})\.(?:done|SHA256SUMS|json)", r)
        if g:
            stems.add((g.group(1), g.group(2)))
    stem = next(iter(stems))[0] if len(stems) == 1 else None
    sjob = next(iter(stems))[1] if len(stems) == 1 else None
    side = f"{prod[:-4]}{SIDE_SUFFIX}"
    rel = {"product": f"{d}/{prod}", "side": f"{d}/{SIDE_DIR}/{side}"}
    if stem:
        rel.update(done=f"{d}/{stem}.done", sums=f"{d}/{stem}.SHA256SUMS", record=f"{d}/{SIDE_DIR}/{stem}.json")
    rel.update(rerun=f"rerun-{POOL}-{name}.json", tsv=f"manifest-{POOL}-{name}.tsv")
    want = {v for k, v in rel.items() if k not in ("rerun", "tsv")}
    mbad = []
    if stem is None:
        mbad.append(f"{len(stems)} run stems")
    elif sjob != job:
        mbad.append(f"the stem's job {sjob} is not the bound job {job}")
    if set(under) != want:
        mbad.append(f"out dir holds {sorted(set(under) - want)} extra, {sorted(want - set(under))} missing")
    nohex = sorted(r for r in want | {rel["rerun"], rel["tsv"]} if r in m and _digest(fetch, r) is None)
    if nohex:
        mbad.append(f"{nohex} not at a sha256")
    for r in (rel["rerun"], rel["tsv"]):
        if r not in m:
            mbad.append(f"no {r}")
    rep.add("R-MANIFEST", name, not mbad, "; ".join(mbad) or stem)
    dig = {k: _digest(fetch, v) for k, v in rel.items()}
    # R-ANCHOR
    rep.add("R-ANCHOR", name, *anchor_ok(fetch, anchor, rel, dig, job, name, pw))
    # R-RERUNFILE
    rr, why = _file(fetch, rel["rerun"])
    mf, why2 = _file(fetch, rel["tsv"])
    mok = mf == f"{prod}\t{ref['sha256']}\n".encode()
    doc = None
    if rr is not None:
        try:
            doc = strict_json(rr)
        except ValueError as exc:
            why = f"rerun is not strict JSON: {exc}"
    rep.add("R-RERUNFILE", name, isinstance(doc, dict) and mok,
            "; ".join(z for z in (why, why2, "" if mok else "the manifest is not <product>\\t<reference>") if z))
    # C-BIND
    ok, detail = cbind(doc, x, repo, dig["product"])
    rep.add("C-BIND", name, ok, detail)
    # the run record (R-INPUT's second half and R-RUN .. R-DONE)
    run = None
    rwhy = "run record not in the fetch" if stem else "no run stem"
    if stem and rel["record"] in fetch["files"]:
        body, rwhy = _file(fetch, rel["record"])
        if body is not None:
            try:
                run = strict_json(body)
            except ValueError as exc:
                rwhy = f"run record is not strict JSON: {exc}"
        if run is not None and not isinstance(run, dict):
            run, rwhy = None, "the run record is not an object"
    # R-INPUT
    ibad = []
    if not isinstance(census, dict):
        ibad.append("no census (see R-FETCH)")
    else:
        paths, cwhy = census_paths(x, census, repo["readset"])
        if paths is None:
            ibad.append(cwhy)
        elif len({p for p, _ in paths}) != len(paths):
            ibad.append(f"the census check names a path twice ({len(paths)} paths, {len({p for p, _ in paths})} "
                        "distinct)")
        else:
            files = census.get("files") or {}
            for p, want_sha in paths:
                c = files.get(p)
                if not (isinstance(c, dict) and c.get("regular") is True and isinstance(c.get("sha256"), str)
                        and HEX64.fullmatch(c["sha256"]) and (want_sha is None or c["sha256"] == want_sha)):
                    ibad.append(f"{p} is not in the census as a regular file at the table's digest")
                    break
            if not (summ and is_int(summ.get("census_files"), len(paths))):
                ibad.append(f"the summary's census_files is not {len(paths)}")
        for r in x.get("reads") or ():
            if r.get("kind") == "repo" and not (isinstance(r.get("sha256"), str)
                                                 and git_blob(repo, repo["m"], r.get("path", "")) == r["sha256"]):
                ibad.append(f"the repo read {r.get('path')} is not a regular file at M at its table digest")
                break
    if run is None:
        ibad.append(rwhy)
    elif not (run.get("input_check") == REPRO_CHECK and run.get("inputs_after") == REPRO_CHECK
              and all(type(v) is bool or type(v) is str for v in (*run["input_check"].values(),
                                                                   *run["inputs_after"].values()))):
        ibad.append("the run record's input checks are not the reproduction mode's, before and after the writer")
    rep.add("R-INPUT", name, not ibad, "; ".join(ibad))
    if run is None:
        for c in ("R-RUN", "R-ARGV", "R-CODE", "R-PRODUCT", "R-DONE"):
            rep.add(c, name, False, rwhy)
        return ok, dig
    # R-RUN
    comp = run.get("complete")
    crow = comp.get("rows") if isinstance(comp, dict) else None
    mo = run.get("module_origins_after")
    checks = {"schema": run.get("schema") == "ensemble-run/1", "verdict": run.get("verdict") == "PASS",
              "mode": run.get("mode") == "reproduction", "definition": run.get("definition") == "135",
              "writer": run.get("writer") == w, "class": run.get("class") == repo["t"].get("class_name"),
              "refused": "refused" in run and run.get("refused") is None,
              "writer_rc": is_int(run.get("writer_rc"), 0),
              "complete": isinstance(comp, dict) and set(comp) == COMPLETE_KEYS and comp["pass"] is True
              and is_int(comp["n_expected"], 1) and is_int(comp["n_pass"], 1) and isinstance(crow, list)
              and len(crow) == 1 and isinstance(crow[0], dict) and set(crow[0]) == COMPLETE_TRUE | {"product", "stop"}
              and crow[0]["product"] == prod and crow[0]["stop"] is False
              and all(crow[0][k] is True for k in COMPLETE_TRUE) and comp["unexpected_products"] == [],
              "job": job is not None and isinstance(run.get("slurm_job"), str) and run["slurm_job"] == job,
              "node": isinstance(run.get("node"), str) and run["node"] != "",
              "producer_repo": pc is not None and run.get("producer_repo") == f"{pw}/deploy/producer-{pc}",
              "module_origins_after": origins_ok(mo, run.get("producer_repo"))}
    bad = [k for k, v in checks.items() if not v]
    rep.add("R-RUN", name, not bad, f"failed: {bad}" if bad else f"definition 135, job {job}")
    # R-ARGV
    want_argv = concrete(writer_argv(x), f"{pw}/{d}")
    aok = bool(want_argv) and run.get("writer_argv") == want_argv
    rep.add("R-ARGV", name, aok, "" if aok else "writer_argv is not the table argv after its first -- (PROVISIONAL)")
    # R-CODE
    rep.add("R-CODE", name, *code_ok(run, x, repo, sub, pc))
    # R-PRODUCT
    sf = run.get("side_files")
    s0 = sf[0] if isinstance(sf, list) and len(sf) == 1 and isinstance(sf[0], dict) else {}
    pok = (bool(s0) and s0.get("product") == prod and dig["product"] is not None
           and s0.get("product_sha256") == dig["product"] and s0.get("side") == side
           and dig["side"] is not None and s0.get("side_sha256") == dig["side"])
    rep.add("R-PRODUCT", name, pok, "" if pok else "the side row is not the product and its union npz at their "
                                                  "MANIFEST digests")
    # R-DONE
    rep.add("R-DONE", name, *done_ok(fetch, rel, dig, stem, prod, side))
    return ok, dig


def origins_ok(mo, producer_repo) -> bool:
    """ens_capture.origins_after's passing record: every key, no module from outside the producer, every origin
    tracked and pinned, each origin a file under the run's producer_repo, one per module counted."""
    if not (isinstance(mo, dict) and set(mo) == ORIGINS_KEYS and mo["pass"] is True and mo["not_from_producer"] == {}
            and mo["tracked"] == {"pass": True, "not_tracked_or_pinned": {}} and is_int(mo["n_modules"])
            and isinstance(mo["origins"], dict) and len(mo["origins"]) == mo["n_modules"] > 0
            and isinstance(producer_repo, str) and producer_repo):
        return False
    return all(isinstance(k, str) and isinstance(v, str) and v.startswith(producer_repo + "/")
               for k, v in mo["origins"].items())


def anchor_ok(fetch: dict, anchor: dict, rel: dict, dig: dict, job, name: str, pw: str) -> tuple[bool, str]:
    """The member's bound files at the anchor fetch's MANIFEST digests (the earlier, independently pinned fetch of the
    same PW), and the bound job's own end-of-job hash lines (``<sha256>  <PW>/<path>``) for the product, done marker,
    SHA256SUMS, rerun and manifest at those same digests, each listed exactly once."""
    keys = ("product", "side", "record", "done", "sums", "rerun", "tsv")
    if any(k not in rel for k in keys):
        return False, "no run stem"
    am = anchor["manifest"]
    diff = [k for k in keys if dig[k] is None or am.get(rel[k], (None,))[0] != dig[k]]
    if diff:
        return False, f"{diff} are not at the anchor fetch's MANIFEST digests"
    jn = next((jname for jid, jname, _ in fetch["bound"] if jid == job), None)
    body, why = _file(fetch, f"logs/{jn}_{job}.out") if jn else (None, "no bound job")
    if body is None:
        return False, f"the bound job's stdout: {why}"
    seen = {}
    for ln in body.split(b"\n"):
        mm = re.fullmatch(rb"([0-9a-f]{64})  (/\S+)", ln)
        if mm:
            seen.setdefault(mm.group(2).decode(), []).append(mm.group(1).decode())
    jbad = [k for k in ("product", "done", "sums", "rerun", "tsv") if seen.get(f"{pw}/{rel[k]}") != [dig[k]]]
    if jbad:
        return False, f"{jbad} are not listed once at their digests in the job's stdout"
    return True, f"7 digests at the anchor; 5 in job {job}'s stdout"


def code_ok(run: dict, x: dict, repo: dict, sub: dict, pc) -> tuple[bool, str]:
    cs = run.get("code_sha256")
    w = x["writer"]
    mc = sub["m"][0] if len(sub["m"]) == 1 else None
    wrapper = x.get("wrapper", "")
    own = {**WRAPPER_CODE, wrapper.rsplit("/", 1)[-1]: wrapper}
    if not (isinstance(cs, dict) and set(cs) == set(own)
            and all(isinstance(v, str) and HEX64.fullmatch(v) for v in cs.values())):
        return False, f"code_sha256's keys are not exactly {sorted(own)}, each a digest"
    for k, path in own.items():
        if mc is None or cs.get(k) is None or cs[k] != git_blob(repo, mc, path):
            return False, f"code_sha256[{k}] is not {path} at the deploy M"
    g = run.get("code_guard")
    rows = g.get("rows") if isinstance(g, dict) else None
    if not (isinstance(g, dict) and set(g) == {"pass", "rows"} and g["pass"] is True and isinstance(rows, list)
            and len(rows) == 1 and isinstance(rows[0], dict) and set(rows[0]) == GUARD_ROW_KEYS):
        return False, "the code guard is not one passing row of code_guard's form"
    r = rows[0]
    cref = option(x["argv"][:x["argv"].index("--")] if "--" in x["argv"] else [], "--code-reference")
    files = r["files"]
    if not (isinstance(cref, str) and cref == x["reference"]["staged"] and r["reference"] == cref.rsplit("/", 1)[-1]):
        return False, "the guard row is not the member's --code-reference (its staged reference)"
    if not (r["pass"] is True and r["differ"] == {} and isinstance(files, dict) and files
            and is_int(r["n_files"], len(files))
            and all(isinstance(k, str) and isinstance(v, str) and HEX64.fullmatch(v) for k, v in files.items())):
        return False, "the guard row did not pass one non-empty file map (n_files, differ empty)"
    if pc is None:
        return False, f"no producer commit for pkey {x.get('pkey')}"
    grp = repo["groups"].get(x.get("pkey"))
    if not (isinstance(grp, dict) and grp.get("producer_commit") == pc and x["name"] in (grp.get("members") or ())
            and files == grp.get("files")):
        return False, (f"the guard's file map is not group {x.get('pkey')}'s whole reference code record "
                       "(f0-producers.json at M), or the group is not this member's at this commit")
    names = git_by_basename(repo, pc)
    for k, v in sorted(files.items()):
        hits = names.get(k.rsplit(":", 1)[-1], [])
        if len(hits) != 1 or git_blob(repo, pc, hits[0]) != v:
            return False, f"guard file {k} is not the unique blob of its basename at the producer {pc[:12]}"
    return True, f"{len(files)} producer files at {pc[:12]}; wrapper code at M"


def done_ok(fetch: dict, rel: dict, dig: dict, stem, prod: str, side: str) -> tuple[bool, str]:
    if not stem:
        return False, "no run stem"
    dbody, why = _file(fetch, rel["done"])
    if dbody is None:
        return False, why
    sbody, why = _file(fetch, rel["sums"])
    if sbody is None:
        return False, why
    try:
        done = strict_json(dbody)
    except ValueError as exc:
        return False, f"the done marker is not strict JSON: {exc}"
    rec_name = f"{SIDE_DIR}/{stem}.json"
    products = {prod: dig["product"], f"{SIDE_DIR}/{side}": dig["side"], rec_name: dig["record"]}
    if any(v is None for v in products.values()):
        return False, "the product, side file or run record has no MANIFEST sha256"
    sums = "".join(f"{v}  {k}\n" for k, v in sorted(products.items())).encode()
    if sbody != sums:
        return False, "the SHA256SUMS is not exactly the product, side file and run record at their MANIFEST digests"
    if not (isinstance(done, dict) and set(done) == DONE_KEYS and done["schema"] == "ensemble-capture/1"
            and done["verdict"] == "PASS" and done["products"] == products
            and done["sha256sums"] == f"{stem}.SHA256SUMS" and done["sha256sums_sha256"] == dig["sums"]
            and done["run_record"] == rec_name):
        return False, "the done marker is not ensemble-capture/1 PASS of these three digests and this SHA256SUMS"
    return True, stem


def cbind(doc, x: dict, repo: dict, product_sha) -> tuple[bool, str]:
    """C-BIND for one member's ensemble-rerun/1 (ENSEMBLE-DECLARATION.md §5; check_ms135_validation.cbind's form), with
    every key set and type exact."""
    prod, ref, w = x["product"], x["reference"], x["writer"]
    if not isinstance(doc, dict):
        return False, "no readable rerun-check"
    rows = doc.get("rows")
    r = rows[0] if isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict) else {}
    arrays = r.get("arrays")
    remade = r.get("remade_sha256")
    pok, pwhy = path_content_ok(r.get("path_content"), x)
    checks = {
        "keys": set(doc) == RERUN_KEYS and set(r) == ROW_KEYS,
        "schema": doc.get("schema") == "ensemble-rerun/1", "pass": doc.get("pass") is True,
        "n_checked": is_int(doc.get("n_checked"), 1),
        "member_set": doc.get("member_set") == {"missing": [], "extra": []},
        "one row of the product": bool(r) and r.get("product") == prod, "row pass": r.get("pass") is True,
        "members_equal": r.get("members_equal") is True,
        "arrays": isinstance(arrays, dict) and set(arrays) == ARRAYS[w] and all(v is True for v in arrays.values()),
        "meta": r.get("meta_equal_minus_per_run") is True and r.get("per_run_presence_differs") == [],
        "path_content": pok,
        "a3": r.get("a3") == {},
        "remade": isinstance(remade, str) and HEX64.fullmatch(remade) is not None and product_sha is not None
        and remade == product_sha,
        "saved": isinstance(ref.get("sha256"), str) and r.get("saved_sha256") == ref["sha256"]
        == repo["refs"].get(ref.get("staged")),
    }
    bad = [k for k, v in checks.items() if not v]
    return not bad, (f"failed: {bad}" + (f" ({pwhy})" if pwhy else "") if bad
                     else f"{prod} vs reference {ref['sha256'][:12]}")


def sbatch_lines(body: bytes | None, pw: str) -> tuple[dict | None, str]:
    """logs/sbatch-lines.txt -> {job name: (M, producer commit, pool, members)}: each line is the login's sbatch argv,
    ``... -J <name> -o <PW>/logs/%x_%j.out <PW>/job/sbatch_f0_pack.sh <PW> <M> <producer> gpu <member>...``."""
    if body is None:
        return None, "no sbatch-lines.txt"
    out = {}
    for ln in body.decode("utf-8", "replace").splitlines():
        t = ln.split(" ")
        if t.count("-J") != 1:
            return None, "a sbatch line without one -J"
        k = t.index("-J")
        tail = t[k:]
        if not (len(tail) >= 10 and JOB_RX.fullmatch(tail[1]) and tail[2] == "-o" and tail[3] == f"{pw}/logs/%x_%j.out"
                and tail[4] == f"{pw}/job/sbatch_f0_pack.sh" and tail[5] == pw and HEX40.fullmatch(tail[6])
                and HEX40.fullmatch(tail[7]) and tail[8] == POOL
                and all(re.fullmatch(NAME, mm) for mm in tail[9:])):
            return None, f"a sbatch line not of the pack form: {ln[:60]!r}"
        if tail[1] in out:
            return None, f"{tail[1]} has two sbatch lines"
        out[tail[1]] = (tail[6], tail[7], tail[8], tail[9:])
    return out, ""


def load_at_m(repo: dict, m: str) -> None:
    """The producer groups (f0-producers.json) and the read set (f0-read-set.tsv) as committed at the deploy M."""
    try:
        pdoc = strict_json(git_bytes(repo, m, PRODUCERS))
        groups = pdoc["groups"]
        assert pdoc.get("schema") == "f0-producers/2" and isinstance(groups, dict)
    except (ValueError, KeyError, TypeError, AssertionError) as exc:
        raise Refused(f"{PRODUCERS} at M is not an f0-producers/2: {exc!r}") from exc
    rs = {}
    rows = list(csv.reader(io.StringIO(git_bytes(repo, m, READSET).decode()), delimiter="\t"))
    if not rows or rows[0] != ["protected_original", "read_from", "sha256", "bytes"]:
        raise Refused(f"{READSET} at M has not its header")
    for row in rows[1:]:
        if len(row) != 4 or not HEX64.fullmatch(row[2]) or row[1] in rs:
            raise Refused(f"{READSET} at M: a row that is not four fields, a digest, once")
        rs[row[1]] = row[2]
    repo["groups"], repo["readset"], repo["m"] = groups, rs, m


def rebuild_plan(repo: dict) -> bytes:
    """job/plan.json as login_f0.sh wrote it in submit mode: ``f0_gates.py production``'s print of
    ``json.dumps(production_lines(table, params), indent=1, sort_keys=True)``, run here from f0_gates.py's bytes at M on
    the pinned table and the params at M (the caller compares its digest with the submit's ``plan`` line)."""
    mod = types.ModuleType("f0_gates_at_m")
    mod.__file__ = f"{repo['m']}:{GATES_PY}"
    try:
        exec(compile(git_bytes(repo, repo["m"], GATES_PY), mod.__file__, "exec"), mod.__dict__)
        params = strict_json(git_bytes(repo, repo["m"], PARAMS))
        return (json.dumps(mod.production_lines(repo["t"], params), indent=1, sort_keys=True) + "\n").encode()
    except Refused:
        raise
    except Exception as exc:                # a plan that cannot be rebuilt: R-ROSTER fails, with why
        return f"REBUILD-FAILED {type(exc).__name__}: {exc}".encode()


def plan_ok(sub: dict, fetch: dict, repo: dict, sl_body, jt_body) -> str:
    """The plan rebuilt at M is the submit's (its sha256), and the fetched job/jobs.tsv, logs/sbatch-lines.txt, the
    submitted job names and every BOUND line are exactly that plan's: jobs.tsv its ``<NNN> <name> <class> <pkey>``
    rows in order, sbatch-lines.txt each line's argv after ``sbatch`` with {PW} and {M} filled, space-joined, in
    order (login_f0.sh fill), and the EAV139-LOG names its names in order."""
    b = rebuild_plan(repo)
    if sha(b) != sub["plan_sha"]:
        return f"the plan rebuilt at M is not the submit's plan ({b[:60]!r})"
    lines = json.loads(b)["lines"]
    m = repo["m"]
    want_jt = "".join(f"{k:03d}\t{x['name']}\t{x['class']}\t{x['pkey']}\n" for k, x in enumerate(lines)).encode()
    if jt_body != want_jt:
        return "job/jobs.tsv is not the plan's rows, in order"
    fill = [" ".join(w.replace("{PW}", sub["pw"]).replace("{M}", m) for w in x["argv"][1:]) for x in lines]
    if sl_body != "".join(f + "\n" for f in fill).encode():
        return "logs/sbatch-lines.txt is not the plan's argv lines (after sbatch, {PW} and {M} filled), in order"
    if [sub["pairs"][i] for i in sub["order"]] != [x["name"] for x in lines]:
        return "the submitted job names are not the plan's, in order"
    return ""                   # each BOUND line is its job's sbatch line's members (R-ROSTER, below), so the plan's


def check(fetch_dir: Path, fetch_pin: str, submit_dir: Path, submit_pin: str, repo_root: Path, anchor_dir: Path,
          anchor_pin: str) -> tuple[int, list]:
    try:
        raw = (fetch_dir / "s.out").read_bytes()
        rc_txt = (fetch_dir / "s-rc.txt").read_bytes()
        sraw = (submit_dir / "s.out").read_bytes()
        araw = (anchor_dir / "s.out").read_bytes()
    except OSError as exc:
        raise Refused(f"cannot read a receipt: {exc}") from exc
    if sha(raw) != fetch_pin:
        raise Refused(f"the fetch s.out is {sha(raw)}, not the pinned {fetch_pin}")
    if sha(sraw) != submit_pin:
        raise Refused(f"the submit s.out is {sha(sraw)}, not the pinned {submit_pin}")
    if sha(araw) != anchor_pin:
        raise Refused(f"the anchor fetch s.out is {sha(araw)}, not the pinned {anchor_pin}")
    sub = parse_submit(sraw)
    repo = load_repo(repo_root, sub["table_sha"])
    for c in sorted({*sub["m"], *(repo["t"].get("producer_commit") or {}).values()}):
        if not is_commit(repo_root, c):     # R-CODE could only fail, never be checked: no verdict
            raise Refused(f"commit {c} (the deploy M or a producer) is not a commit in {repo_root}'s object store")
    if len(sub["m"]) != 1:
        raise Refused(f"the submit's host lines name {len(sub['m'])} deploy commits")
    load_at_m(repo, sub["m"][0])
    fetch = parse_fetch(raw)
    anchor = parse_fetch(araw)
    if anchor["problems"] or anchor["pw"] != sub["pw"] or not anchor["manifest"]:
        raise Refused(f"the anchor fetch is not a readable fetch of the submit's PW: {anchor['problems'][:2]}")
    rep = Report()
    head = [f"fetch {fetch_dir}/s.out sha256={sha(raw)} bytes={len(raw)}",
            f"anchor {anchor_dir}/s.out sha256={sha(araw)} MANIFEST rows={len(anchor['manifest'])}",
            f"submit {submit_dir}/s.out sha256={sha(sraw)} PW={sub['pw']} jobs={len(sub['pairs'])}",
            f"members {MEMBERS} sha256={repo['table_sha']} (= the submit's table line) members={len(repo['members'])}",
            f"references {REFS} sha256={sha((repo_root / REFS).read_bytes())} rows={len(repo['refs'])}"]
    t, names = repo["t"], set(repo["members"])
    bound_ids = [jid for jid, _, _ in fetch["bound"]]
    bound_job = {jid: jn for jid, jn, _ in fetch["bound"]}
    owners = {}
    for jid, _, mems in fetch["bound"]:
        for mm in mems:
            owners.setdefault(mm, []).append(jid)
    # R-FETCH
    jpairs = None
    if fetch["jobids"] is not None:
        jp = [ln.split(" ", 1) for ln in fetch["jobids"]]
        jpairs = [(a[0], a[1]) for a in jp if len(a) == 2]
        if len(jpairs) != len(jp):
            jpairs = None
    fbad = []
    if rc_txt.strip() != b"0":
        fbad.append(f"rc file {rc_txt.strip()!r}")
    if fetch["end_rc"] != 0:
        fbad.append(f"end rc {fetch['end_rc']}")
    for k in ("errors", "skipped", "problems"):
        if fetch[k]:
            fbad.append(f"{len(fetch[k])} {k}: {fetch[k][:2]}")
    if fetch["pw"] != sub["pw"]:
        fbad.append(f"fetch PW {fetch['pw']} is not the submit's")
    if jpairs != [(i, sub["pairs"][i]) for i in sub["order"]]:
        fbad.append("jobids.txt is not exactly the submit's EAV139-LOG pairs, in order")
    if fetch["jobids_raw"] is None or fetch["manifest"].get("jobids.txt") != (fetch["jobids_raw"][0],
                                                                             len(fetch["jobids_raw"][1])):
        fbad.append("jobids.txt's printed digest and size are not its MANIFEST row")
    if fetch["sacct_ids"] != bound_ids:
        fbad.append("the sacct line is not exactly the bound ids, in order")
    if {SACCT_ID.fullmatch(r[0]).group(1) for r in fetch["sacct"]} != set(bound_ids):
        fbad.append("the sacct rows are not exactly the bound jobs'")
    mem_of_file = {}
    for rel in fetch["file_order"]:
        body, why = _file(fetch, rel)
        if body is None:
            fbad.append(why)
            break
        jm, mm, rm = JOB_FILE.fullmatch(rel), MEMBER_FILE.fullmatch(rel), RR_FILE.fullmatch(rel)
        if NOT_PLAIN.search(rel):
            okf = False
        elif jm:
            okf = (bound_job.get(jm.group(2)) == jm.group(1)) if jm.group(1) else jm.group(3) in bound_job
        elif mm or rm:
            who = next(g for g in (mm or rm).groups() if g)
            okf = who in names and owners.get(f"{POOL}:{who}") is not None
            mem_of_file[rel] = who
        else:
            okf = rel in LOGIN_FILES
        if not okf:
            fbad.append(f"FILE {rel} is not a path fetch_f0.sh prints for a bound job or member")
            break
    census = None
    cs_body, _ = _file(fetch, "census.sha256")
    cj_body, _ = _file(fetch, "census.json")
    if cs_body != f"{sub['census']}\n".encode() or cj_body is None or sha(cj_body) != sub["census"]:
        fbad.append("census.sha256 and census.json are not the submit's census")
    else:
        try:
            census = strict_json(cj_body)
        except ValueError as exc:
            fbad.append(f"census.json is not strict JSON: {exc}")
        if not (isinstance(census, dict) and census.get("schema") == "f0-census/1"
                and isinstance(census.get("files"), dict) and len(census["files"]) == sub["census_files"]):
            census = None
            fbad.append("census.json is not an f0-census/1 of the preflight's file count")
    rep.add("R-FETCH", "run", not fbad, "; ".join(fbad) or f"rc 0, {len(sub['pairs'])} jobs")
    # R-ROSTER
    bound_names = {mm.split(":", 1)[1] for mm in owners if mm.startswith(POOL + ":")}
    other_pool = sorted(mm for mm in owners if not mm.startswith(POOL + ":"))
    multi = sorted(mm for mm, js in owners.items() if len(js) != 1)
    csum = sum(c.get("n_members", 0) for c in (t.get("classes") or {}).values())
    rbad = []
    if csum != len(names) or len(t.get("members") or ()) != len(names):
        rbad.append(f"class counts sum {csum}, members {len(t.get('members') or ())}, distinct {len(names)}")
    if bound_names != names:
        rbad.append(f"bound members {len(bound_names)}: {len(names - bound_names)} missing, "
                    f"{len(bound_names - names)} not in the roster")
    if other_pool or multi:
        rbad.append(f"{len(other_pool)} members of another pool, {len(multi)} bound to more than one job")
    if bound_job != sub["pairs"] or len(bound_job) != len(fetch["bound"]) or \
            any(not JOB_RX.fullmatch(v) for v in bound_job.values()):
        rbad.append("the bound jobs are not exactly the submit's pairs, once each")
    sl, swhy = sbatch_lines(_file(fetch, "logs/sbatch-lines.txt")[0], sub["pw"])
    jt, _ = _file(fetch, "job/jobs.tsv")
    jrows = {}                  # login_f0.sh:419-421: "%03d\t<name>\t<class>\t<pkey>", one row per job, in order
    for ln in (jt or b"").decode("utf-8", "replace").splitlines():
        f = ln.split("\t")
        if len(f) != 4 or not JOB_RX.fullmatch(f[1]) or f[1][-3:] != f[0] or f[1] in jrows:
            jrows = None
            break
        jrows[f[1]] = (f[2], f[3])
    pcmap = t.get("producer_commit") or {}
    pbad = plan_ok(sub, fetch, repo, _file(fetch, "logs/sbatch-lines.txt")[0], jt)
    if pbad:
        rbad.append(pbad)
    if sl is None:
        rbad.append(swhy)
    elif set(sl) != set(sub["pairs"].values()) or jrows is None or set(jrows) != set(sl):
        rbad.append("sbatch-lines.txt and job/jobs.tsv are not one line per submitted job")
    else:
        for jid, jn, mems in fetch["bound"]:
            ms = [mm.split(":", 1)[1] for mm in mems]
            mc, spc, pool, smems = sl.get(jn, (None, None, None, None))
            xs = [repo["members"][q] for q in ms if q in repo["members"]]
            cp = {(q.get("class"), q.get("pkey")) for q in xs}
            if smems != ms or mc != (sub["m"][0] if len(sub["m"]) == 1 else None) or pool != POOL \
                    or len(xs) != len(ms) or len(cp) != 1 or jrows is None or jrows.get(jn) != next(iter(cp)) \
                    or pcmap.get(next(iter(cp))[1]) != spc:
                rbad.append(f"job {jid} {jn}: its members, M, producer or pkeys are not its sbatch line's and "
                            "jobs.tsv row's")
                break
    rep.add("R-ROSTER", "run", not rbad, "; ".join(rbad) or f"{len(names)} members, {len(bound_job)} jobs")
    # R-DEPLOY
    dbad = []
    if set(sub["producers"]) != set(pcmap) or any(
            sub["producers"][k] != (pcmap[k], "[]", pcmap[k]) for k in pcmap):
        dbad.append("the submit's producer lines are not the table's producer_commit map, each clean at its commit")
    if len(sub["m"]) != 1 or sub["wrapper"] != ("[]", sub["m"][0]):
        dbad.append(f"the host lines' M {sub['m']} and the wrapper line {sub['wrapper']} are not one clean M")
    rep.add("R-DEPLOY", "run", not dbad, "; ".join(dbad) or f"M {sub['m'][0][:12]}, {len(pcmap)} producers")
    # R-RUNREC
    rr_files = [r for r in fetch["file_order"] if RR_FILE.fullmatch(r)]
    rr_bytes = sum(len(fetch["files"][r][1]) for r in rr_files)
    if fetch["runrec"] is None:
        rrok, rrwhy = False, (f"no RUN RECORDS v2 line, and {len(rr_files)} run-record FILE sections" if rr_files
                              else "a legacy fetch: no RUN RECORDS v2 line")
    else:
        rrok = (fetch["runrec"] == (len(rr_files), rr_bytes) and len(rr_files) == 3 * len(names)
                and all(len(fetch["files"][r][1]) < RR_CAP for r in rr_files))
        rrwhy = "" if rrok else (f"RUN RECORDS says {fetch['runrec']}; printed {len(rr_files)} files, {rr_bytes} bytes; "
                                 f"want {3 * len(names)} files, each under {RR_CAP} bytes")
    rep.add("R-RUNREC", "run", rrok, rrwhy or f"{len(rr_files)} files, {rr_bytes} bytes")
    n_bind = 0
    binds = []
    for name in sorted(names):
        js = owners.get(f"{POOL}:{name}") or []
        job = js[0] if len(js) == 1 else None
        packed = len(next((mems for jid, _, mems in fetch["bound"] if jid == job), []))
        ok, dig = check_member(rep, fetch, repo, sub, census, name, job, packed, anchor)
        n_bind += ok
        binds.append(f"BIND {name} " + " ".join(f"{k}={dig.get(k) or '-'}" for k in
                                                ("product", "side", "record", "done", "sums", "rerun", "tsv")))
    class_ok = n_bind == len(names) and len(names) > 0
    out = head + rep.lines
    out.append(f"{'PASS' if class_ok else 'FAIL'} C-BIND-CLASS run : {n_bind}/{len(names)} roster members PASS C-BIND")
    out += binds
    verdict = class_ok and all(rep.ok["run"])
    n_pass = 0
    for name in sorted(names):
        v = all(rep.ok[name])
        n_pass += v
        verdict &= v
        out.append(f"MEMBER {name} {'PASS' if v else 'FAIL'} ({sum(rep.ok[name])}/{len(rep.ok[name])} criteria)")
    failed = {}
    for ln in rep.lines:
        if ln.startswith("FAIL "):
            c = ln.split(" ", 2)[1]
            failed[c] = failed.get(c, 0) + 1
    out.append("FAILED criteria: " + (", ".join(f"{k} {v}" for k, v in sorted(failed.items())) or "none"))
    out.append(f"VERDICT {'PASS' if verdict else 'FAIL'} ({n_pass}/{len(names)} members; R-FETCH, R-ROSTER, R-DEPLOY, "
               f"R-RUNREC, C-BIND-CLASS)")
    out.append(f"GATE-RESULT code={sha(Path(__file__).read_bytes())} fetch={sha(raw)} submit={sha(sraw)} "
               f"anchor={sha(araw)} "
               f"bind={sha(''.join(b + chr(10) for b in binds).encode())} "
               f"verdict={'PASS' if verdict else 'FAIL'}")
    return (0 if verdict else 1), out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="f0_preverdict.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", type=Path, required=True, help="the committed production fetch receipt directory")
    ap.add_argument("--expect-fetch-sha256", required=True)
    ap.add_argument("--submit", type=Path, required=True, help="the committed production submit receipt directory")
    ap.add_argument("--expect-submit-sha256", required=True)
    ap.add_argument("--anchor-fetch", type=Path, required=True,
                    help="the earlier committed production fetch receipt directory of the same PW (the anchor)")
    ap.add_argument("--expect-anchor-sha256", required=True)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[8])
    o = ap.parse_args(argv)
    for pin in (o.expect_fetch_sha256, o.expect_submit_sha256, o.expect_anchor_sha256):
        if not HEX64.fullmatch(pin):
            print(f"REFUSED a pin that is not 64 lowercase hex: {pin!r}")
            return 2
    try:
        rc, lines = check(o.fetch, o.expect_fetch_sha256, o.submit, o.expect_submit_sha256, o.repo, o.anchor_fetch,
                          o.expect_anchor_sha256)
    except Refused as exc:
        print(f"REFUSED {exc}")
        return 2
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
