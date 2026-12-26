#!/usr/bin/env python3
"""Stand-ins and shared launcher tests for launch-kit packages."""
from __future__ import annotations

import glob
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
if str(KIT_DIR) not in sys.path:
    sys.path.insert(0, str(KIT_DIR))
import launch_kit  # noqa: E402

GIT_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1"}
HOSTS_REL = "docs/orchestration/fleet-hosts.txt"
DEFAULT_MID = "0123456789abcdef0123456789abcdef"
FORBIDDEN_FRAGMENTS = (
    "/Users/josephbailey",
    "/home/agent/.cov2d",
    "/home/agent/.fleet-snap",
    "/home/agent/director-tools",
    "/pscratch/",
    "/global/homes/",
    "https://github.com/",
    "/etc/machine-id",
    "/sys/class/power_supply",
    "SSH=/usr/bin/ssh",
)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def utc_str(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def private_tmp_base() -> str:
    if sys.platform == "darwin":
        out = subprocess.run(
            ["getconf", "DARWIN_USER_TEMP_DIR"], check=True, stdout=subprocess.PIPE, text=True
        ).stdout.strip()
        return os.path.realpath(out)
    run = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    try:
        st = os.stat(run)
        if st.st_uid == os.getuid() and (st.st_mode & 0o077) == 0:
            return os.path.realpath(run)
    except OSError:
        pass
    base = Path.home() / ".launcher-test-tmp"
    base.mkdir(mode=0o700, exist_ok=True)
    os.chmod(base, 0o700)
    return str(base.resolve())


def mkdtemp(prefix: str = "lk-") -> str:
    d = tempfile.mkdtemp(prefix=prefix, dir=private_tmp_base())
    os.chmod(d, 0o700)
    return os.path.realpath(d)


def git(d: Path | str, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@invalid", "-c", "core.hooksPath=/dev/null", "-C", str(d), *args],
        check=check,
        capture_output=True,
        text=True,
        env=GIT_ENV,
    )


def rewrite_block(src: str, values: dict[str, str]) -> str:
    b0 = src.index("# --- environment-bound constants")
    b1 = src.index("# --- end of the block")
    blk = src[b0:b1]
    for k, v in values.items():
        blk, n = re.subn(rf"^{re.escape(k)}=.*$", lambda _m, k=k, v=v: f"{k}={v}", blk, flags=re.M)
        if n != 1:
            raise RuntimeError(f"rewrite_block: expected 1 assignment to {k}, found {n}")
    return src[:b0] + blk + src[b1:]


def rewrite_power_paths(src: str, mid_path: Path, psu_path: Path) -> str:
    out, n1 = re.subn(r"^PP_MID=.*$", f"PP_MID={mid_path}", src, flags=re.M)
    out, n2 = re.subn(r"^PP_PSU=.*$", f"PP_PSU={psu_path}", out, flags=re.M)
    if n1 != 1 or n2 != 1:
        raise RuntimeError(f"rewrite_power_paths: expected PP_MID and PP_PSU once, got {n1}, {n2}")
    return out


def _is_inside(path_str: str, tmp_root: Path) -> bool:
    """every ':'-separated part is inside tmp_root; after the first, /usr/bin and /bin are fine too (a PATH)"""
    try:
        parts = path_str.split(":")
        return all(Path(q).resolve().is_relative_to(tmp_root.resolve()) or (i and q in ("/usr/bin", "/bin"))
                   for i, q in enumerate(parts))
    except OSError:
        return False


def assert_safe_test_copy(
    script_path: Path,
    tmp_root: Path,
    env: dict[str, str] | None = None,
    kind: str = "launcher",
) -> None:
    """Refuse to start any script unless it is a copy inside tmp_root with no real paths, keys, certs, or ssh."""
    resolved = script_path.resolve()
    root_res = tmp_root.resolve()
    if not resolved.is_relative_to(root_res):
        raise RuntimeError(f"REFUSING TEST START: {script_path} is outside test temp root {tmp_root}")
    text = resolved.read_text(encoding="utf-8")
    # Strip rendered fleet portability block before scanning literals; its constants-block inputs are checked below.
    stripped_text = re.sub(
        r"# >>> fleet portability:.*?# <<< fleet portability\n", "", text, flags=re.S
    )
    active_lines = [ln for ln in stripped_text.splitlines() if not ln.lstrip().startswith("#")]
    active_text = "\n".join(active_lines)
    for frag in FORBIDDEN_FRAGMENTS:
        if frag in active_text:
            raise RuntimeError(f"REFUSING TEST START: forbidden real path/command {frag!r} in {script_path}")

    assigns: dict[str, str] = {}
    for ln in [l for l in text.splitlines() if not l.lstrip().startswith("#")]:
        m = re.match(r"^([A-Z_]+)=(.+)$", ln)
        if m:
            assigns[m.group(1)] = m.group(2).strip().strip('"').strip("'")

    if kind == "launcher":
        for var in ("SSH", "LOCK", "CERT", "KEY", "OUTROOT", "SNAPROOT", "STOPFILE", "PP_MID", "PP_PSU"):
            val = assigns.get(var, "")
            if not val or not _is_inside(val, root_res):
                raise RuntimeError(f"REFUSING TEST START: launcher {var}={val!r} is not inside {tmp_root}")
        cert_p = Path(assigns["CERT"])
        if cert_p.exists() and not cert_p.is_symlink():
            try:
                cb = cert_p.read_bytes()
                if b"ssh-ed25519-cert" in cb or b"PRIVATE KEY" in cb:
                    raise RuntimeError(f"REFUSING TEST START: {cert_p} looks like a real cert/key")
            except PermissionError:
                pass
        key_p = Path(assigns["KEY"])
        if key_p.exists() and b"PRIVATE KEY" in key_p.read_bytes():
            raise RuntimeError(f"REFUSING TEST START: {key_p} looks like a real private key")
    elif kind == "login":
        for var in ("DEPLOY_FOLDER", "STAGE_FOLDER", "WORK_FOLDER", "URL", "NHOME", "JPATH"):
            val = assigns.get(var, "")
            if not val or not _is_inside(val, root_res):
                raise RuntimeError(f"REFUSING TEST START: login {var}={val!r} is not inside {tmp_root}")
    elif kind == "fetch":
        val = assigns.get("REMOTE_BASE", "")
        if not val or not _is_inside(val, root_res):
            raise RuntimeError(f"REFUSING TEST START: fetch REMOTE_BASE={val!r} is not inside {tmp_root}")

    if env is not None:
        path_val = env.get("PATH", "")
        first_dir = path_val.split(":")[0] if path_val else ""
        if not first_dir or not _is_inside(first_dir, root_res):
            raise RuntimeError(f"REFUSING TEST START: PATH={path_val!r} does not start inside {tmp_root}")


# --- Slurm stand-in implementation (invoked via CLI from wrapper scripts under env -i)

def _norm_time(val: str) -> str:
    if re.fullmatch(r"[0-9]+", val):
        mins = int(val)
        return f"{mins // 60:02d}:{mins % 60:02d}:00"
    parts = val.split(":")
    if len(parts) == 2:
        return f"00:{int(parts[0]):02d}:{int(parts[1]):02d}"
    if len(parts) == 3:
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}:{int(parts[2]):02d}"
    return val


_SBATCH_SHORT = {
    "q": "qos",
    "J": "job-name",
    "t": "time",
    "A": "account",
    "C": "constraint",
    "p": "partition",
    "n": "ntasks",
    "c": "cpus-per-task",
    "G": "gpus",
    "a": "array",
    "D": "chdir",
    "N": "nodes",
    "o": "output",
    "e": "error",
    "H": "hold",
}


def _norm_sbatch_key(raw: str) -> str:
    k = raw.lstrip("-")
    return _SBATCH_SHORT.get(k, k)


_SBATCH_VALUE = {"qos", "job-name", "time", "nodes", "output", "error", "mem", "account", "constraint", "partition",
                 "ntasks", "ntasks-per-node", "cpus-per-task", "gpus", "gpus-per-node", "export", "array", "chdir"}
_SBATCH_FLAG = {"exclusive", "no-requeue", "requeue", "parsable", "hold"}


def _parse_sbatch_opts(argv: list[str]) -> tuple[dict[str, str], list[str]]:
    """(options, the rest from the first word that is no option). An option it doesn't know is an error: a guess could
    take the option's value for the job script."""
    opts: dict[str, str] = {}
    i = 0
    while i < len(argv) and argv[i].startswith("-"):
        k, eq, v = argv[i].partition("=")
        key = _norm_sbatch_key(k)
        if key in _SBATCH_FLAG:
            opts[key] = v
        elif key not in _SBATCH_VALUE:
            raise ValueError(f"the sbatch stand-in doesn't know {argv[i]!r}")
        elif eq:
            opts[key] = v
        elif i + 1 < len(argv):
            i += 1
            opts[key] = argv[i]
        else:
            raise ValueError(f"missing value for {argv[i]}")
        i += 1
    return opts, argv[i:]


