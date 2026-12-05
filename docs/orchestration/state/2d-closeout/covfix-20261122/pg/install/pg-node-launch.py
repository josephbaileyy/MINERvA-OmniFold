"""pg-node-launch.py <script> <sha256 of script> -- run one of PG's reviewed node scripts once on a Perlmutter login
node, from this laptop: B2 (pg-install-g2111a.py) or B3 (pg-replay-g2111a.py).

Run as `python3 -I -S -B pg-node-launch.py <script> <sha256>`, only on the director's GO for this exact launcher and
script. The rules are pg-probe-launch.py's:
- the script is read once, hashed, and exactly those bytes are sent on ssh's stdin;
- <script>.out beside it is reserved exclusively (O_CREAT | O_EXCL | O_NOFOLLOW);
- ssh runs with no user configuration and pg-probe-launch.py's SSH_OPTS and REMOTE, plus (round 15) a keepalive of
  ServerAliveInterval=60 and ServerAliveCountMax=10, so a dead channel ends the session in minutes, not hours (a test
  keeps them so);
- round 15: the host must be kept awake for the session (awake()), or nothing is reserved and ssh does not run;
- the receipt is valid only with exactly one `PG-RESULT <json>` line, last, whose schema is the script's, whose
  verdict matches the exit code (GO 0, STOP 3), with no stops for a GO and at least one for a STOP;
- and whose payload matches the pins parsed from the sent bytes (payload_problems): B2's root, tarball pin, members
  count and dbconfig pin, and for a GO the hashes and empty problem lists; B3's commit, archive pin and blob count,
  and for a GO the driver's rc 0 and a complete replay record (nine named checks, four spline opens, four real
  shapes, all true) and a deleted-file record;
- the footer's sha256 is read back through the reserved descriptor;
- round 15: the receipt's last lines name the way the host was kept awake and the last `PG-MARK` line the script
  sent (or none), and the summary repeats the marker, so a dropped channel names the stage it reached.
Exit: the script's rc when the receipt is valid; 4 for an invalid receipt; 5 for a refusal before ssh.
"""
import ast
import hashlib
import json
import re
import os
import subprocess
import sys

HOME = os.path.expanduser("~")
HOST = "saul.nersc.gov"
SSH = "/usr/bin/ssh"
SSH_OPTS = ["-F", "/dev/null", "-o", "BatchMode=yes", "-o", "User=josephrb", "-o", "IdentitiesOnly=yes",
            "-o", f"IdentityFile={HOME}/.ssh/nersc", "-o", f"CertificateFile={HOME}/.ssh/nersc-cert.pub",
            "-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={HOME}/.ssh/known_hosts",
            "-o", "ForwardAgent=no", "-o", "ForwardX11=no", "-o", "ClearAllForwardings=yes",
            "-o", "PermitLocalCommand=no", "-o", "ControlMaster=no", "-o", "ControlPath=none",
            "-o", "ConnectTimeout=30", "-o", "ServerAliveInterval=60", "-o", "ServerAliveCountMax=10"]
REMOTE = "env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3.11 -I -S -B -"
RC_FOR = {"GO": 0, "STOP": 3}
SCHEMAS = {"pg-install-g2111a.py": "covfix-pg-install/1", "pg-replay-g2111a.py": "covfix-pg-replay/1"}


PMSET, CAFFEINATE = "/usr/bin/pmset", "/usr/bin/caffeinate"
SYSTEMCTL, INHIBIT = "/usr/bin/systemctl", "/usr/bin/systemd-inhibit"
SLEEP_TARGETS = ("sleep.target", "suspend.target", "hibernate.target", "hybrid-sleep.target")
INHIBIT_ARGS = ["--what=sleep:idle:handle-lid-switch", "--mode=block"]


