#!/usr/bin/env python3
"""L06 login-gate replay kit (C6 testkit): run a package's REAL login script locally, gate by gate.

The login runs unmodified except for the absolute live roots (``/pscratch/``, ``/global/``), which are re-rooted
under a private temporary directory (every site counted against the spec). It runs on bash >= 4 as
``bash -x -s <argv>`` with the script on stdin, as the connect sends it. The environment is ``env -i`` plus the
committed NERSC login stub (env-stub-nersc-login.json, L05). Recording stubs that come first on PATH answer the live
commands:

* squeue, sacct, iris and lfs answer from the stub file or the spec, and an unmatched call exits 97 (UNANSWERED);
* sbatch, scontrol, scancel and squeue -j emulate Slurm from the sbatch argv, or are terminal (``"slurm": "terminal"``);
* hsi, htar, srun and salloc are always terminal;
* git passes through, except that the GitHub URL is replaced by a local bare repo whose heads mirror origin/* (the
  objects come from the repo through alternates), so producer commits off main resolve as they do on GitHub;
* the login's python (PYL) passes through to a host python, except for argv the spec answers (live data: staged
  inputs, the HPSS tape). For calls the spec lists under "unroot", the private root is stripped from argv first
  (logged PASSTHRU-UNROOTED), only from arguments EQUAL to the rule's "args": for committed code that compares an
  argument textually with committed /pscratch paths.

Every stub call is logged with argv and the watched environment variables it received.

Gates are found statically, as every ``stop`` call and every inline ``echo "STOP``. The spec, which is pinned to the
login's sha256, must classify every gate:

* C: depends only on committed bytes at M and the GO's arguments;
* S: live state, whose logic runs locally on a stub answer or a planted fixture;
* L: live state the replay cannot run, because a stub answers it wholesale or it is terminal.

An unclassified gate, a spec for other bytes, or a rewrite count that differs from the spec REFUSES (exit 2).
xtrace (PS4 carries LINENO, FUNCNAME and BASH_LINENO, on a private fd) gives the lines that ran and the gate that
stopped. Verdicts:

* COMPLETE: the login printed SUBMITTED and exited 0.
* STOPPED-LIVE: the stop is at an L gate, or follows an UNANSWERED or terminal stub call.
* FAIL: a stop at a C gate; a stop at an S gate whose stub answered; an exit without STOP; a watched variable that
  reached a call the spec forbids; or a timeout.

``--expect VERDICT[@L<line>]`` turns an expected outcome into exit 0 for the planted cases. The exit code is 0 for an
expected outcome (or COMPLETE/STOPPED-LIVE without --expect), 1 for any other verdict and 2 for a refusal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

KIT = os.path.dirname(os.path.abspath(__file__))
URL = "https://github.com/josephbaileyy/MINERvA-OmniFold"
ANSWERED_CMDS = ("squeue", "sacct", "iris", "lfs")
SLURM_CMDS = ("sbatch", "scontrol", "scancel")
TERMINAL_CMDS = ("hsi", "htar", "srun", "salloc", "module", "ml")
ROOTS = ("/pscratch/", "/global/")
ROOT_RE = {r: re.compile(r"(?<![\w./-])" + re.escape(r)) for r in ROOTS}
GATE_RE = re.compile(r"""(?:^|\|\||&&|;|\{|\bthen\b|\belse\b|\bdo\b)\s*stop\b|echo\s+["']STOP\b""")
PS4 = "+@${LINENO}@${FUNCNAME[0]:-main}@${BASH_LINENO[0]}@ "
TRACE_RE = re.compile(r"^\++@(\d+)@([^@]*)@(\d*)@ (.*)$")
XFD = 77


class Refused(Exception):
    """The replay cannot be set up faithfully; nothing was judged."""


def rd(path: str, mode: str = "r"):
    with open(path, mode) as f:
        return f.read()


def wr(path: str, data) -> None:
    with open(path, "wb" if isinstance(data, bytes) else "w") as f:
        f.write(data)


def jload(path: str):
    return json.loads(rd(path))


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw).stdout


# --------------------------------------------------------------------------- static gate scan
def quoted_starts(lines: list[str]) -> list[bool]:
    """For each line, whether it begins inside a quote opened on an earlier line ('...', $'...' or "...").

    xtrace gives a multi-line command the LINENO of its first line, so a gate whose command opens a quote (a
    `python -c '...'` body) must span back to it. Heredoc bodies are skipped; a `#` that starts a word ends the line.
    """
    out, st, here = [], "N", None
    for raw in lines:
        out.append(st != "N")
        if here is not None:
            if raw == here:
                here = None
            continue
        i, n = 0, len(raw)
        while i < n:
            c = raw[i]
            if st == "S":
                st = "N" if c == "'" else st
            elif st in ("A", "D"):
                if c == "\\":
                    i += 1
                elif c == ("'" if st == "A" else '"'):
                    st = "N"
            elif c == "\\":
                i += 1
            elif c == "'":
                st = "A" if i and raw[i - 1] == "$" else "S"
            elif c == '"':
                st = "D"
            elif c == "#" and (i == 0 or raw[i - 1] in " \t;|&("):
                break
            i += 1
        m = re.search(r"<<-?\s*'?\"?([A-Za-z_][A-Za-z0-9_]*)'?\"?\s*$", raw)
        if st == "N" and m and "<<<" not in raw:
            here = m.group(1)
    return out