def _parse_sbatch_args(argv: list[str]) -> tuple[dict[str, str], str, list[str]]:
    opts, rest = _parse_sbatch_opts(argv)
    if not rest:
        raise ValueError("sbatch: missing job script")
    return opts, rest[0], rest[1:]


def _read_sbatch_headers(script: Path) -> dict[str, str]:
    """The #SBATCH lines before the script's first command: Slurm ignores any after it."""
    headers: dict[str, str] = {}
    for ln in script.read_text(encoding="utf-8").splitlines():
        if ln.strip() and not ln.startswith("#"):
            break
        if ln.startswith("#SBATCH"):
            opts, rest = _parse_sbatch_opts(shlex.split(ln[len("#SBATCH"):], comments=True))
            if rest:
                raise ValueError(f"cannot read {ln!r}")
            headers.update(opts)
    return headers


def _slurm_sbatch(state_dir: Path, argv: list[str]) -> int:
    """Takes the job in. Like Slurm it keeps a copy of the script as it is now, and runs that. The job runs at once, before
    sbatch returns, unless it is held (--hold, also in the script) or the file <state folder>/hold-all exists: then it waits for `start`."""
    state_dir.mkdir(parents=True, exist_ok=True)
    jobs_dir = state_dir / "jobs"
    jobs_dir.mkdir(exist_ok=True)
    (state_dir / "sbatch-argv").write_text("\n".join(argv) + ("\n" if argv else ""), encoding="utf-8")
    (state_dir / "sbatch-env").write_text(
        "\n".join(f"{k}={v}" for k, v in sorted(os.environ.items())) + "\n", encoding="utf-8"
    )
    override_p = state_dir / "sbatch-override.json"
    if override_p.is_file():
        ov = json.loads(override_p.read_text(encoding="utf-8"))
        if ov.get("stdout"):
            sys.stdout.write(ov["stdout"])
        if ov.get("stderr"):
            sys.stderr.write(ov["stderr"])
        if ov.get("exit_only", False):
            return int(ov.get("rc", 1))

    opts, script_str, script_args = _parse_sbatch_args(argv)
    script = Path(script_str)
    if not script.is_file():
        print(f"sbatch: error: script not found: {script}", file=sys.stderr)
        return 1
    hdr = _read_sbatch_headers(script)
    merged = dict(hdr)
    merged.update(opts)

    id_file = state_dir / "next_id"
    jid = int(id_file.read_text().strip()) if id_file.is_file() else 1001
    id_file.write_text(str(jid + 1), encoding="utf-8")

    jname = merged.get("job-name") or script.name
    qos = merged.get("qos") or "default"
    nodes = merged.get("nodes") or "1"
    tlimit = _norm_time(merged.get("time") or "00:10:00")
    mem = merged.get("mem") or "1G"
    out_pat = merged.get("output") or str(state_dir / f"slurm-{jid}.out")
    err_pat = merged.get("error") or out_pat
    cwd = Path(merged.get("chdir") or os.getcwd()).absolute()
    out_file = cwd / out_pat.replace("%j", str(jid))
    err_file = cwd / err_pat.replace("%j", str(jid))
    out_file.parent.mkdir(parents=True, exist_ok=True)
    err_file.parent.mkdir(parents=True, exist_ok=True)

    meta = {
        "JobId": str(jid),
        "JobName": jname,
        "QOS": qos,
        "NumNodes": str(nodes),
        "TimeLimit": tlimit,
        "Mem": mem,
        "State": "PENDING",
        "Reason": "JobHeldUser" if "hold" in merged else "Priority",
        "ExitCode": "0:0",
        "Args": script_args,
        "Script": str(script),
        "Out": str(out_file),
        "Err": str(err_file),
        "Cwd": str(cwd),
        "Env": dict(os.environ),
    }
    shutil.copyfile(script, jobs_dir / f"{jid}.sh")
    (jobs_dir / f"{jid}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    if "hold" not in merged and not (state_dir / "hold-all").exists():
        _slurm_start(state_dir, [str(jid)])
    print(jid if "parsable" in opts else f"Submitted batch job {jid}")
    return 0


_JOB_MARK = "LAUNCH_KIT_JOB"   # in the environment of every job and so of all it starts: the job's file in the state folder


def _mark(state_dir: Path, jid: str = "") -> str:
    """the mark of one job, up to its end; without a number the start of every mark of this state folder"""
    return f"{state_dir.resolve()}/jobs/" + (f"{jid}.sh\0" if jid else "")


def _job_pids(mark: str, sid: int = -1) -> list[int]:
    """The processes of a job: in its session, or with its mark in their environment. A process group isn't enough:
    `timeout` makes its own. Only a process with its own session and an emptied environment stays unseen."""
    want, pids = f"\0{_JOB_MARK}={mark}".encode(), []
    for p in Path("/proc").glob("[0-9]*"):
        try:
            state, _, _, session = (p / "stat").read_text(errors="replace").rpartition(")")[2].split()[:4]
            if state not in "ZX" and int(p.name) != os.getpid() and (int(session) == sid or want in b"\0" + (p / "environ").read_bytes()):
                pids.append(int(p.name))
        except OSError:   # it has ended, or it belongs to someone else
            pass
    return pids


def _signal(pids: list[int], sig: int) -> None:
    for pid in pids:
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            pass


def _end_job(mark: str, sid: int = -1) -> None:
    """Kills until two looks in a row find nothing: a process can start another one during a look."""
    end, empty = time.monotonic() + 20, 0
    while empty < 2:
        pids = _job_pids(mark, sid)
        empty = 0 if pids else empty + 1
        _signal(pids, signal.SIGKILL)
        if time.monotonic() > end:
            raise RuntimeError(f"parts of a job still run: {pids}")
        time.sleep(0.005)


def _slurm_start(state_dir: Path, argv: list[str]) -> int:
    """No Slurm command, but what the scheduler does: start JOBID [--kill-when PATTERN [--signal KILL|TERM] [--state S]]

    Runs a waiting job to its end. With --kill-when it kills the job and all it started as soon as a file matches PATTERN,
    by default without a warning; with --signal TERM the job gets one second first. The job's state is then S (default
    TIMEOUT). Its exit code stays 0:0 on purpose, the hardest case for a script that only looks there.
    Exit 0: it ended, or was killed as asked. Exit 3: it ended before it could be killed, so a test that wants a killed
    run can't pass by chance. Exit 2: it can't be started."""
    jid, opt = argv[0], {"--kill-when": "", "--signal": "KILL", "--state": "TIMEOUT"}
    rest = argv[1:]
    if len(rest) % 2 or any(k not in opt for k in rest[::2]) or (rest and "--kill-when" not in rest[::2]):
        raise ValueError(f"start: cannot read {rest}")
    opt.update(zip(rest[::2], rest[1::2]))
    sig = {"KILL": signal.SIGKILL, "TERM": signal.SIGTERM}[opt["--signal"]]
    job_file = state_dir / "jobs" / f"{jid}.json"
    if not job_file.is_file():
        print(f"start: no job {jid}", file=sys.stderr)
        return 2
    meta = json.loads(job_file.read_text(encoding="utf-8"))
    if meta["State"] != "PENDING" or meta["Reason"] == "JobHeldUser":
        print(f"start: job {jid} is {meta['State']} ({meta['Reason']})", file=sys.stderr)
        return 2
    if opt["--kill-when"] and glob.glob(opt["--kill-when"], recursive=True):
        print(f"start: {opt['--kill-when']} exists before the job starts", file=sys.stderr)
        return 2

    def record(state: str, code: str) -> None:
        if json.loads(job_file.read_text(encoding="utf-8"))["State"] == "CANCELLED":
            return   # scancel came while it ran
        meta.update(State=state, Reason="None", ExitCode=code)
        job_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    record("RUNNING", "0:0")
    env = dict(meta["Env"])
    mark = _mark(state_dir, jid)
    env.update({
        _JOB_MARK: mark.rstrip("\0"),
        "SLURM_JOB_ID": jid,
        "SLURM_JOB_NAME": meta["JobName"],
        "SLURM_NNODES": meta["NumNodes"],
        "SLURM_JOB_QOS": meta["QOS"],
    })
    stubs = state_dir.parent / "bin"
    if stubs.is_dir():
        env["PATH"] = f"{stubs}:/usr/bin:/bin"
    with open(meta["Out"], "wb") as fout, open(meta["Err"], "wb") as ferr:
        proc = subprocess.Popen(
            ["/bin/bash", str(state_dir / "jobs" / f"{jid}.sh"), *meta["Args"]],
            stdin=subprocess.DEVNULL,
            stdout=fout,
            stderr=subprocess.STDOUT if meta["Out"] == meta["Err"] else ferr,
            env=env,
            cwd=meta["Cwd"],
            start_new_session=True,
        )
    killed = False
    try:
        while opt["--kill-when"] and proc.poll() is None:
            if glob.glob(opt["--kill-when"], recursive=True):
                others = [p for p in _job_pids(mark, proc.pid) if p != proc.pid]
                alive = proc.poll() is None
                _signal([proc.pid] * alive + others, sig)   # its own shell first, or it could go on after a killed step
                if sig == signal.SIGTERM:
                    try:
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                # a job that had just ended by itself was not killed; one that stops cleanly at the warning was
                killed = proc.wait() == -signal.SIGKILL if sig == signal.SIGKILL else alive
                break
            time.sleep(0.005)
        rc = proc.wait()
    finally:   # as Slurm does: whatever the job started and left running ends with it
        _end_job(mark, proc.pid)
    if killed:
        record(opt["--state"], "0:0")
        return 0
    record("COMPLETED" if rc == 0 else "FAILED", f"{rc}:0" if rc >= 0 else f"0:{-rc}")
    if opt["--kill-when"]:
        print(f"start: job {jid} ended with {rc} before it could be killed", file=sys.stderr)
        return 3
    return 0


def _slurm_scontrol(state_dir: Path, argv: list[str]) -> int:
    ov_p = state_dir / "scontrol-override.json"
    if ov_p.is_file():
        ov = json.loads(ov_p.read_text(encoding="utf-8"))
        if ov.get("stdout"):
            print(ov["stdout"])
        return int(ov.get("rc", 0))
    if len(argv) >= 3 and argv[0] == "show" and argv[1] == "job":
        jid = argv[2]
        jf = state_dir / "jobs" / f"{jid}.json"
        if not jf.is_file():
            print(f"slurm_load_jobs error: Invalid job id specified", file=sys.stderr)
            return 1
        m = json.loads(jf.read_text(encoding="utf-8"))
        print(
            f"JobId={m['JobId']} JobName={m['JobName']} UserId=test QOS={m['QOS']} "
            f"NumNodes={m['NumNodes']} TimeLimit={m['TimeLimit']} JobState={m['State']} Reason={m['Reason']}"
        )
        return 0
    if len(argv) == 2 and argv[0] == "release":
        jf = state_dir / "jobs" / f"{argv[1]}.json"
        m = json.loads(jf.read_text(encoding="utf-8")) if jf.is_file() else {}
        if m.get("State") != "PENDING":
            print(f"scontrol: job {argv[1]} is not waiting", file=sys.stderr)
            return 1
        m["Reason"] = "Priority"
        jf.write_text(json.dumps(m, indent=2), encoding="utf-8")
        return 0
    return 1


def _slurm_squeue(state_dir: Path, argv: list[str]) -> int:
    ov_p = state_dir / "squeue-override.txt"
    if ov_p.is_file():
        sys.stdout.write(ov_p.read_text(encoding="utf-8"))
        return 0
    jobs_dir = state_dir / "jobs"
    if not jobs_dir.is_dir():
        return 0
    fmt = None
    target_j = None
    i = 0
    while i < len(argv):
        if argv[i] == "-o" and i + 1 < len(argv):
            fmt = argv[i + 1]
            i += 2
        elif argv[i] == "-j" and i + 1 < len(argv):
            target_j = argv[i + 1]
            i += 2
        else:
            i += 1
    for jf in sorted(jobs_dir.glob("*.json")):
        m = json.loads(jf.read_text(encoding="utf-8"))
        if target_j and m["JobId"] != target_j:
            continue
        if not target_j and m["State"] not in ("PENDING", "RUNNING"):
            continue
        if fmt == "%i %j":
            print(f"{m['JobId']} {m['JobName']}")
        else:
            print(f"{m['JobId']}|{m['JobName']}|{m['State']}|{m['Reason']}|N/A|{m['QOS']}|{m['TimeLimit']}|{m['NumNodes']}")
    return 0


def _slurm_scancel(state_dir: Path, argv: list[str]) -> int:
    (state_dir / "scancel-argv").write_text(" ".join(argv) + "\n", encoding="utf-8")
    for jid in argv:
        jf = state_dir / "jobs" / f"{jid}.json"
        if jf.is_file():
            m = json.loads(jf.read_text(encoding="utf-8"))
            if m["State"] in ("PENDING", "RUNNING"):
                m["State"] = "CANCELLED"
                jf.write_text(json.dumps(m, indent=2), encoding="utf-8")
                _end_job(_mark(state_dir, jid))
    return 0


def _slurm_sacct(state_dir: Path, argv: list[str]) -> int:
    ov_p = state_dir / "sacct-override.txt"
    if ov_p.is_file():
        sys.stdout.write(ov_p.read_text(encoding="utf-8"))
        return 0
    target_j = None
    for i, a in enumerate(argv):
        if a == "-j" and i + 1 < len(argv):
            target_j = argv[i + 1]
    if not target_j:
        return 1
    jf = state_dir / "jobs" / f"{target_j}.json"
    if not jf.is_file():
        return 0
    m = json.loads(jf.read_text(encoding="utf-8"))
    print(f"{m['JobId']}|{m['JobName']}|{m['State']}|{m['ExitCode']}|2026-12-24T00:00:00|2026-12-24T00:00:01|1|{m['NumNodes']}")
    return 0


def _slurm_cli(argv: list[str]) -> int:
    cmd = argv[0]
    if argv[1] != "--state-dir":
        return 2
    state_dir = Path(argv[2])
    rest = argv[3:]
    if rest and rest[0] == "--":
        rest = rest[1:]
    handlers = {
        "sbatch": _slurm_sbatch,
        "scontrol": _slurm_scontrol,
        "squeue": _slurm_squeue,
        "scancel": _slurm_scancel,
        "sacct": _slurm_sacct,
        "start": _slurm_start,
    }
    return handlers[cmd](state_dir, rest)


# --- Old access times: they show whether a run read a file it should have left alone

def _in_closed_box() -> bool:
    """No network but the loopback: a test box, never a real machine. It can't see whether real folders are mounted in the box
    so that it may write to them: whoever builds the box mounts them read-only."""
    try:
        lines = Path("/proc/net/dev").read_text(encoding="utf-8").splitlines()[2:]
    except OSError:
        return False
    return all(ln.partition(":")[0].strip() == "lo" for ln in lines)


def set_old_access_times(paths: list[Path], record: Path, days: int = 60) -> int:
    """Gives each file an old access time and writes them to `record`; files_read() then names the files read since.

    It changes access times, so it works only on files below this user's private temporary folder or in a closed box, and
    refuses before it changes any. It also makes sure that the file system notes a read at all: some are mounted so that
    they don't. A program that opens a file with O_NOATIME leaves no trace; that is what protected files ask for."""
    files: list[Path] = []
    for p in paths:
        p = Path(p).resolve(strict=True)
        files += sorted(f.resolve() for f in p.rglob("*") if f.is_file()) if p.is_dir() else [p]
    base = Path(private_tmp_base())
    outside = [f for f in files if base not in f.parents]
    if outside and not _in_closed_box():
        raise ValueError(f"not a test file: {outside[0]}")
    empty = [f for f in files if f.stat().st_size == 0]
    if not files or empty:
        raise ValueError(f"an empty file can't show a read: {empty[0]}" if empty else "no files")
    want: dict[str, int] = {}
    for f in files:
        for probe in (True, False):
            st = f.stat()
            os.utime(f, ns=(st.st_mtime_ns - days * 86400 * 10**9, st.st_mtime_ns))
            if probe:
                old = f.stat().st_atime_ns
                f.read_bytes()
                if f.stat().st_atime_ns == old:
                    raise ValueError(f"the file system doesn't note that {f} was read")
        want[str(f)] = f.stat().st_atime_ns
    record.write_text(json.dumps(want, indent=2), encoding="utf-8")
    return len(want)


def files_read(record: Path) -> list[str]:
    """the recorded files that were read since (or are gone)"""
    want = json.loads(record.read_text(encoding="utf-8"))
    return [f for f, t in want.items() if not Path(f).is_file() or Path(f).stat().st_atime_ns != t]


def _access_times_cli(argv: list[str]) -> int:
    """old RECORD PATH... | read RECORD (exit 1 and their names if any was read)"""
    if len(argv) >= 3 and argv[0] == "old":
        print(f"{set_old_access_times([Path(a) for a in argv[2:]], Path(argv[1]))} files with an old access time")
        return 0
    if len(argv) == 2 and argv[0] == "read":
        names = files_read(Path(argv[1]))
        print("\n".join(f"READ {n}" for n in names) or "none was read")
        return 1 if names else 0
    raise ValueError("usage: --access-times old RECORD PATH... | read RECORD")


# --- A setting that the job ignores, in the simplest way: a number typed in place of the variable

_TYPED = re.compile(r"""(--mem(?:-per-cpu|-per-gpu)?|--time)(?:["'\s,=]+)\d""")
_TYPED_HEADER = re.compile(r"#SBATCH\b.*\s-t\s*\d")
_TYPED_SHORT = re.compile(r"""\s-t\s*["']?\d""")
_SLURM_COMMAND = re.compile(r"\b(?:sbatch|srun|salloc)\b|\s--(?:mem|time|nodes|ntasks|qos|job-name|parsable)\b")
_USES_SLURM = re.compile(r"\b(?:sbatch|srun|salloc)\b", re.I)


def _whole_commands(text: str) -> list[tuple[int, str]]:
    """each command that isn't a comment, with the lines it goes on in (backslash at the end), and its first line's number"""
    got, start, buf = [], 0, ""
    for n, line in enumerate(text.splitlines(), 1):
        if not buf and line.lstrip().startswith("#"):
            continue
        start = start if buf else n
        buf += line
        if line.endswith("\\"):
            buf = buf[:-1] + " "
            continue
        got.append((start, buf))
        buf = ""
    return got + ([(start, buf)] if buf else [])


def ignored_settings(spec: launch_kit.PackageSpec) -> list[str]:
    """Where the package's files give Slurm a typed memory or time limit, or set one and never use it. It can't catch
    everything: a number that reaches Slurm in another way is for whoever reads the package."""
    bound = {rel: b.decode("utf-8", "replace") for rel, b in launch_kit._bound_bytes(spec).items()}
    folder, login = spec.path.parent, spec.scalars["login"]
    files = {name: (folder / name).read_text(encoding="utf-8") for name in (login, spec.scalars["fetch"])}
    settings = [bound[b.path] for b in spec.bound if b.kind == "settings"]
    found = []
    for name, text in {**bound, **files}.items():
        if not _USES_SLURM.search(text):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            code = not line.lstrip().startswith("#") or line.startswith("#SBATCH")
            if code and (_TYPED.search(line) or _TYPED_HEADER.search(line)):
                found.append(f"{name} line {n}: a typed number in place of the setting: {line.strip()[:120]}")
        for n, command in _whole_commands(text):
            for part in re.split(r"[;|&]+", command):
                short = _TYPED_SHORT.search(part)
                if short and _SLURM_COMMAND.search(part):
                    found.append(f"{name} line {n}: a typed number in place of the setting:{short.group(0)}")
    for key in ("memory", "slurm_time_limit"):
        if any(key in launch_kit._names_set({"": t}) for t in settings):
            continue   # the job's own program reads it from there
        names = {got[1] for got in map(launch_kit._setting_line, files[login].splitlines()) if got and got[0] == key}
        code = "\n".join(ln for ln in files[login].splitlines() if not ln.lstrip().startswith("#"))
        if not any(re.search(rf"\$(?:{v}\b|\{{{v}\}})", code) for v in names):
            found.append(f"{login}: " + (f"sets {key} but never uses it" if names else f"doesn't set {key}"))
    return found


# --- Test Harness

class StandInHarness:
    """Isolated temporary environment with git, ssh, Slurm, machine, and clock stand-ins."""

    def __init__(self, prefix: str = "lk-"):
        self.d = Path(mkdtemp(prefix))
        self.bin = self.d / "bin"
        self.jbin = self.d / "jbin"
        self.slurm = self.d / "slurm"
        self.priv = self.d / "priv"
        self.cert_dir = self.d / "cert"
        self.out = self.d / "out"
        self.remote_base = self.d / "remote"
        self.src = self.d / "src"
        self.pkg_dir = self.d / "pkg"
        self.mid_file = self.d / "machine-id"
        self.psu_dir = self.d / "power_supply"
        self.lock_file = self.d / "window.lock"
        self.stop_file = self.d / "NERSC-STOP"
        self.cert = self.cert_dir / "k-cert.pub"
        self.key = self.cert_dir / "k"

        for p, mode in ((self.bin, 0o755), (self.jbin, 0o755), (self.slurm, 0o755),
                        (self.priv, 0o700), (self.cert_dir, 0o700), (self.remote_base, 0o755),
                        (self.psu_dir, 0o755), (self.pkg_dir, 0o755)):
            p.mkdir(mode=mode)
        self.cert.write_text("stand-in cert\n", encoding="utf-8")
        os.chmod(self.cert, 0)
        self.key.write_text("stand-in key\n", encoding="utf-8")
        os.chmod(self.key, 0o600)

        self._init_fleet_repo()
        self.setup_machine_id(DEFAULT_MID)
        self._install_standins()
        self.set_cert(hours=6)
        self.set_ssh_mode("stub")

    def _init_fleet_repo(self) -> None:
        git(self.d, "init", "-q", "-b", "main")
        self.commit_fleet_hosts(f"{DEFAULT_MID}\tfleet-test-host\t2026-12-24\tRULING\n")

    def commit_fleet_hosts(self, content: str | None) -> None:
        hp = self.d / HOSTS_REL
        if content is None:
            if hp.exists():
                hp.unlink()
                git(self.d, "rm", "-q", HOSTS_REL)
                git(self.d, "commit", "-q", "-m", "remove fleet-hosts")
            return
        hp.parent.mkdir(parents=True, exist_ok=True)
        hp.write_text(content, encoding="utf-8")
        git(self.d, "add", "-f", HOSTS_REL)
        git(self.d, "commit", "-q", "--allow-empty", "-m", "fleet-hosts")

    def setup_machine_id(self, mid: str | None = DEFAULT_MID) -> None:
        if mid is None:
            self.mid_file.unlink(missing_ok=True)
        else:
            self.mid_file.write_text(mid + "\n", encoding="utf-8")

    def set_battery(self, present: bool = False) -> None:
        bat = self.psu_dir / "BAT0"
        if present:
            bat.mkdir(exist_ok=True)
        else:
            if bat.exists():
                bat.rmdir()

    def set_clock_offset(self, seconds: int) -> None:
        (self.d / "clock-offset").write_text(str(seconds), encoding="utf-8")

    def set_stop_file(self, mode: str | None) -> None:
        if self.stop_file.exists() or self.stop_file.is_symlink():
            self.stop_file.unlink()
        if mode == "file":
            self.stop_file.write_text("stop\n", encoding="utf-8")
        elif mode == "symlink":
            self.stop_file.symlink_to(self.d / "nowhere")

    def stub(self, rel: str, body: str) -> Path:
        p = self.d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"#!/bin/bash\nD={self.d}\n{body}\n", encoding="utf-8")
        p.chmod(0o755)
        return p

    def _install_standins(self) -> None:
        self.stub("bin/pmset", "echo \"Now drawing from 'AC Power'\"")
        # Clock stand-in supporting optional integer clock-offset when -d is not passed
        self.stub(
            "bin/date",
            'if [ -f "$D/clock-offset" ]; then\n'
            '  has_d=0; for a in "$@"; do case "$a" in -d|--date*) has_d=1 ;; esac; done\n'
            '  if [ "$has_d" = 0 ]; then\n'
            '    exec /usr/bin/date -d "@$(( $(/usr/bin/date +%s) + $(cat "$D/clock-offset") ))" "$@"\n'
            '  fi\n'
            'fi\n'
            'exec /usr/bin/date "$@"\n',
        )
        # Slurm stand-ins in bin and jbin
        py_exec = "/usr/bin/python3 -B"
        for name in ("sbatch", "scontrol", "squeue", "scancel", "sacct"):
            body = f'exec {py_exec} "{Path(__file__).resolve()}" --slurm {name} --state-dir "$D/slurm" -- "$@"\n'
            self.stub(f"bin/{name}", body)
            self.stub(f"jbin/{name}", body)

    def hold_jobs(self, on: bool = True) -> None:
        """from now on a submitted job waits for start_job()"""
        if on:
            (self.slurm / "hold-all").touch()
        else:
            (self.slurm / "hold-all").unlink(missing_ok=True)

    def start_job(self, jid: str, *args: str) -> tuple[int, str]:
        """(exit code, message) of the stand-in's `start`; args as in _slurm_start"""
        r = subprocess.run(["/usr/bin/python3", "-B", str(Path(__file__).resolve()), "--slurm", "start", "--state-dir", str(self.slurm),
                            "--", jid, *args], capture_output=True, text=True, timeout=120)
        return r.returncode, r.stderr

    def set_cert(self, hours: float | None = 6, body: str | None = None) -> None:
        if body is None:
            end = utc_str(datetime.now(timezone.utc) + timedelta(hours=hours or 0))
            body = (
                'printf "%s\\n" "$@" > "$D/keygen-argv"\n'
                f'printf "Type: ssh-ed25519-cert-v01@openssh.com user certificate\\n'
                f'        Valid: from 2026-12-15T00:00:00 to {end}\\n"'
            )
        self.stub("bin/ssh-keygen", body)

    def set_ssh_mode(self, mode: str = "stub", out: bytes | str = b"", err: bytes | str = b"", rc: int = 0) -> None:
        self.ssh_mode = mode
        if mode == "stub":
            (self.d / "ssh-out").write_bytes(out.encode() if isinstance(out, str) else out)
            (self.d / "ssh-err").write_bytes(err.encode() if isinstance(err, str) else err)
            (self.d / "ssh-rc").write_text(f"{rc}\n", encoding="utf-8")
            self.stub(
                "bin/ssh",
                'echo x >> "$D/ssh-calls"; printf "%s\\n" "$@" > "$D/ssh-argv"\n'
                'cat > "$D/ssh-stdin"\n'
                '[ -f "$D/ssh-out" ] && cat "$D/ssh-out"\n'
                '[ -f "$D/ssh-err" ] && cat "$D/ssh-err" >&2\n'
                'exit "$(cat "$D/ssh-rc" 2>/dev/null || echo 0)"\n',
            )
        elif mode == "exec":
            self.stub(
                "bin/ssh",
                'echo x >> "$D/ssh-calls"; printf "%s\\n" "$@" > "$D/ssh-argv"\n'
                'cat > "$D/ssh-stdin"\n'
                'rcmd="${@: -1}"\n'
                'env -i PATH="$D/jbin:$D/bin:/usr/bin:/bin" HOME="$D/remote_home" TMPDIR="$D/tmp" '
                '/bin/bash -c "$rcmd" < "$D/ssh-stdin"\n',
            )
            (self.d / "remote_home").mkdir(exist_ok=True)
            (self.d / "tmp").mkdir(exist_ok=True)
        else:
            raise ValueError(f"unknown ssh mode {mode!r}")

    def write_window_blocks(self, *blocks: str) -> None:
        self.lock_file.write_text("\n".join(blocks), encoding="utf-8")

    @staticmethod
    def make_window_block(token: str, families: str = "-", lb: str | None = None, lines: int = 7) -> str:
        lb = lb or utc_str(datetime.now(timezone.utc) + timedelta(minutes=50)) + "Z"
        rows = [
            f"token={token}",
            "lane=test-lane",
            "issued_utc=2026-12-24T00:00:00Z",
            f"launch_by_utc={lb}",
            "reserve=cpu=0 gpu=0",
            "fence=" + "a" * 64,
            f"families={families}",
        ]
        return "\n".join(rows[:lines]) + "\n"

    def install_package_copy(self, pkg_src_dir: Path, spec: launch_kit.PackageSpec, rewrite_scripts: bool = True) -> Path:
        """Copy generated launcher + login + fetch into self.pkg_dir and rewrite all paths to stand-ins."""
        login_dst = self.pkg_dir / spec.scalars["login"]
        fetch_dst = self.pkg_dir / spec.scalars["fetch"]
        launcher_dst = self.pkg_dir / spec.scalars["launcher"]
        shutil.copy2(pkg_src_dir / spec.scalars["login"], login_dst)
        shutil.copy2(pkg_src_dir / spec.scalars["fetch"], fetch_dst)
        shutil.copy2(pkg_src_dir / spec.scalars["launcher"], launcher_dst)

        if rewrite_scripts:
            login_text = rewrite_block(
                login_dst.read_text(encoding="utf-8"),
                dict(
                    DEPLOY_FOLDER=str(self.remote_base / spec.scalars["deploy_folder"]),
                    STAGE_FOLDER=str(self.remote_base / spec.scalars["stage_folder"]),
                    WORK_FOLDER=str(self.remote_base / spec.scalars["work_folder"]),
                    URL=str(self.src),
                    NHOME=str(self.d / "remote_home"),
                    JPATH=f"{self.jbin}:{self.bin}:/usr/bin:/bin",
                ),
            )
            login_dst.write_text(login_text, encoding="utf-8")
            fetch_text = rewrite_block(
                fetch_dst.read_text(encoding="utf-8"),
                dict(REMOTE_BASE=str(self.remote_base)),
            )
            fetch_dst.write_text(fetch_text, encoding="utf-8")

        conn_text = rewrite_block(
            launcher_dst.read_text(encoding="utf-8"),
            dict(
                SSH=str(self.bin / "ssh"),
                PMSET=str(self.bin / "pmset"),
                LOCK=str(self.lock_file),
                CERT=str(self.cert),
                KEY=str(self.key),
                OUTROOT=str(self.out),
                CAFF="/usr/bin/env",
                SNAPROOT=str(self.priv / "snap"),
                REPOROOT=str(self.src),
                STOPFILE=str(self.stop_file),
            ),
        )
        conn_text = rewrite_power_paths(conn_text, self.mid_file, self.psu_dir)
        # Re-pin SL_SHA/SF_SHA if login/fetch were rewritten for execution tests
        if rewrite_scripts:
            sl_sha = sha(login_dst.read_bytes())
            sf_sha = sha(fetch_dst.read_bytes())
            conn_text = re.sub(r"^SL_SHA=.*$", f"SL_SHA={sl_sha}", conn_text, flags=re.M)
            conn_text = re.sub(r"^SF_SHA=.*$", f"SF_SHA={sf_sha}", conn_text, flags=re.M)
        launcher_dst.write_text(conn_text, encoding="utf-8")
        launcher_dst.chmod(0o755)
        self.launcher_copy = launcher_dst
        self.login_copy = login_dst
        self.fetch_copy = fetch_dst
        return launcher_dst

    def run_launcher(self, *args: str, sha_of: str | None = None, launcher: Path | None = None) -> tuple[int, str]:
        target = launcher or self.launcher_copy
        env = dict(os.environ, PATH=f"{self.bin}:/usr/bin:/bin")
        assert_safe_test_copy(target, self.d, env=env, kind="launcher")
        if self.ssh_mode == "exec":   # the ssh stand-in will run what it receives
            assert_safe_test_copy(self.login_copy, self.d, kind="login")
            assert_safe_test_copy(self.fetch_copy, self.d, kind="fetch")
        g = sha(target.read_bytes()) if sha_of is None else sha_of
        r = subprocess.run(["bash", str(target), g, *args], capture_output=True, text=True, env=env, timeout=60)
        calls = self.d / "ssh-calls"
        n = len(calls.read_text().splitlines()) if calls.exists() else 0
        calls.unlink(missing_ok=True)
        if n > 1:
            raise AssertionError(f"one call of the launcher connected {n} times")
        return r.returncode, r.stdout + r.stderr

    def contacted(self) -> bool:
        return (self.d / "ssh-argv").exists()

    def clear_contact(self) -> None:
        for name in ("ssh-argv", "ssh-stdin", "keygen-argv"):
            (self.d / name).unlink(missing_ok=True)
        shutil.rmtree(self.out, ignore_errors=True)

    def cleanup(self) -> None:
        _end_job(_mark(self.slurm))   # a failed test may leave a job of this harness running
        for r, ds, fs in os.walk(self.d):
            for x in ds:
                try:
                    os.chmod(os.path.join(r, x), 0o755)
                except OSError:
                    pass
            for x in fs:
                try:
                    os.chmod(os.path.join(r, x), 0o644)
                except OSError:
                    pass
        shutil.rmtree(self.d, ignore_errors=True)