def awake(system=None, run=subprocess.run):
    """(argv prefix, how) that keeps this host awake for the session, or (None, why) to refuse (round 15: B3 run 9
    lost its session to a lid-closed sleep). Fails closed.
    - macOS: on AC power only (pmset -g batt), and under caffeinate -dims, which holds off idle and system sleep but
      not a closed lid;
    - Linux: either every sleep target is masked (systemctl is-enabled prints "masked" for each), or systemd-inhibit
      can actually take the lock (a probe of it around `true` exits 0), and then the session runs under it;
    - any other system is refused."""
    system = system or os.uname().sysname

    def ask(argv):
        try:
            r = run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    timeout=30)
            return r.returncode, r.stdout or ""
        except (OSError, subprocess.SubprocessError) as e:
            return None, type(e).__name__
    if system == "Darwin":
        rc, out = ask([PMSET, "-g", "batt"])
        first = (out.splitlines() or [""])[0].strip()
        if rc != 0 or "'AC Power'" not in first:
            return None, f"not on AC power (pmset rc {rc}: {first or 'no output'})"
        return [CAFFEINATE, "-dims"], "macOS on AC power, under caffeinate -dims"
    if system == "Linux":
        rc, out = ask([SYSTEMCTL, "is-enabled", *SLEEP_TARGETS])
        if out.split() == ["masked"] * len(SLEEP_TARGETS):
            return [], "sleep targets masked"
        rc2, out2 = ask([INHIBIT, *INHIBIT_ARGS, "true"])
        if rc2 == 0:
            return [INHIBIT, *INHIBIT_ARGS], "Linux, under systemd-inhibit"
        return None, (f"sleep targets not all masked ({' '.join(out.split()) or 'no output'}) and systemd-inhibit "
                      f"refused (rc {rc2})")
    return None, f"{system}: no way to keep the host awake is known"


def write_all(fd, data):
    view = memoryview(data)
    while view:
        n = os.write(fd, view)
        if n <= 0:
            raise OSError("short write")
        view = view[n:]


REPLAY_CHECKS = ("tool_check_strace.json", "revision_start.json", "members_check.json", "dbconfig_check.json",
                 "exe_check.json", "reduce_check.json", "argv_check.json", "trace_check_reduce.json",
                 "trace_check_graphs.json", "messenger_check.json", "trace_check_coverage.json", "coverage_check.json",
                 "trace_check_gevgen.json", "trace_check_gntpc.json", "trace_check_reduce_slot2.json",
                 "reduce_check_slot2.json", "trace_check_coverage_slot2.json", "coverage_check_slot2.json",
                 "shape_check.json", "host_check.json", "revision_end.json", "revision_compare.json",
                 "pin_hash_start.json", "pin_hash_end.json", "reads_check_makeflux.json")
TRACES = tuple(n for n in REPLAY_CHECKS if n.startswith("trace_check"))
SPLINE_TRACES = tuple(n for n in TRACES if n != "trace_check_gntpc.json")
SHAPES = ("real_members_listing", "proc_fd_magic_link", "directory_open_recorded", "slot2_reduce_real_path")
HOST_CHECKS = ("st_dev_final_dir", "no_submounts", "result_anchor_real_strace")
# C18: the replay's identity, and what each trace must show: the role's own program first, and these files gated
IDENTITY = {"schema": "covfix-pg-replay-run/4", "tune": "G21_11a_00_000", "slot2": "G18_02a_00_000", "seed": 123456789,
            "events": 100}
PROGRAM = {"trace_check_reduce.json": "awk", "trace_check_reduce_slot2.json": "awk", "trace_check_graphs.json": "gspl2root",
           "trace_check_coverage.json": "gevgen", "trace_check_coverage_slot2.json": "gevgen",
           "trace_check_gevgen.json": "gevgen", "trace_check_gntpc.json": "gntpc"}
GATED = {"trace_check_reduce.json": ("gxspl-NUsmall.xml",), "trace_check_reduce_slot2.json": ("gxspl-NUsmall.xml",),
         "trace_check_graphs.json": ("G21_11a_00_000_CH.xml.gz", "ModelConfiguration.xml"),
         "trace_check_coverage.json": ("G21_11a_00_000_CH.xml.gz", "ModelConfiguration.xml", "Messenger_pg.xml"),
         "trace_check_coverage_slot2.json": ("G18_02a_00_000_CH.xml.gz", "ModelConfiguration.xml", "Messenger_pg.xml"),
         "trace_check_gevgen.json": ("G21_11a_00_000_CH.xml.gz", "ModelConfiguration.xml"), "trace_check_gntpc.json": ()}
DELETABLE = {"t0": ("genie_v3.gst.root", "gevgen.status", "input-flux.root"),   # the wrapper removes t0's GHEP
             "coverage_slot1": ("gevgen.log", "gevgen.status", "gntp.ghep.root", "input-flux.root"),
             "coverage_slot2": ("gevgen.log", "gevgen.status", "gntp.ghep.root", "input-flux.root"),
             "merged": ("genie_v3_g21_ALL.gst.root",)}
PINNED_BY = ("exact pin", "library pin", "genie manifest", "private members")   # pg_verify.TRACE_PINNED_BY, typed
BOUND_BY = ("genie manifest", "system pin", "interpreter pin")   # pg_verify.TRACE_BOUND_BY, typed: a source test
# fails if either tuple differs from pg_verify's, either way (round 14; B3 run 8 STOPped on the missing two)