def scan_gates(text: str) -> list[dict]:
    """Every gate line (1-based) with its span: the line, extended up over backslash continuations and over lines
    that begin inside a multi-line quote, to the line xtrace reports."""
    lines = text.split("\n")
    inq = quoted_starts(lines)
    in_here = None
    gates = []
    for i, raw in enumerate(lines, 1):
        if in_here is not None:
            if raw == in_here:
                in_here = None
            continue
        m = re.search(r"<<-?\s*'?\"?([A-Za-z_][A-Za-z0-9_]*)'?\"?\s*$", raw)
        code = raw.split(" #", 1)[0] if not raw.lstrip().startswith("#") else ""
        if code and GATE_RE.search(code) and not re.match(r"\s*stop\(\)", code):
            s = i
            while s > 1 and (lines[s - 2].rstrip().endswith("\\") or inq[s - 1]):
                s -= 1
            gates.append({"line": i, "span": [s, i], "text": raw.strip()[:160]})
        if m and "<<<" not in raw:
            in_here = m.group(1)
    return gates


# --------------------------------------------------------------------------- the private world
def write_exec(path: str, body: str) -> None:
    with open(path, "w") as f:
        f.write(body)
    os.chmod(path, 0o755)


STUB = r'''#!{py} -I
import json, os, re, sys, time
NAME = {name!r}; CFG = {cfg!r}
cfg = json.load(open(CFG))
argv = sys.argv[1:]
rec = {{"cmd": NAME, "argv": argv, "t": time.time(),
        "env": {{k: os.environ[k] for k in cfg["watch"] if k in os.environ}}}}
def pinned():
    out = []
    for a in argv:
        m = re.fullmatch(r"(/[^:]+):([0-9a-f]{{64}})", a)
        if m:
            try:
                import hashlib
                with open(m.group(1), "rb") as f:
                    ok = hashlib.sha256(f.read()).hexdigest() == m.group(2)
            except OSError:
                ok = False
            out.append({{"arg": a, "ok": ok}})
    return out
def log(kind, **extra):
    # A call made straight from the login's bash inherits the trace fd and writes one mark into the trace, which
    # orders it against the stop. A call nested in a child that closed the fd (git under PYL) is unmarked: it belongs
    # to the marked call before it in this (chronological) log. Only an fd that IS the trace file is written to.
    marked = False
    try:
        st, tr = os.fstat({xfd}), os.stat(cfg["trace"])
        if (st.st_dev, st.st_ino) == (tr.st_dev, tr.st_ino):
            os.write({xfd}, b"+@STUBCALL@\n")
            marked = True
    except OSError:
        pass
    rec.update(kind=kind, pinned=pinned(), marked=marked, **extra)
    with open(cfg["log"], "a") as f:
        f.write(json.dumps(rec) + "\n")
def match(rule):
    return all(any(tok in a for a in argv) for tok in rule.get("argv_has", []))
def answer(rule):
    log("ANSWERED", why=rule.get("why", ""))
    sys.stdout.write(rule.get("stdout", "").replace("{{ROOT}}", cfg["root"]))
    sys.stderr.write(rule.get("stderr", ""))
    sys.exit(int(rule.get("rc", 0)))
if NAME == "git":
    new = [cfg["clone_source"] if a == cfg["url"] else a for a in argv]
    log("PASSTHRU", rewrote_url=new != argv)
    os.execv(cfg["real_git"], [cfg["real_git"]] + new)
if NAME == "pyl":
    for rule in cfg["answers"].get("pyl", []):
        if match(rule):
            answer(rule)
    rules = [rule for rule in cfg["unroot"] if match(rule)]
    exact = {{x.replace("{{ROOT}}", cfg["root"]) for rule in rules for x in rule["args"]}}
    if exact & set(argv):
        argv = [a[len(cfg["root"]):] if a in exact else a for a in argv]
        log("PASSTHRU-UNROOTED", unrooted=sorted(x[len(cfg["root"]):] for x in exact))
    else:
        log("PASSTHRU")
    os.execv(cfg["real_python"], [cfg["real_python"]] + argv)
if NAME in cfg["terminal"]:
    log("TERMINAL"); sys.stderr.write("REPLAY-STUB TERMINAL %s\n" % NAME); sys.exit(97)
for rule in cfg["answers"].get(NAME, []):
    if match(rule):
        answer(rule)
if cfg["slurm"] == "emulate" and (NAME in ("sbatch", "scontrol", "scancel") or (NAME == "squeue" and "-j" in argv)):
    st = cfg["slurm_state"]
    jobs = json.load(open(st)) if os.path.exists(st) else {{}}
    def opt(*names):
        for i, a in enumerate(argv):
            for n in names:
                if a == n and i + 1 < len(argv):
                    return argv[i + 1]
                if n.startswith("--") and a.startswith(n + "="):
                    return a.split("=", 1)[1]
        return None
    if NAME == "sbatch":
        jid = str(990000001 + len(jobs))
        held = "--hold" in argv
        jobs[jid] = {{"name": opt("-J", "--job-name"), "account": opt("-A", "--account"), "qos": opt("-q", "--qos"),
                      "tl": opt("-t", "--time"), "nodes": opt("-N", "--nodes") or "1", "held": held,
                      "gpn": opt("--gpus-per-node"), "dep": opt("--dependency"), "chdir": opt("--chdir"),
                      "out": opt("-o", "--output"), "constraint": opt("-C", "--constraint"),
                      "lic": opt("-L", "--licenses"), "array": opt("-a", "--array")}}
        json.dump(jobs, open(st, "w")); log("EMULATED", job=jid)
        print(jid); sys.exit(0)
    if NAME == "scontrol" and argv[:2] == ["show", "job"] and argv[2:3] and argv[2] in jobs:
        j = jobs[argv[2]]; log("EMULATED", job=argv[2])
        reason = "JobHeldUser" if j["held"] else ("Dependency" if j["dep"] else "Priority")
        # no whitespace-only line: Slurm never prints one inside a record (copy_login's parse refuses it)
        tres = "\n   TresPerNode=gres/gpu:%s" % j["gpn"] if j["gpn"] else ""
        qos = ("gpu_" + j["qos"]) if j["constraint"] == "gpu" and j["qos"] else j["qos"]
        # Licenses: printed only when sbatch asked for one, as NERSC prints it (lower case, ':1' when no count;
        # scontrol-pending-59645304.txt has Licenses=scratch:1)
        lic = j.get("lic")
        lic = ",".join(x.lower() if ":" in x else x.lower() + ":1" for x in lic.split(",")) if lic else None
        # an xfer job as NERSC records it (the copy job 63018083: its submit s.out has Partition=cron NumNodes=1; the
        # raw record quoted in copy-20261209's test_nerscs_real_xfer_record_fields_pass adds u2:1,hpss:1 to the
        # licenses and prints an AdminComment JSON on a line of its own)
        xfer = j["qos"] == "xfer"
        part, nodes = ("cron", j["nodes"]) if xfer else ("gpu_ss11", "%s-%s" % (j["nodes"], j["nodes"]))
        if xfer and lic:
            lic += ",u2:1,hpss:1"
        admin = ('\n   AdminComment={{"jobAccount":"%s","jobQos":"xfer","licenses":"%s","qos":"xfer","partition":"cron"}}'
                 % (j["account"], lic or "")) if xfer else ""
        # a pending array is ONE record whose first line names it, as NERSC printed arrays-a's main array before its
        # release (arrays-a-run-20261211/submit-20261211T033146Z/s.out:45: ArrayJobId=62992538 ArrayTaskId=0-10%11
        # ArrayTaskThrottle=11). Not modelled: an array given no %N throttle, and the per-element records Slurm prints
        # once elements leave pending (the same OUT's :50, after the release)
        arr = j.get("array")
        if arr:
            arr = " ArrayJobId=%s ArrayTaskId=%s%s" % (argv[2], arr, (" ArrayTaskThrottle=%s" % arr.split("%", 1)[1])
                                                      if "%" in arr else "")
        print("JobId=%s%s JobName=%s\n   UserId=josephrb(0) GroupId=josephrb(0) MCS_label=N/A\n"
              "   Priority=0 Nice=0 Account=%s QOS=%s\n   JobState=PENDING Reason=%s Dependency=%s\n"
              "   Partition=%s OverSubscribe=NO\n"
              "   TimeLimit=%s TimeMin=N/A\n   NumNodes=%s NumCPUs=1 NumTasks=1 CPUs/Task=1%s%s\n"
              "   WorkDir=%s\n   StdOut=%s%s" % (argv[2], arr or "", j["name"], j["account"], qos, reason,
              j["dep"] or "(null)", part, j["tl"], nodes, tres,
              ("\n   Licenses=%s LicensesAlloc=(null)" % lic) if lic else "", j["chdir"] or "/", j["out"] or "/", admin))
        sys.exit(0)
    if NAME == "scontrol" and argv[:1] == ["release"] and argv[1:2] and argv[1] in jobs:
        jobs[argv[1]]["held"] = False; json.dump(jobs, open(st, "w")); log("EMULATED", job=argv[1]); sys.exit(0)
    if NAME == "scancel":
        log("EMULATED"); sys.exit(0)
    if NAME == "squeue":
        log("EMULATED"); print("JOBID STATE REASON START_TIME"); sys.exit(0)
log("UNANSWERED")
sys.stderr.write("REPLAY-STUB UNANSWERED %s %s\n" % (NAME, " ".join(argv)[:200]))
sys.exit(97)
'''