def build_temp_package_repo(
    h: StandInHarness,
    pkg_txt_src: Path,
    pkg_rel_in_repo: str,
    repo_root_src: Path,
) -> tuple[Path, str, launch_kit.PackageSpec]:
    """Copy a package and its bound files into h.src git repo, run launch_kit.py, and commit M."""
    h.src.mkdir(exist_ok=True)
    git(h.src, "init", "-q", "-b", "main")
    pkg_dir_src, txt = pkg_txt_src.parent, pkg_txt_src.name
    spec_src = launch_kit.parse_package(pkg_txt_src, repo_root=repo_root_src)

    pkg_dst = h.src / pkg_rel_in_repo
    pkg_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pkg_txt_src, pkg_dst / txt)
    shutil.copy2(pkg_dir_src / spec_src.scalars["login"], pkg_dst / spec_src.scalars["login"])
    shutil.copy2(pkg_dir_src / spec_src.scalars["fetch"], pkg_dst / spec_src.scalars["fetch"])
    for bf in spec_src.bound:
        src_file = repo_root_src / bf.path
        dst_file = h.src / bf.path
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_file)

    ok, msg = launch_kit.generate_or_check(pkg_dst / txt, check=False)
    assert ok, msg
    git(h.src, "add", "-A")
    git(h.src, "commit", "-q", "-m", "package at M")
    m = git(h.src, "rev-parse", "HEAD").stdout.strip()
    spec_new = launch_kit.parse_package(pkg_dst / txt, repo_root=h.src)
    return pkg_dst, m, spec_new