# pg_lib's streamer-name grammar (round 19b), typed here; a test holds the two equal to pg_lib's
STREAMER_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z_][A-Za-z0-9_]*)*(?:<[A-Za-z0-9_:<>, *&]+>)?")
STREAMER_DIGITS = re.compile(r"[0-9]{4}")


def _name_ok(x):
    return type(x) is str and len(x) <= 200 and bool(STREAMER_NAME.fullmatch(x)) and not STREAMER_DIGITS.search(x)


def _schema_ok(s):
    """pg_lib.root_schema's form (round 19): keys, streamers [name, version, checksum] and lists [name, count]; round
    19b: each name by the streamer grammar, a version an int32, a checksum a uint32, a count >= 0, the streamers
    sorted and distinct and the lists sorted, as the producer writes them."""
    if not (type(s) is dict and sorted(s) == ["keys", "lists", "streamers"]):
        return False
    k, st, li = s["keys"], s["streamers"], s["lists"]
    return (type(k) is list and k and all(type(x) is list and len(x) == 3 and all(type(y) is str for y in x) for x in k)
            and type(st) is list and st
            and all(type(e) is list and len(e) == 3 and _name_ok(e[0]) and type(e[1]) is int
                    and -2 ** 31 <= e[1] < 2 ** 31 and type(e[2]) is int and 0 <= e[2] < 2 ** 32 for e in st)
            and st == sorted(st) and len({tuple(e) for e in st}) == len(st)
            and type(li) is list
            and all(type(e) is list and len(e) == 2 and _name_ok(e[0]) and type(e[1]) is int and e[1] >= 0
                    for e in li)
            and li == sorted(li))


def _hex64(x):
    return type(x) is str and re.fullmatch(r"[0-9a-f]{64}", x) is not None


def _all_true(d, keys):
    return type(d) is dict and sorted(d) == sorted(keys) and all(v is True for v in d.values())


def _replay_problems(r):
    """[problems] with pg_replay.sh's replay.json: every named check, spline open, gated list, real shape and host
    check present, exactly, and true; typed records only."""
    p = []
    if r.get("pass") is not True:
        p.append("pass")
    if not _all_true(r.get("checks"), REPLAY_CHECKS):
        p.append("checks")
    if not _all_true(r.get("spline_opened"), SPLINE_TRACES):
        p.append("spline opens")
    g = r.get("gated")
    if not (type(g) is dict and sorted(g) == sorted(TRACES) and all(
            type(v) is list and v and all(type(x) is dict and type(x.get("path")) is str and _hex64(x.get("sha256"))
                                          and x.get("pinned_by") in PINNED_BY for x in v) for v in g.values())):
        p.append("gated files")
    if not _all_true(r.get("real_shapes"), SHAPES):
        p.append("real shapes")
    if not _all_true(r.get("host"), HOST_CHECKS):
        p.append("host checks")
    c = r.get("coverage_log_sha256")
    if not (type(c) is dict and sorted(c) == ["coverage_check.json", "coverage_check_slot2.json"]
            and all(_hex64(v) for v in c.values())):
        p.append("coverage log hashes")
    p += [f"identity {k}" for k, v in IDENTITY.items() if not (type(r.get(k)) is type(v) and r.get(k) == v)]
    x = r.get("execs")
    if not (type(x) is dict and sorted(x) == sorted(TRACES) and all(
            type(v) is list and v and all(type(e) is dict and all(type(e.get(k)) is str for k in ("path", "real"))
                                          and e.get("bound_by") in BOUND_BY
                                          and _hex64(e.get("sha256")) for e in v)
            and v[0]["path"].rsplit("/", 1)[-1] == PROGRAM[n] for n, v in x.items())):
        p.append("execs")
    rv = r.get("revision")
    if not (type(rv) is dict and sorted(rv) == ["end", "start"] and all(
            type(v) is dict and all(type(v.get(k)) is str and v[k].strip() for k in ("revision", "root_hash"))
            for v in rv.values())):
        p.append("revision values")
    if type(g) is dict and sorted(g) == sorted(TRACES):
        p += [f"gated {n}: {b}" for n, bs in sorted(GATED.items()) for b in bs
              if not any(type(e) is dict and str(e.get("path", "")).rsplit("/", 1)[-1] == b for e in g[n])]
    if not _schema_ok(r.get("gst_schema")):
        p.append("gst schema")
    if not _schema_ok(r.get("gst_merged_schema")):
        p.append("gst merged schema")
    return p