def advertised_heads(repo: str) -> list:
    """(oid, head) pairs `git ls-remote --heads <URL>` advertises now; REFUSES if one of them is not in the local objects."""
    adv = run(["git", "-C", repo, "ls-remote", "--heads", URL])
    pairs = [tuple(x) for x in ((o, n[len("refs/heads/"):]) for o, n in (l.split("\t", 1) for l in adv.splitlines()))]
    if not pairs:
        raise Refused("ls-remote %s advertised no heads" % URL)
    miss = subprocess.run(["git", "-C", repo, "cat-file", "--batch-check"], input="".join(o + "\n" for o, _ in pairs),
                          capture_output=True, text=True, check=True).stdout
    missing = [l.split()[0] for l in miss.splitlines() if l.endswith(" missing")]
    if missing:
        raise Refused("%d advertised heads are not in the local objects (git fetch origin first): %s"
                      % (len(missing), ", ".join(missing[:3])))
    return sorted(pairs)


def heads_digest(pairs: list) -> str:
    return hashlib.sha256("".join("%s %s\n" % p for p in sorted(pairs)).encode()).hexdigest()


def make_clone_source(repo: str, dest: str, plants: list[dict], base: str, refs_from: str = "advertised",
                      heads: list | None = None) -> str:
    """A bare repo whose heads are the clone URL's heads (objects through alternates). Returns M or a planted commit.

    refs_from "advertised" (default): the heads `git ls-remote <URL>` advertises NOW, so a commit that only a stale
    tracking ref still holds is not served; an advertised head whose object is not local REFUSES (fetch first).
    "tracking": refs/remotes/origin/* (offline; can be stale, and is said so in the report).
    """
    common = run(["git", "-C", repo, "rev-parse", "--path-format=absolute", "--git-common-dir"]).strip()
    run(["git", "init", "-q", "--bare", dest])
    with open(os.path.join(dest, "objects/info/alternates"), "w") as f:
        f.write(os.path.join(common, "objects") + "\n")
    if refs_from == "advertised":   # one snapshot per --all-cases run (heads), so a push mid-run cannot split it
        pairs = heads if heads is not None else advertised_heads(repo)
    else:
        refs = run(["git", "-C", repo, "for-each-ref", "refs/remotes/origin", "--format=%(objectname) %(refname:lstrip=3)"])
        pairs = [tuple(l.split(" ", 1)) for l in refs.splitlines()]
    stdin = "".join("create refs/heads/%s %s\n" % (n, o) for o, n in pairs if n != "HEAD")
    subprocess.run(["git", "-C", dest, "update-ref", "--stdin"], input=stdin, text=True, check=True)
    run(["git", "-C", dest, "update-ref", "refs/heads/replay-base", base])
    blob_plants = [p for p in plants if p["kind"] == "blob"]
    if not blob_plants:
        return base
    env = dict(os.environ, GIT_INDEX_FILE=os.path.join(dest, "plant.index"), GIT_AUTHOR_NAME="replay",
               GIT_AUTHOR_EMAIL="replay@invalid", GIT_COMMITTER_NAME="replay", GIT_COMMITTER_EMAIL="replay@invalid",
               GIT_AUTHOR_DATE="2026-01-01T00:00:00Z", GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")
    g = ["git", "-C", dest]
    subprocess.run(g + ["read-tree", base], env=env, check=True)
    for p in blob_plants:
        old = subprocess.run(g + ["cat-file", "blob", "%s:%s" % (base, p["path"])], capture_output=True, check=True).stdout
        new = old + p.get("append", "\n# replay plant\n").encode()
        oid = subprocess.run(g + ["hash-object", "-w", "--stdin"], input=new, capture_output=True,
                             check=True).stdout.decode().strip()
        mode = run(g + ["ls-tree", base, "--", p["path"]]).split()[0]
        subprocess.run(g + ["update-index", "--cacheinfo", "%s,%s,%s" % (mode, oid, p["path"])], env=env, check=True)
    tree = subprocess.run(g + ["write-tree"], env=env, capture_output=True, text=True, check=True).stdout.strip()
    m = subprocess.run(g + ["commit-tree", tree, "-p", base, "-m", "replay plant"], env=env, capture_output=True,
                       text=True, check=True).stdout.strip()
    run(g + ["update-ref", "refs/heads/replay-plant", m])
    return m


def fetched(repo: str, sha: str, ff: dict) -> bytes:
    """A file's bytes from a committed fetch OUT (its '== FILE <name> sha256=<hex> bytes=<n>' block), sha-checked."""
    out = subprocess.run(["git", "-C", repo, "cat-file", "blob", "%s:%s" % (sha, ff["out"])], capture_output=True,
                         check=True).stdout
    m = re.search(rb"^== FILE (?:out/)?%s sha256=([0-9a-f]{64}) bytes=(\d+)\n" % re.escape(ff["file"].encode()), out, re.M)
    if not m:
        raise Refused("no '== FILE %s' block in %s" % (ff["file"], ff["out"]))
    body = out[m.end():m.end() + int(m.group(2))]
    if sha256_bytes(body) != m.group(1).decode():
        raise Refused("the %s block in %s does not hash to its header" % (ff["file"], ff["out"]))
    return body


def subst(s: str, ctx: dict) -> str:
    for k, v in ctx.items():
        s = s.replace("{%s}" % k, v)
    return s


# --------------------------------------------------------------------------- the replay
def replay(a) -> dict:
    spec = jload(a.spec)
    stub = jload(os.path.join(KIT, "env-stub-nersc-login.json"))
    if not re.fullmatch(r"[0-9a-f]{40}", a.sha):
        raise Refused("--sha is not 40 hex")
    sha = run(["git", "-C", a.repo, "rev-parse", "--verify", a.sha + "^{commit}"]).strip()
    if sha != a.sha:
        raise Refused("sha %s does not resolve to itself" % a.sha)
    bash = a.bash or shutil.which("bash")
    bv = run([bash, "-c", 'echo "${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}"']).strip()
    if int(bv.split(".")[0]) < 4:
        raise Refused("bash %s at %s: NERSC's login bash is >= 4 (the logins use ${x,,}, compgen -e)" % (bv, bash))
    awk = shutil.which("awk", path=a.tool_path)
    av = subprocess.run([awk, "--version"], capture_output=True, text=True).stdout if awk else ""
    if "GNU Awk" not in av:
        raise Refused("awk on --tool-path (%s) is not GNU Awk: the logins' quota gate needs gawk's integer output "
                      "(mawk prints 2.53036e+09; NERSC's login passed that gate on the same lfs line, L05 K11)" % awk)
    base = os.path.realpath(a.tmp or tempfile.gettempdir())
    T = tempfile.mkdtemp(prefix="l06.", dir=base)
    os.chmod(T, 0o700)
    try:
        return _replay(a, spec, stub, sha, bash, bv, T)
    finally:
        if not a.keep:
            subprocess.run(["chmod", "-R", "u+w", T], capture_output=True)
            shutil.rmtree(T, ignore_errors=True)


def _replay(a, spec, stub, sha, bash, bv, T) -> dict:
    tree = os.path.join(T, "tree")
    os.mkdir(tree)
    arc = subprocess.run(["git", "-C", a.repo, "archive", sha, "--", spec["login"], spec.get("connect", spec["login"])],
                         capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", tree], input=arc, check=True)
    login_bytes = rd(os.path.join(tree, spec["login"]), "rb")
    got = sha256_bytes(login_bytes)
    if got != spec["login_digest"]:
        raise Refused("the login at %s is %s, the spec is for %s: regenerate and review the spec" %
                      (sha[:12], got, spec["login_digest"]))
    text = login_bytes.decode()
    report = {"package": spec["package"], "case": a.case, "argv_template": spec["argv"], "sha": sha,
              "login": spec["login"], "login_digest": got, "bash": "%s (%s)" % (bv, bash),
              "host_python": a.python, "env_stub_sha256": sha256_bytes(rd(os.path.join(KIT,
              "env-stub-nersc-login.json"), "rb"))}
    # K0: the connect pins these login bytes
    if spec.get("connect"):
        ct = rd(os.path.join(tree, spec["connect"]))
        pins = re.findall(r"^SL_SHA=([0-9a-f]{64})$", ct, re.M)
        report["K0"] = {"connect": spec["connect"], "SL_SHA": pins,
                        "ok": pins == [got]}
    gates = scan_gates(text)
    cls = spec["gates"]
    missing = [g["line"] for g in gates if str(g["line"]) not in cls]
    extra = sorted(set(map(int, cls)) - {g["line"] for g in gates})
    if missing or extra:
        raise Refused("gate map out of step with the login: unclassified %s, not gates %s" % (missing, extra))
    for g in gates:
        c = cls[str(g["line"])]
        if c[:1] not in "CSLN" or (c[:1] == "N" and not c[2:].strip()):
            raise Refused("gate %d class %r is not C/S/L, or N with a reason" % (g["line"], c))
        g["class"], g["why"] = c[:1], c[2:].strip()
    gates = [g for g in gates if g["class"] != "N"]   # N: the scan's false hits (stop's own body, a trap string)
    # the private world
    root = os.path.join(T, "root")
    stubs = os.path.join(T, "stubs")
    for d in (root, stubs, os.path.join(root, "pscratch"), os.path.join(root, "global")):
        os.makedirs(d, exist_ok=True)
    for d in stub.get("dirs", []):
        os.makedirs(d.replace("{ROOT}", root), exist_ok=True)
    rewritten, counts = text, {}
    for r in ROOTS:
        rewritten, counts[r] = ROOT_RE[r].subn(root + r, rewritten)
    want = spec["rewrite_counts"]
    if counts != want:
        raise Refused("root rewrites %s, the spec says %s" % (counts, want))
    report["rewrites"] = counts
    plants = [dict(p) for p in spec.get("plants", []) + [p for c in a.plant for p in spec["cases"][c]["plants"]]]
    heads = getattr(a, "heads", None)
    if a.refs_from == "advertised" and heads is None:
        heads = advertised_heads(a.repo)
    m = make_clone_source(a.repo, os.path.join(T, "src.git"), plants, sha, a.refs_from, heads)
    if heads is not None:
        report["heads_served"] = {"count": len(heads), "sha256": heads_digest(heads)}
    report["M"] = m
    report["refs_from"] = a.refs_from
    served = run(["git", "-C", os.path.join(T, "src.git"), "for-each-ref", "--contains", sha, "--format=%(refname)",
                  "refs/heads"]).split()
    if not [r for r in served if r not in ("refs/heads/replay-base", "refs/heads/replay-plant")]:
        raise Refused("M %s is on no head the URL serves (%s): the login's clone could not check it out"
                      % (sha[:12], a.refs_from))
    ctx = {"ROOT": root, "M": m, "SHA": sha, "T": T}
    for p in plants:
        if p["kind"] in ("file", "dir"):
            path = subst(p["path"], ctx)
            os.makedirs(path if p["kind"] == "dir" else os.path.dirname(path), exist_ok=True)
            if p["kind"] == "file":
                body = fetched(a.repo, sha, p["from_fetch"]) if "from_fetch" in p else subst(p.get("content", ""),
                                                                                             ctx).encode()
                wr(path, body)
                ctx["sha256:" + p["id"]] = sha256_bytes(body)
            if "mode" in p:
                os.chmod(path, int(p["mode"], 8))
    pyl = spec["pyl"].replace("/global/", root + "/global/", 1)
    os.makedirs(os.path.dirname(pyl), exist_ok=True)
    answers = {k: list(v) for k, v in stub["answers"].items()}
    for k, v in spec.get("answers", {}).items():
        answers[k] = list(v) + answers.get(k, [])
    for c in a.plant:
        for k, v in spec["cases"][c].get("answers", {}).items():
            answers[k] = list(v) + answers.get(k, [])
        for k, v in spec["cases"][c].get("answers_replace", {}).items():
            answers[k] = list(v)
    cfg = {"log": os.path.join(T, "stubs.jsonl"), "watch": stub["watch"], "root": root, "url": URL,
           "clone_source": os.path.join(T, "src.git"), "real_git": shutil.which("git"), "real_python": a.python,
           "answers": answers, "terminal": list(TERMINAL_CMDS), "slurm": spec.get("slurm", "emulate"),
           "slurm_state": os.path.join(T, "slurm.json"), "unroot": spec.get("unroot", []),
           "trace": os.path.join(T, "trace.txt")}
    if cfg["slurm"] == "terminal":
        cfg["terminal"] += list(SLURM_CMDS)
    wr(os.path.join(T, "stubs.json"), json.dumps(cfg))
    for name in ANSWERED_CMDS + SLURM_CMDS + TERMINAL_CMDS + ("git",):
        write_exec(os.path.join(stubs, name), STUB.format(py=a.python, xfd=XFD, name=name, cfg=os.path.join(T, "stubs.json")))
    write_exec(pyl, STUB.format(py=a.python, xfd=XFD, name="pyl", cfg=os.path.join(T, "stubs.json")))
    env = {k: subst(v, dict(ctx, STUBS=stubs, TOOLPATH=a.tool_path)) for k, v in stub["env"].items()}
    os.makedirs(env["HOME"], exist_ok=True)
    env["TMPDIR"] = os.path.join(T, "tmp")
    os.makedirs(env["TMPDIR"])
    for c in a.plant:
        env.update({k: subst(v, ctx) for k, v in spec["cases"][c].get("env", {}).items()})
    for k in spec["cases"][a.case]["unset"] if a.case in spec.get("cases", {}) and "unset" in spec["cases"][a.case] else []:
        env.pop(k, None)
    env.update(PS4=PS4, BASH_XTRACEFD=str(XFD))
    argv = [subst(x, ctx) for x in (spec["cases"][a.case]["argv"] if a.case in spec.get("cases", {}) and
                                    "argv" in spec["cases"][a.case] else spec["argv"])]
    report["argv"] = argv
    report["env_names"] = sorted(k for k in env if k not in ("PS4", "BASH_XTRACEFD"))
    login_path = os.path.join(T, "login.stdin")
    wr(login_path, rewritten)
    trace_path = os.path.join(T, "trace.txt")
    tf = open(trace_path, "w")
    os.dup2(tf.fileno(), XFD)
    tree_before = run(["git", "-C", a.repo, "status", "--porcelain", "--untracked-files=all"])
    t0 = time.time()
    with open(login_path) as stdin:
        p = subprocess.Popen([bash, "-x", "-s"] + argv, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env=env, cwd=env["HOME"], pass_fds=(XFD,), start_new_session=True)
        os.close(XFD)
        try:
            out, _ = p.communicate(timeout=a.timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, _ = p.communicate()
            timed_out = True
    tf.close()
    report["secs"] = round(time.time() - t0, 1)
    tree_changed = run(["git", "-C", a.repo, "status", "--porcelain", "--untracked-files=all"]) != tree_before
    report["rc"] = p.returncode
    console = out.decode(errors="replace").replace(root, "{ROOT}").replace(T, "{T}")
    report["console"] = console.splitlines()
    report["console_tail"] = report["console"][-25:]
    calls = [json.loads(l) for l in rd(cfg["log"]).splitlines()] if os.path.exists(cfg["log"]) else []
    for c in calls:
        c["argv"] = [x.replace(root, "{ROOT}").replace(T, "{T}") for x in c["argv"]]  # whole: call_checks match on it
        c["env"] = {k: v.replace(root, "{ROOT}").replace(T, "{T}") for k, v in c.get("env", {}).items()}
    report["stub_calls"] = [{k: c[k] for k in ("cmd", "kind", "argv", "env", "marked") if k in c} for c in calls]
    # trace -> executed lines, the stop
    executed, stop_line, n_marks, calls_before_stop = set(), None, 0, None
    with open(trace_path, errors="replace") as f:
        trace = f.read().splitlines()
    for raw in trace:
        if raw.startswith("+@STUBCALL@"):
            n_marks += 1
            continue
        mm = TRACE_RE.match(raw.rstrip("\n"))
        if not mm:
            continue
        ln, fn, caller, cmd = int(mm.group(1)), mm.group(2), mm.group(3), mm.group(4)
        executed.add(ln)
        if stop_line is None:
            if fn == "stop" and caller:
                stop_line = int(caller)
            elif re.match(r"""echo ['"]?STOP\b""", cmd) and fn != "stop":
                stop_line = ln
            if stop_line is not None:
                calls_before_stop = n_marks
    for g in gates:
        ran = any(g["span"][0] <= x <= g["span"][1] for x in executed)
        g["outcome"] = "STOP" if g["line"] == stop_line else ("PASS" if ran else "NOT-RUN")
    report["gates"] = gates
    submitted = any(l.startswith("SUBMITTED") for l in console.splitlines())
    leaks = []
    for rule in spec.get("env_must_not_reach", []):
        for c in calls:
            if any(t in " ".join(c["argv"]) for t in rule["calls"]) or c["cmd"] in rule["calls"]:
                for v in rule["vars"]:
                    if v in c.get("env", {}):
                        leaks.append("%s=[%s] reached %s %s" % (v, c["env"][v], c["cmd"], " ".join(c["argv"])[:80]))
    report["env_leaks"] = leaks
    bad_pins = ["%s %s" % (c["cmd"], p["arg"].replace(root, "{ROOT}")) for c in calls for p in c.get("pinned", [])
                if not p["ok"]]
    report["bad_pinned_args"] = bad_pins
    case = spec.get("cases", {}).get(a.case, {})
    report["call_check_failures"] = cf = call_checks(spec.get("call_checks", []) + case.get("call_checks", []), calls,
                                                     dict(ctx, ROOT=root))
    printed_stop = [l for l in console.splitlines() if l.startswith("STOP")]
    positive = case.get("expect") == "COMPLETE" and not a.case.startswith(("plant-", "skip-"))
    allowed = set(case.get("c_not_run_ok", []))
    c_skipped = [g["line"] for g in gates if g["class"] == "C" and g["outcome"] == "NOT-RUN" and g["line"] not in allowed]
    report["c_not_run"] = c_skipped
    g_by = {g["line"]: g for g in gates}
    # only calls made BEFORE the stop can make it live: an exit trap's unanswered squeue must not (found 12-11)
    marked_at = [i for i, c in enumerate(calls) if c.get("marked")]
    report["call_order_ok"] = order_ok = n_marks == len(marked_at)
    if calls_before_stop is None or calls_before_stop >= len(marked_at):
        upto = calls
    else:   # up to the first marked call made after the stop, so nested calls stay with their parent
        upto = calls[:marked_at[calls_before_stop]]
    last_live = next((c for c in reversed(upto) if c["kind"] in ("UNANSWERED", "TERMINAL")), None)
    if timed_out:
        v, why = "FAIL", "timeout after %ss" % a.timeout
    elif not order_ok:
        v, why = "FAIL", "the marked stub calls (%d) could not be ordered against the trace (%d marks)" % (
            len(marked_at), n_marks)
    elif leaks:
        v, why = "FAIL", "watched variable reached a forbidden call"
    elif tree_changed:
        v, why = "FAIL", "the --repo working tree changed during the replay"
    elif bad_pins:
        v, why = "FAIL", "a PATH:SHA256 argument does not hash to its pin at the call: %s" % bad_pins[0]
    elif cf:
        v, why = "FAIL", "call check: %s" % cf[0]
    elif stop_line is None:
        if printed_stop:
            v, why = "FAIL", "a STOP line was printed but no stop was traced: %s" % printed_stop[0][:80]
        elif not (submitted and p.returncode == 0):
            v, why = "FAIL", "exit rc %s without STOP" % p.returncode
        elif positive and c_skipped:
            v, why = "FAIL", "COMPLETE, but C gates did not run (not in c_not_run_ok): %s" % c_skipped
        else:
            v, why = "COMPLETE", "SUBMITTED printed, rc 0"
    elif stop_line not in g_by:
        v, why = "FAIL", "stopped at line %d, which the scan did not find as a gate" % stop_line
    else:
        g = g_by[stop_line]
        if g["class"] == "L" or (last_live is not None and g["class"] == "S"):
            v, why = "STOPPED-LIVE", "%s gate (%s)" % (g["class"], g["why"] or (last_live or {}).get("cmd", ""))
        else:
            v, why = "FAIL", "%s gate refused: %s" % (g["class"], g["text"])
    report["verdict"] = v
    report["verdict_line"] = stop_line
    report["verdict_why"] = why
    if a.keep:
        report["kept"] = T
    return report


def call_checks(rules, calls, ctx) -> list:
    """Argument-level checks of the calls the login makes, e.g. a preflight's --roster/--refs in each mode (B3).

    rule: {"argv_has": [...], "count": n (default 1), "flags": {"--roster": "<value template>"}}; a flag's value is
    the next argv element (or --flag=value). Every matching call must carry every flag exactly once, at the value.
    """
    fails = []
    for rule in rules:
        hit = [c for c in calls if all(any(t in x for x in c["argv"]) for t in rule["argv_has"])]
        if len(hit) != rule.get("count", 1):
            fails.append("%s: %d calls, want %d" % (" ".join(rule["argv_has"]), len(hit), rule.get("count", 1)))
            continue
        for c in hit:
            for flag, want in rule.get("flags", {}).items():
                want = subst(want, ctx).replace(ctx["ROOT"], "{ROOT}")
                vals = [c["argv"][i + 1] for i, x in enumerate(c["argv"][:-1]) if x == flag] + \
                       [x.split("=", 1)[1] for x in c["argv"] if x.startswith(flag + "=")]
                if vals != [want]:
                    fails.append("%s %s=%s, want [%s]" % (" ".join(rule["argv_has"]), flag, vals, want))
    return fails


def render(r: dict) -> str:
    out = ["ADVISORY: a local replay; the NERSC login's own gates remain the authority.", "REPLAY %s case=%s sha=%s M=%s argv=%s" % (r["package"], r["case"], r["sha"], r["M"], " ".join(r["argv"])),
           "  login %s sha256 %s; bash %s; python %s; %ss rc %s" % (r["login"], r["login_digest"][:16], r["bash"],
                                                                   r["host_python"], r["secs"], r["rc"])]
    if "K0" in r:
        out.append("  K0 %s connect pins this login: SL_SHA=%s" % ("PASS" if r["K0"]["ok"] else "FAIL",
                                                                   ",".join(p[:16] for p in r["K0"]["SL_SHA"])))
    out.append("  rewrites %s" % r["rewrites"])
    for g in r["gates"]:
        out.append("  GATE L%-4d %s %-7s %s" % (g["line"], g["class"], g["outcome"], g["text"][:110]))
    for c in r["stub_calls"]:
        env = " ".join("%s=%s" % kv for kv in sorted(c["env"].items()))
        out.append("  CALL %-9s %-10s %s%s" % (c["kind"], c["cmd"], " ".join(c["argv"])[:100],
                                                ("  env{%s}" % env) if env else ""))
    for l in r["env_leaks"]:
        out.append("  LEAK " + l)
    for l in r["bad_pinned_args"]:
        out.append("  BADPIN " + l)
    for l in r["call_check_failures"]:
        out.append("  CALLCHECK " + l)
    if r["c_not_run"]:
        out.append("  C-NOT-RUN %s" % r["c_not_run"])
    out.append("  console tail:")
    out += ["    | " + l[:200] for l in r["console_tail"][-8:]]
    line = ("@L%d" % r["verdict_line"]) if r["verdict_line"] else ""
    out.append("VERDICT %s%s (%s)" % (r["verdict"], line, r["verdict_why"]))
    return "\n".join(out)


def verdict_key(r: dict) -> str:
    return r["verdict"] + (("@L%d" % r["verdict_line"]) if r["verdict_line"] else "")


def expect_met(r: dict, expect: str) -> bool:
    return verdict_key(r) == expect or ("@" not in expect and r["verdict"] == expect)


def all_cases(a) -> int:
    """Every case of the spec against its own "expect"; one SUMMARY line each; exit 1 if any is not met."""
    spec = jload(a.spec)
    rows, bad = [], 0
    if a.refs_from == "advertised":
        try:
            a.heads = advertised_heads(a.repo)
        except (Refused, subprocess.CalledProcessError) as e:
            print("ALL-CASES REFUSED %s" % e)
            return 2
        print("HEADS advertised=%d sha256=%s (one snapshot for every case)" % (len(a.heads), heads_digest(a.heads)))
    for name, case in spec["cases"].items():
        b = argparse.Namespace(**vars(a))
        b.case, b.plant = name, [name]
        try:
            r = replay(b)
        except (Refused, subprocess.CalledProcessError, KeyError, OSError) as e:
            rows.append("CASE %-18s REFUSED %s: %s" % (name, type(e).__name__, e))
            bad = 1
            continue
        print(render(r))
        print()
        ok = expect_met(r, case["expect"]) and r.get("K0", {"ok": True})["ok"]
        bad |= not ok
        rows.append("CASE %-18s %-4s expect %-20s got %-20s %ss" % (name, "MET" if ok else "MISS", case["expect"],
                                                                     verdict_key(r), r["secs"]))
        if a.json:
            os.makedirs(a.json, exist_ok=True)
            wr(os.path.join(a.json, "%s.%s.json" % (spec["package"], name)), json.dumps(r, indent=1))
    print("SUMMARY %s sha=%s" % (spec["package"], a.sha))
    print("\n".join(rows))
    print("ALL-CASES %s" % ("PASS" if not bad else "FAIL"))
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--spec", required=True)
    ap.add_argument("--sha", required=True, help="the 40-hex commit to replay (git archive + clone at it)")
    ap.add_argument("--repo", default=".", help="a git checkout whose origin/* refs mirror GitHub")
    ap.add_argument("--case", default="baseline", help="a case name from the spec (argv/env/plants), or baseline")
    ap.add_argument("--plant", action="append", default=[], help="add a spec case's plants/answers/env (repeatable)")
    ap.add_argument("--bash", help="bash >= 4 (default: bash on PATH)")
    ap.add_argument("--python", default=sys.executable, help="the host python standing in for PYL")
    ap.add_argument("--tool-path", default="/usr/bin:/bin", help="PATH after the stubs (GNU coreutils first)")
    ap.add_argument("--tmp", help="a private base for the temporary world (short: AF_UNIX)")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--expect", help="VERDICT or VERDICT@L<line>: exit 0 only on exactly this")
    ap.add_argument("--json", help="write the full report here")
    ap.add_argument("--keep", action="store_true", help="keep the temporary world (debug)")
    ap.add_argument("--refs-from", choices=("advertised", "tracking"), default="advertised",
                    help="the heads the URL serves: ls-remote now (default) or refs/remotes/origin (offline)")
    ap.add_argument("--list-gates", action="store_true", help="print the scanned gates of the login at --sha and exit")
    ap.add_argument("--all-cases", action="store_true", help="run every spec case against its expect (--json: a dir)")
    a = ap.parse_args(argv)
    a.repo = os.path.abspath(a.repo)
    if a.case != "baseline" and a.case not in a.plant and a.case in jload(a.spec).get("cases", {}):
        a.plant = [a.case] + a.plant
    try:
        if a.list_gates:
            spec = jload(a.spec)
            text = subprocess.run(["git", "-C", a.repo, "cat-file", "blob", "%s:%s" % (a.sha, spec["login"])], capture_output=True,
                                  check=True).stdout.decode()
            print("login sha256", sha256_bytes(text.encode()))
            for g in scan_gates(text):
                print("%d\t%s" % (g["line"], g["text"]))
            return 0
        if a.all_cases:
            return all_cases(a)
        r = replay(a)
    except (Refused, subprocess.CalledProcessError, KeyError, OSError, json.JSONDecodeError) as e:
        print("REPLAY REFUSED: %s: %s" % (type(e).__name__, e))
        return 2
    print(render(r))
    if a.json:
        wr(a.json, json.dumps(r, indent=1))
    if a.expect:
        ok = expect_met(r, a.expect)
        print("EXPECT %s: %s" % (a.expect, "MET" if ok else "NOT MET (got %s)" % verdict_key(r)))
        return 0 if ok else 1
    return 0 if r["verdict"] in ("COMPLETE", "STOPPED-LIVE") and r.get("K0", {"ok": True})["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