def make_shared_launcher_tests(package_path: Path, repo_root: Path | None = None) -> type[unittest.TestCase]:
    """Return a TestCase verifying every check, order, step, and fetch rule for package_path."""
    pkg_path = package_path.resolve()
    root = repo_root.resolve() if repo_root else launch_kit.find_repo_root(pkg_path)
    pkg_rel = pkg_path.parent.relative_to(root).as_posix()

    class SharedLauncherTests(unittest.TestCase):
        TS = "20261224T120000Z"

        @classmethod
        def setUpClass(cls):
            cls._base_h = StandInHarness("lk-cls-")
            cls._base_pkg, cls._base_m, cls._base_spec = build_temp_package_repo(
                cls._base_h, pkg_path, pkg_rel, root
            )
            cls._base_h.install_package_copy(cls._base_pkg, cls._base_spec, rewrite_scripts=False)

        @classmethod
        def tearDownClass(cls):
            cls._base_h.cleanup()

        def setUp(self):
            self.h = StandInHarness("lk-shared-")
            shutil.rmtree(self.h.src, ignore_errors=True)
            shutil.copytree(self._base_h.src, self.h.src)
            self.pkg_src_in_repo = self.h.src / pkg_rel
            self.m = self._base_m
            self.spec = launch_kit.parse_package(self.pkg_src_in_repo / pkg_path.name, repo_root=self.h.src)
            # Re-install copy with REPOROOT pointing to self.h.src
            self.h.install_package_copy(self.pkg_src_in_repo, self.spec, rewrite_scripts=False)
            self.modes = {m.name: m for m in self.spec.modes}
            self.commit_mode = next(m for m in self.spec.modes if m.arg == "commit" and m.job != "-")
            self.fetch_mode = next(m for m in self.spec.modes if m.script == "fetch")
            self.set_window(self.commit_mode)

        def tearDown(self):
            self.h.cleanup()

        def tok(self, mode: launch_kit.ModeSpec) -> str:
            return f"{mode.family}{self.TS}"

        def mode_args(self, mode: launch_kit.ModeSpec, check_only: bool = True, arg: str | None = None) -> list[str]:
            v = arg if arg is not None else (self.m if mode.arg == "commit" else "4242")
            a = [self.tok(mode), mode.name, v]
            if check_only:
                a.append("--check-only")
            return a

        def set_window(self, mode: launch_kit.ModeSpec, families: str | None = None, **kw) -> None:
            fam = families if families is not None else mode.job
            self.h.write_window_blocks(self.h.make_window_block(self.tok(mode), families=fam, **kw))

        def refuses(self, rc_want: int, args: list[str], substr: str, sha_of: str | None = None) -> str:
            self.h.clear_contact()
            rc, out = self.h.run_launcher(*args, sha_of=sha_of)
            self.assertEqual(rc, rc_want, out)
            self.assertTrue(any(ln.startswith("REFUSED:") for ln in out.splitlines()), out)
            self.assertIn(substr, out)
            self.assertFalse(self.h.contacted(), "ssh ran on refusal")
            self.assertFalse(self.h.out.exists(), "OUT created on preflight refusal")
            return out

        def _break_check(self, num: int, mode: launch_kit.ModeSpec) -> tuple[int, list[str], str | None]:
            """Mutate state so check `num` fails; return (expected_rc, args, sha_of)."""
            args = self.mode_args(mode, check_only=False)
            sha_of = None
            if num == 1:
                args = [self.tok(mode), mode.name, "badarg"]
                return 2, args, sha_of
            if num == 2:
                args[0] = "ACK-COV2D-WRONG-" + self.TS
                return 2, args, sha_of
            if num == 3:
                return 3, args, "0" * 64
            if num == 4:
                self.h.set_stop_file("file")
                return 3, args, sha_of
            if num == 5:
                p = self.h.login_copy if mode.script == "login" else self.h.fetch_copy
                p.write_text(p.read_text() + "# tampered\n")
                return 3, args, sha_of
            if num == 6:
                self.h.set_battery(True)
                return 3, args, sha_of
            if num == 7:
                self.h.lock_file.unlink(missing_ok=True)
                return 3, args, sha_of
            if num == 8:
                self.h.set_cert(hours=0.2)
                return 4, args, sha_of
            if num == 9:
                t = self.h.login_copy.read_text() + "# /x/.tape/y\n"
                self.h.login_copy.write_text(t)
                c = self.h.launcher_copy.read_text()
                c = re.sub(r"^SL_SHA=.*$", f"SL_SHA={sha(t.encode())}", c, flags=re.M)
                self.h.launcher_copy.write_text(c)
                return 6, args, sha_of
            if num == 10:
                args = self.mode_args(mode, check_only=False, arg="0" * 40)
                return 7, args, sha_of
            if num == 11:
                # Create NERSC-STOP during Check 8's ssh-keygen call (after Check 4 passed)
                end = utc_str(datetime.now(timezone.utc) + timedelta(hours=6))
                self.h.set_cert(body=(
                    f'touch "{self.h.stop_file}"\n'
                    f'printf "        Valid: from 2026-12-15T00:00:00 to {end}\\n"'
                ))
                return 3, args, sha_of
            if num == 12:
                # First keygen call passes Check 8, second fails pre-connect (WALL + 300)
                now = datetime.now(timezone.utc)
                good_end = utc_str(now + timedelta(hours=6))
                short_end = utc_str(now + timedelta(seconds=100))
                self.h.set_cert(body=(
                    'n=$(cat "$D/kg-n" 2>/dev/null || echo 0); echo $((n + 1)) > "$D/kg-n"\n'
                    f'[ "$n" = 0 ] && end={good_end} || end={short_end}\n'
                    'printf "        Valid: from 2026-12-15T00:00:00 to %s\\n" "$end"'
                ))
                return 4, args, sha_of
            raise ValueError(num)

        def test_check_script_passes_and_detects_drift(self):
            ok, _ = launch_kit.generate_or_check(self.pkg_src_in_repo / pkg_path.name, check=True)
            self.assertTrue(ok)
            l_path = self.pkg_src_in_repo / self.spec.scalars["launcher"]
            orig = l_path.read_text()
            l_path.write_text(re.sub(r"^SF_SHA=.*$", "SF_SHA=" + "0" * 64, orig, flags=re.M))
            ok2, msg2 = launch_kit.generate_or_check(self.pkg_src_in_repo / pkg_path.name, check=True)
            self.assertFalse(ok2, msg2)

        def set_login(self, text: str) -> None:
            """replace the login copy and pin it, so only what the text says is wrong"""
            self.h.login_copy.write_text(text)
            c = re.sub(r"^SL_SHA=.*$", f"SL_SHA={sha(text.encode())}", self.h.launcher_copy.read_text(), flags=re.M)
            self.h.launcher_copy.write_text(c)

        def test_the_job_gets_the_memory_and_time_of_the_text_file(self):
            self.assertEqual(ignored_settings(self.spec), [])

        # --- one test per check, each with that check alone at fault
        def test_check_01_usage(self):
            for mode in self.spec.modes:
                t = self.tok(mode)
                bad = ("x", "0" * 39, "A" * 40) if mode.arg == "commit" else ("0", "0123", "12x", "1" * 13)
                good = self.mode_args(mode, check_only=False)
                for args in ([t], [t, mode.name], [*good, "--check"], [*good, "--check-only", "x"], [*good, ""],
                             [t, "nosuchmode", good[2]], *([t, mode.name, b] for b in bad)):
                    with self.subTest(mode=mode.name, args=args):
                        self.set_window(mode)
                        self.refuses(2, args, "REFUSED: ")
            self.refuses(2, self.mode_args(self.commit_mode, check_only=False), "GO sha is not 64 hex", sha_of="0" * 63)

        def test_check_02_token_family(self):
            for mode in self.spec.modes:
                bad = [self.tok(o) for o in self.spec.modes if o is not mode]
                bad += [self.tok(mode) + "x", "PENDING-" + self.tok(mode), mode.family + "20261224T1200Z"]
                for tok in bad:
                    with self.subTest(mode=mode.name, token=tok):
                        self.h.write_window_blocks(self.h.make_window_block(tok, families=mode.job))
                        self.refuses(2, [tok, *self.mode_args(mode, check_only=False)[1:]], "not a cov2d")

        def test_check_03_go_names_this_launcher(self):
            self.refuses(3, self.mode_args(self.commit_mode, check_only=False), "not the GO's", sha_of="0" * 64)

        def test_check_04_stop_file(self):
            for kind in ("file", "symlink"):
                self.h.set_stop_file(kind)
                for mode in self.spec.modes:
                    with self.subTest(kind=kind, mode=mode.name):
                        self.set_window(mode)
                        self.refuses(3, self.mode_args(mode), "NERSC-STOP exists")

        def test_check_05_script_is_the_pinned_one(self):
            for mode, copy in ((self.commit_mode, self.h.login_copy), (self.fetch_mode, self.h.fetch_copy)):
                with self.subTest(mode=mode.name):
                    self.set_window(mode)
                    copy.write_text(copy.read_text() + "# changed\n")
                    self.refuses(3, self.mode_args(mode, check_only=False), "not the pinned")
            self.assertEqual(list((self.h.priv / "snap").iterdir()), [], "a private copy was left behind")

        def test_check_07_window(self):
            mode, now = self.commit_mode, datetime.now(timezone.utc)
            t, job, B = self.tok(mode), mode.job, self.h.make_window_block
            cases = [
                ("no lock", None, "no window.lock"),
                ("another token", B(self.tok(self.fetch_mode)), "not exactly one block"),
                ("pending", B("PENDING-" + t + "-1", families=job), "not exactly one block"),
                ("token not first", "lane=x\n" + B(t, families=job), "not exactly one block"),
                ("twice", B(t, families=job) + "\n" + B(t, families=job), "not exactly one block"),
                ("6 lines", B(t, families=job, lines=6), "not the 7-line rev-13 form"),
                ("8 lines", B(t, families=job) + "extra=1\n", "not the 7-line rev-13 form"),
                ("families with a space", B(t, families=job + ", x"), "not the 7-line rev-13 form"),
                ("launch_by without Z", B(t, families=job, lb=utc_str(now + timedelta(minutes=5))), "not the 7-line rev-13 form"),
                ("launch_by passed", B(t, families=job, lb=utc_str(now - timedelta(seconds=5)) + "Z"), "is not ahead of"),
                ("another job", B(t, families="x" + job), "do not name " + job),
                ("a longer job name", B(t, families=job + "x"), "do not name " + job),
                ("no job", B(t, families="-"), "do not name " + job),
            ]
            for name, text, want in cases:
                with self.subTest(case=name):
                    self.h.lock_file.unlink(missing_ok=True)
                    if text is not None:
                        self.h.lock_file.write_text(text)
                    self.refuses(3, self.mode_args(mode, check_only=False), want)
            for m in self.spec.modes:
                if m.job == "-":
                    with self.subTest(case="a mode that submits nothing", mode=m.name):
                        self.set_window(m, families=job)
                        self.refuses(3, self.mode_args(m, check_only=False), "families must be '-'")
            with self.subTest(case="the clock passes launch_by"):
                self.set_window(mode)
                self.h.set_clock_offset(3600)
                self.refuses(3, self.mode_args(mode, check_only=False), "is not ahead of")
                self.h.set_clock_offset(0)
            with self.subTest(case="a link"):
                self.h.lock_file.rename(self.h.d / "real.lock")
                self.h.lock_file.symlink_to(self.h.d / "real.lock")
                self.refuses(3, self.mode_args(mode, check_only=False), "no window.lock")
                self.h.lock_file.unlink()
            self.h.write_window_blocks(B(self.tok(self.fetch_mode)), B("PENDING-" + t, families=job), B(t, families="a," + job))
            rc, out = self.h.run_launcher(*self.mode_args(mode))
            self.assertEqual(rc, 0, out)

        def test_check_08_certificate(self):
            good = "        Valid: from 2026-12-15T00:00:00 to 2099-01-01T00:00:00\\n"
            for name, body in (("ssh-keygen fails", "exit 1"), ("a good line, then it fails", f'printf "{good}"; exit 1'),
                               ("two Valid lines", f'printf "{good}{good}"'), ("no Valid line", 'echo "Type: x"'),
                               ("forever", 'echo "        Valid: forever"'),
                               ("another form", 'echo "        Valid: from yesterday to 2099-01-01T00:00:00"')):
                with self.subTest(case=name):
                    self.h.set_cert(body=body)
                    self.refuses(4, self.mode_args(self.commit_mode, check_only=False), "the NERSC cert has")
            for mode in self.spec.modes:   # the local limit + 1800 s, a minute under and a minute over
                self.set_window(mode)
                self.h.set_cert(hours=(mode.local + 1740) / 3600)
                with self.subTest(mode=mode.name):
                    self.refuses(4, self.mode_args(mode), f"under {mode.local + 1800}")
                    self.h.set_cert(hours=(mode.local + 1860) / 3600)
                    rc, out = self.h.run_launcher(*self.mode_args(mode))
                    self.assertEqual(rc, 0, out)

        def test_check_09_no_tape_path(self):
            self.set_login(self.h.login_copy.read_text() + "# /x/.tape/y\n")
            self.refuses(6, self.mode_args(self.commit_mode, check_only=False), "blinding:")

        def test_check_10_bound_files_at_m(self):
            mode, t = self.commit_mode, self.h.login_copy.read_text()
            args = lambda m: self.mode_args(mode, check_only=False, arg=m)   # noqa: E731
            self.refuses(7, args("0" * 40), "is not an object")
            self.refuses(7, args(git(self.h.src, "rev-parse", "HEAD^{tree}").stdout.strip()), "is a tree, not a commit")
            row = re.search(r"^[0-9a-f]{64}  \S+$", t, re.M)[0]
            digest, rel = row.split("  ")
            for new, want in (("0" * 64 + "  " + rel, f"{rel} at M is"), (row + "x", "is not a file at M"),
                              (digest, "malformed bound row"), ("", "malformed bound row")):
                with self.subTest(row=new):
                    self.set_login(t.replace(row, new))
                    self.refuses(7, args(self.m), want)
            self.set_login(re.sub(r"(<<'SUMS'\n).*?(SUMS\n)", r"\1\2", t, flags=re.S))
            self.refuses(7, args(self.m), "REFUSED: pins:")
            self.set_login(t)
            git(self.h.src, "rm", "-q", "--cached", rel)
            git(self.h.src, "commit", "-q", "-m", "without a bound file")
            self.refuses(7, args(git(self.h.src, "rev-parse", "HEAD").stdout.strip()), "is not a file at M")

        def test_pre_connect_checks(self):
            for num, want in ((11, 3), (12, 4)):
                for mode in (self.commit_mode, self.fetch_mode):
                    with self.subTest(check=num, mode=mode.name):
                        self.tearDown()
                        self.setUp()
                        self.set_window(mode)
                        _, args, _ = self._break_check(num, mode)
                        rc, out = self.h.run_launcher(*args)
                        self.assertEqual(rc, want, out)
                        self.assertIn("REFUSED: STOP before step", out)
                        self.assertFalse(self.h.contacted())
                        o, x = next(self.h.out.iterdir()), "fetch" if mode.script == "fetch" else "s"
                        self.assertEqual((o / f"{x}-rc.txt").read_text(), f"{want}\n")
                        self.assertTrue((o / f"{x}-stop.txt").read_text().strip())

        def test_a_step_sends_the_checked_copy_and_records_itself(self):
            mode = self.commit_mode
            self.h.set_ssh_mode("stub", out="remote words\n", err="remote error\n", rc=5)
            old = os.umask(0o002)
            try:
                rc, out = self.h.run_launcher(*self.mode_args(mode, check_only=False))
            finally:
                os.umask(old)
            self.assertEqual(rc, 5, out)   # the step's own exit code, and no second try
            self.assertNotIn("remote", out)
            self.assertEqual((self.h.d / "ssh-stdin").read_bytes(), self.h.login_copy.read_bytes())
            opts = ["ControlPath=none", "BatchMode=yes", "ConnectTimeout=20", "ServerAliveInterval=15",
                    "ServerAliveCountMax=40", "LogLevel=ERROR", "ProxyJump=none", "ProxyCommand=none", "ForwardAgent=no",
                    "StdinNull=no", "SessionType=default", f"User={self.spec.scalars['remote_user']}",
                    f"IdentityFile={self.h.key}", f"CertificateFile={self.h.cert}", "IdentitiesOnly=yes"]
            self.assertEqual((self.h.d / "ssh-argv").read_text().splitlines(), ["-F", "/dev/null", "-T"]
                             + [w for o in opts for w in ("-o", o)] + [self.spec.scalars["host"],
                             f"exec timeout -k 10 {mode.remote} nice -n 19 bash -s {mode.name} {self.m}"])
            o = next(self.h.out.iterdir())
            self.assertRegex(o.name, rf"^{mode.name}-\d{{8}}T\d{{6}}Z$")
            self.assertEqual(sorted(p.name for p in o.iterdir()), sorted(
                ["preflight.txt", "remote-commands.txt", "script-sha256.txt", "launcher-sha256.txt", "window.txt",
                 "utc.txt", "s.out.txt", "s.err.txt", "s-rc.txt"]))
            self.assertEqual((o / "s.out.txt").read_text(), "remote words\n")
            self.assertEqual(stat.S_IMODE(o.stat().st_mode), 0o700)
            for p in o.iterdir():
                self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600, p.name)
                self.assertNotIn(str(self.h.cert), p.read_text(), p.name)
            self.assertNotIn(str(self.h.cert), out)
            self.assertEqual(list((self.h.priv / "snap").iterdir()), [], "a private copy was left behind")

        def test_check_06_power(self):
            # machine-id missing / unlisted; fleet-hosts empty / duplicate; power_supply missing
            self.h.setup_machine_id(None)
            self.refuses(3, self.mode_args(self.commit_mode), "power:")
            self.h.setup_machine_id("f" * 32)
            self.refuses(3, self.mode_args(self.commit_mode), "listed 0 times")
            self.h.setup_machine_id(DEFAULT_MID)
            self.h.commit_fleet_hosts(f"{DEFAULT_MID}\ta\t2026\tR\n{DEFAULT_MID}\tb\t2026\tR\n")
            self.refuses(3, self.mode_args(self.commit_mode), "listed 2 times")
            self.h.commit_fleet_hosts(f"{DEFAULT_MID}\ta\t2026\tR\n")
            self.h.set_battery(True)
            self.refuses(3, self.mode_args(self.commit_mode), "present")
            self.h.set_battery(False)
            self.h.psu_dir.rmdir()
            self.refuses(3, self.mode_args(self.commit_mode), "missing or unreadable")

        def test_adjacent_check_priority_order(self):
            # For every adjacent pair (i, i+1), failing both must report check i's exit/message
            pair_msgs = {
                1: "REFUSED:",
                2: "not a cov2d",
                3: "not the GO's",
                4: "NERSC-STOP exists",
                5: "not the pinned",
                6: "REFUSED: power:",
                7: "no held cov2d window",
                8: "the NERSC cert has",
                9: "blinding:",
                10: "is not an object",
                11: "NERSC-STOP exists",
            }
            for i in range(1, 12):
                with self.subTest(pair=(i, i + 1)):
                    self.tearDown()
                    self.setUp()
                    rc2, args2, sha2 = self._break_check(i + 1, self.commit_mode)
                    rc1, args1, sha1 = self._break_check(i, self.commit_mode)
                    # Combine inputs: check 1/2/3/10 override args or sha_of; check 4..9/11..12 mutate state
                    args = args1 if i in (1, 2, 10) else args2
                    sha_of = sha1 if i == 3 else sha2
                    rc, out = self.h.run_launcher(*args, sha_of=sha_of)
                    self.assertEqual(rc, rc1, out)
                    self.assertIn(pair_msgs[i], out)
                    self.assertFalse(self.h.contacted())

        def test_a_script_changed_after_the_check_is_not_sent(self):
            pinned = self.h.login_copy.read_bytes()
            end = utc_str(datetime.now(timezone.utc) + timedelta(hours=6))
            self.h.set_cert(body=f'echo "# changed" >> "{self.h.login_copy}"\n'   # check 8, after the copy of check 5
                                 f'echo "        Valid: from 2026-12-15T00:00:00 to {end}"')
            rc, out = self.h.run_launcher(*self.mode_args(self.commit_mode, check_only=False))
            self.assertEqual(rc, 0, out)
            self.assertNotEqual(self.h.login_copy.read_bytes(), pinned)
            self.assertEqual((self.h.d / "ssh-stdin").read_bytes(), pinned)

        def test_check_only_passes_in_every_mode(self):
            for mode in self.spec.modes:
                with self.subTest(mode=mode.name):
                    self.set_window(mode)
                    rc, out = self.h.run_launcher(*self.mode_args(mode))
                    self.assertEqual(rc, 0, out)
                    self.assertIn("check-only: no connect made", out)
                    self.assertFalse(self.h.contacted())
                    self.assertFalse(self.h.out.exists())

        def test_fetch_pass_check_and_refusals(self):
            fill = {"{work}": self.spec.scalars["work_folder"], "{stage}": self.spec.scalars["stage_folder"], "{job}": "4242"}
            good = []
            for g in self.spec.fetch_allow:
                for k, v in fill.items():
                    g = g.replace(k, v)
                good.append(g.replace("*", "x1.log"))
            work = good[0].split("/")[0]

            def make_tar(members: list[str], link: str | None = None, tar_rc: str = "tar_rc=0", said: int | None = None,
                         ssh_rc: int = 0):
                buf = io.BytesIO()
                with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
                    for m in members:
                        data = f"data:{m}\n".encode()
                        ti = tarfile.TarInfo(m)
                        ti.size = len(data)
                        tf.addfile(ti, io.BytesIO(data))
                    if link:
                        ti = tarfile.TarInfo(link)
                        ti.type = tarfile.SYMTYPE
                        ti.linkname = "/etc/passwd"
                        tf.addfile(ti)
                n = len(members) + (1 if link else 0) if said is None else said
                err = f"== fetch {n} files\n" + "\n".join(members) + "\n" + (f"{tar_rc}\n" if tar_rc else "")
                self.h.set_ssh_mode("stub", out=buf.getvalue(), err=err, rc=ssh_rc)

            want = sorted(g + ".txt" if g.endswith((".out", ".err", ".log")) else g for g in good)
            (self.h.src / ".gitignore").write_text(Path(want[0]).name + "\n")
            self.set_window(self.fetch_mode)
            make_tar(good)
            rc, out = self.h.run_launcher(*self.mode_args(self.fetch_mode, check_only=False))
            self.assertEqual(rc, 0, out)
            odir = next(self.h.out.iterdir())
            ignored = [w for w in want if Path(w).name == Path(want[0]).name]
            self.assertEqual(sorted((odir / "not-in-git.txt").read_text().splitlines()), ignored)
            self.assertTrue((odir / "fetch-result.txt").is_file(), "fetch-result.txt is missing")
            result = (odir / "fetch-result.txt").read_text()
            self.assertEqual(result, out.splitlines()[-1] + "\n")
            self.assertTrue(result.startswith(f"FETCH-PASS: {len(good)} files, {len(ignored)} of them ignored by git"), result)
            self.assertFalse([p.name for p in odir.iterdir() if p.name in ("names.txt", "ignored.tmp")])
            self.assertEqual(sorted(p.relative_to(odir / "root").as_posix() for p in (odir / "root").rglob("*") if p.is_file()), want)
            self.assertEqual((odir / "FETCH-SHA256.txt").read_text().split()[0], sha((odir / "fetch.out").read_bytes()))
            self.assertEqual((self.h.d / "ssh-stdin").read_bytes(), self.h.fetch_copy.read_bytes())

            for bad_case in (
                dict(members=good + ["etc/passwd"]),
                dict(members=good + [f"{work}/not-on-the-list"]),
                dict(members=good + ["/" + good[0]]),
                dict(members=[]),
                dict(members=good, tar_rc=""),
                dict(members=good, tar_rc="tar_rc=0\ntar_rc=0"),
                dict(members=good, ssh_rc=3),
                dict(members=good + [f"{work}/logs/../../x"]),
                dict(members=good[1:], link=good[0]),
                dict(members=good, tar_rc="tar_rc=2"),
                dict(members=good, said=len(good) + 1),
            ):
                with self.subTest(bad=bad_case):
                    self.h.clear_contact()
                    make_tar(**bad_case)
                    rc, out = self.h.run_launcher(*self.mode_args(self.fetch_mode, check_only=False))
                    self.assertEqual(rc, 9, out)
                    self.assertIn("FETCH-FAIL", out)
                    self.assertFalse((next(self.h.out.iterdir()) / "root").exists())
                    self.assertTrue((next(self.h.out.iterdir()) / "fetch-result.txt").is_file(), "fetch-result.txt is missing")
                    result = (next(self.h.out.iterdir()) / "fetch-result.txt").read_text()
                    self.assertTrue(result.startswith("FETCH-FAIL: ") and result.strip() in out, result)

    return SharedLauncherTests


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--slurm":
        sys.exit(_slurm_cli(sys.argv[2:]))
    if len(sys.argv) >= 2 and sys.argv[1] == "--access-times":
        sys.exit(_access_times_cli(sys.argv[2:]))
    print("usage: kit_test_support.py --slurm <cmd> ... | --access-times old|read ...", file=sys.stderr)
    sys.exit(2)