def _deleted_problems(d, r=None):
    """[problems] with deleted.json: each run's files, exactly the names it makes, typed records, each ROOT file
    decoded with its name and bytes apart, and each gst's schema the one the replay record carries (r)."""
    if not (type(d) is dict and sorted(d) == sorted(DELETABLE) and all(type(v) is dict for v in d.values())
            and all(sorted(d[k]) == sorted(DELETABLE[k]) for k in d)):
        return ["names"]
    r = r or {}
    p = [f"{k}/{n}: schema differs from the record's" for k, n, f in (("t0", "genie_v3.gst.root", "gst_schema"),
         ("merged", "genie_v3_g21_ALL.gst.root", "gst_merged_schema")) if (d[k][n] if type(d[k][n]) is dict else {}).get("schema") != r.get(f)]
    def root_ok(n, v):   # C4's positive control: each ROOT file decoded (inflated), the gst's schema recorded
        if not n.endswith(".root"):
            return True
        c = v.get("decoded")
        return (type(c) is dict and type(c.get("holds_seed")) is bool and type(c.get("name_holds_seed")) is bool
                and type(c.get("int32_count")) is int and type(c.get("codecs")) is dict
                and type(c.get("bytes_inflated")) is int and type(c.get("hits")) is list
                and type(c.get("seed_objects")) is list and all(   # R1: each object the seed was found in
                    type(o) is dict and type(o.get("class")) is str and type(o.get("inflated")) is bool
                    and o.get("kind") in ("int32-object", "inflated") for o in c["seed_objects"])
                and (not n.endswith(".gst.root") or (_schema_ok(v.get("schema"))      # round 19: the diagnostic
                                                     and _hex64(v.get("streamer_raw_sha256")))))   # its presence only
    bad = [f"{k}/{n}" for k in sorted(d) for n, v in sorted(d[k].items())
           if not (type(v) is dict and _hex64(v.get("sha256")) and type(v.get("bytes")) is int and v["bytes"] >= 0
                   and type(v.get("holds_public_seed")) is bool and root_ok(n, v))]
    # K6, the positive control: each coverage GHEP (the public seed its run number) has the seed in decoded bytes
    p += [f"{k}/gntp.ghep.root: the control's seed was not found decoded" for k in ("coverage_slot1", "coverage_slot2")
          if f"{k}/gntp.ghep.root" not in bad and not (
              d[k]["gntp.ghep.root"]["decoded"]["holds_seed"] is True and d[k]["gntp.ghep.root"]["decoded"]["bytes_inflated"] > 0
              and {"inflated", "int32-object"} & set(d[k]["gntp.ghep.root"]["decoded"]["hits"])
              and d[k]["gntp.ghep.root"]["decoded"]["seed_objects"] != [])]
    return p + bad


def script_pins(body):
    """The top-level constant assignments of the sent script, read without running it."""
    out = {}
    for n in ast.parse(body.decode()).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                out[n.targets[0].id] = ast.literal_eval(n.value)
            except ValueError:
                pass
    return out


def payload_problems(rec, schema, pins):
    p, go = [], rec.get("verdict") == "GO"
    if schema == "covfix-pg-install/1":
        members = json.loads(pins["MEMBERS_JSON"])["members"]
        if rec.get("root") != pins["ROOT"] or rec.get("tarball_sha256_pin") != pins["TARBALL_SHA256"]:
            p.append("root or tarball pin")
        if type(rec.get("n_members_pinned")) is not int or rec.get("n_members_pinned") != len(members):
            p.append("members count")
        if go and not (rec.get("tarball_sha256") == pins["TARBALL_SHA256"] and _hex64(pins.get("DBCONFIG_SHA256"))
                       and rec.get("dbconfig_sha256") == pins["DBCONFIG_SHA256"] and rec.get("scan_problems") == []
                       and rec.get("tree_problems") == [] and (rec.get("identity") or {}).get("pass") is True
                       and type(rec.get("install_utc")) is str):
            p.append("a GO without its hashes, pins and empty problem lists")
    elif schema == "covfix-pg-replay/1":
        blobs = json.loads(pins["BLOBS_JSON"])
        if (rec.get("commit") != pins["COMMIT"] or rec.get("archive_sha256_pin") != pins["ARCHIVE_SHA256"]
                or type(rec.get("n_blobs")) is not int or rec.get("n_blobs") != len(blobs)):
            p.append("commit, archive pin or blob count")
        if go:
            if not (rec.get("archive_sha256") == pins["ARCHIVE_SHA256"] and type(rec.get("n_files_checked")) is int
                    and rec.get("n_files_checked") == len(blobs) and type(rec.get("driver_rc")) is int
                    and rec.get("driver_rc") == 0 and (rec.get("identity") or {}).get("pass") is True):
                p.append("a GO without its archive, blobs, driver rc or identity")
            p += [f"replay {x}" for x in _replay_problems(rec.get("replay") or {})]
            p += [f"deleted {x}" for x in _deleted_problems(rec.get("deleted"), rec.get("replay"))]
    return p


def validate(text, rc, schema, pins=None):
    lines = [ln for ln in text.splitlines() if ln.strip()]
    hits = [ln for ln in lines if ln.startswith("PG-RESULT ")]
    if len(hits) != 1 or not lines or lines[-1] != hits[0]:
        return False, f"{len(hits)} result lines, or not last"
    try:
        rec = json.loads(hits[0].split(" ", 1)[1])
    except ValueError:
        return False, "the result is not JSON"
    if not isinstance(rec, dict) or rec.get("schema") != schema:
        return False, f"schema {rec.get('schema') if isinstance(rec, dict) else None!r}, not {schema}"
    v, stops = rec.get("verdict"), rec.get("stops")
    if v not in RC_FOR or RC_FOR[v] != rc:
        return False, f"verdict {v!r} does not match rc {rc}"
    if not isinstance(stops, list) or (v == "GO") != (not stops):
        return False, "stops inconsistent with the verdict"
    if pins is not None:
        try:
            bad = payload_problems(rec, schema, pins)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            bad = [f"payload unreadable: {type(e).__name__}"]
        if bad:
            return False, f"payload: {bad}"
    return True, f"verdict {v}"


def last_mark(text):
    """The last `PG-MARK` line the script sent, or "none" (round 15)."""
    marks = [ln.strip() for ln in text.splitlines() if ln.startswith("PG-MARK ")]
    return marks[-1] if marks else "none"


def main(argv=None, ssh=SSH, awake=awake):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: pg-node-launch.py <script> <sha256 of script>", file=sys.stderr)
        return 5
    script, want = argv
    schema = SCHEMAS.get(os.path.basename(script))
    if schema is None:
        print(f"STOP: {script} is not a reviewed node script", file=sys.stderr)
        return 5
    with open(script, "rb") as f:
        body = f.read()
    got = hashlib.sha256(body).hexdigest()
    if got != want:
        print(f"STOP: {script} is {got}, not {want}", file=sys.stderr)
        return 5
    try:
        pins = script_pins(body)
    except (SyntaxError, UnicodeDecodeError, ValueError) as e:
        print(f"STOP: {script}'s pins cannot be read: {type(e).__name__}", file=sys.stderr)
        return 5
    prefix, how = awake()
    if prefix is None:
        print(f"STOP: the host could sleep during the session: {how}", file=sys.stderr)
        return 5
    out = script + ".out"
    try:
        fd = os.open(out, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    except OSError as e:
        print(f"STOP: cannot reserve {out}: {e.strerror}", file=sys.stderr)
        return 5
    try:
        write_all(fd, f"# {os.path.basename(script)} sha256 {got}\n# ssh {' '.join(SSH_OPTS)} {HOST} {REMOTE!r}\n".encode())
        write_all(fd, f"# awake: {how}\n".encode())
        p = subprocess.run(prefix + [ssh] + SSH_OPTS + [HOST, REMOTE], input=body, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, env={"PATH": "/usr/bin:/bin", "HOME": HOME, "LC_ALL": "C"})
        write_all(fd, p.stdout)
        text = p.stdout.decode(errors="replace")
        ok, why = validate(text, p.returncode, schema, pins)
        last = last_mark(text)
        write_all(fd, f"\n# rc {p.returncode}; receipt {'valid' if ok else 'INVALID'}: {why}\n".encode())
        write_all(fd, f"# last marker: {last}\n".encode())
        os.fsync(fd)
        os.lseek(fd, 0, os.SEEK_SET)
        h = hashlib.sha256()
        for b in iter(lambda: os.read(fd, 1 << 20), b""):
            h.update(b)
    finally:
        os.close(fd)
    print(f"{os.path.basename(script)} rc={p.returncode}; receipt {'valid' if ok else 'INVALID'} ({why}); "
          f"{h.hexdigest()}  {out}; last marker: {last}")
    return p.returncode if ok else 4


if __name__ == "__main__":
    raise SystemExit(main())
