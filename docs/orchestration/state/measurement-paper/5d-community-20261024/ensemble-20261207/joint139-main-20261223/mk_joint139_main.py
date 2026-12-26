#!/usr/bin/env python3
"""Write this package's generated files, or check them (joint139-main-20261223).

    python3 -B mk_joint139_main.py            writes the three files below
    python3 -B mk_joint139_main.py --check    compares them; exit 1 on any difference

run.in.json      the run file that nd-unfolding/joint139/runfile139.py writes in a sparse clone of the frozen commit C, with @PW@ for the run's folder.
submit_remote.sh, fetch_remote.sh, connect_joint139main.sh   the setup runs' files (../joint139-setup-20261223), with the edits below and CANCEL. So the reader needs only these.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETUP = HERE.parent / "joint139-setup-20261223"
C = "68eacbfc838e2e2d9c60e92f00f4af1ecf52b42e"                              # the frozen commit: the merge that put the last of FROZEN on main (#2945)
FROZEN = "docs/orchestration/state/v2-20261130/joint139-20261223/frozen"    # design.json, inputs.tsv, V.npz, pilot-design.json and shifts/


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


M = load(SETUP / "mk_joint139_setup.py")
sha, once, END = M.sha, M.once, M.END
NAMES = [(b"joint139setup", b"joint139main"), (b"joint139-setup-20261223", b"joint139-main-20261223"), (b"mk_joint139_setup.py", b"mk_joint139_main.py"),
         (b"The setup runs of the joint generator tests at 139.57 MeV", b"The power and calibration run of the joint generator tests at 139.57 MeV"),
         (b"The setup runs of JOINT-139", b"The power and calibration run of JOINT-139")]
# The login step's own limit. The setup runs' submission took 72 s before its first job, then 2.0 s per job on average and 4 s at most (Slurm's submit times of 63767953 and
# 63767983, cov2d, 2026-12-23). For 314 jobs that is about 12 minutes. At 4 s for every job, with all three looks at the queue (90 s of waiting), it is 24 minutes.
SECONDS = 1800


def edited(raw, edits):
    for x, y in edits:
        raw = once(raw, x, y)
    return raw


def renamed(raw):
    for x, y in NAMES:
        raw = raw.replace(x, y)
    return raw


# The setup submission lets one older folder pass, its own stopped run. This run has none, so any older run stops it.
KNOWN = b' | grep -vF "$P/$KNOWN/"'
HEAD = [
    (b"KNOWN=$J-20261223T161311Z                         # stopped at its input check on 2026-12-23, before any experiment; it stays there\n", b""),
    (KNOWN, b""),
    (b"JP=j139s_;", b"JP=j139_;"),
    (b"NODE_H=12                                          # the declaration's limit for the setup; about 8.8 expected",
     b"NODE_H=240                                         # the declaration's limit for power and calibration"),
    (b"NEED_KIB=5242880; NEED_INODES=6000                 # 5 GiB: 0.75 GiB of clone, about 440 products and the logs",
     b"NEED_KIB=20971520; NEED_INODES=40000               # 20 GiB and 40,000: up to 11,195 products, as many start markers, the logs and the clone"),
]
# The setup runs' cancel calls scancel once for each name, which would take minutes for 314. It also ends at the first empty look and cancels the held first job
# together with the rest. Here each job waits with "afterany", so it could start as soon as those before it are cancelled. Hence: the first job goes last, and only
# after two empty looks, because a job whose submission was cut off can appear late. The limits add up to 158 s; KILL comes 180 s after the end of SECONDS.
CANCEL = rb"""# The first job is on hold and all others wait for it, so it is cancelled last: until then nothing can start. First the numbers that the submission wrote
# down, then by name the one job whose number may be lost, then what squeue still lists, until two looks in a row find none.
# Every signal is ignored by now, also by these commands, so their time limits use KILL. The caller prints this; nothing here waits for the output.
look() { rows=$(set -o pipefail; timeout -s KILL 10 squeue --me -h -o '%i %j %T' | awk -v j="$JP" -v x="$1" 'index($2, j) == 1 && $1 != x && $3 != "COMPLETING"') || { rows="squeue failed"; return 1; }; }
cancel() {
  local n first ids rows none=0
  echo "submitted: $(tr '\t\n' '= ' < "$PW/run/jobs.tsv")"
  first=$(head -n 1 "$PW/run/jobs.tsv" | cut -f2 | grep -xE '[0-9]+')
  ids=$(tail -n +2 "$PW/run/jobs.tsv" | cut -f2 | grep -xE '[0-9]+')
  [ -z "$ids" ] || timeout -s KILL 20 scancel -u josephrb $ids
  n=$(sed -n "$(( $(cat "$PW/run/jobs.tsv" | wc -l) + 1 ))p" <<< "$NAMES")
  [ -z "$n" ] || timeout -s KILL 10 scancel -u josephrb -n "$n"
  for n in 0 5 5 5; do
    sleep "$n"
    look "$first" || { none=0; continue; }
    [ -n "$rows" ] || { none=$((none + 1)); [ "$none" -lt 2 ] || break; continue; }
    none=0; timeout -s KILL 10 scancel -u josephrb $(cut -d' ' -f1 <<< "$rows")
  done
  [ "$none" -ge 2 ] || { echo "NOT ALL CANCELLED, tell cov2d and the director. The first job, ${first:-number unknown}, was left on hold, so that none starts: $rows"; return; }
  [ -z "$first" ] || timeout -s KILL 10 scancel -u josephrb "$first"
  for n in 0 3; do
    sleep "$n"
    look "" && [ -z "$rows" ] && { echo "cancelled: squeue lists no $JP job; look once more before anything else"; return; }
  done
  echo "NOT ALL CANCELLED, tell cov2d and the director: $rows"
}
"""
TAIL = [
    (KNOWN, b""),
    (b"# The setup file, with this PW's paths. The first job", b"# The run file, with this PW's paths. The first job"),
    (b"\"$PW/setup.in.json\" > \"$PW/setup.json\" ) || stop \"setup.json\"\n", b"\"$PW/run.in.json\" > \"$PW/run.json\" ) || stop \"run.json\"\n"),
    # the 37 files of inputs.tsv, which the design names as ../inputs/...: copied from scratch, each hashed as it is read, without moving its access time
    (b"\"$PY\" -I -c 'import json, os, sys\nd = json", b"""mkdir "$PW/inputs" || stop "inputs"
"$PY" -I -c 'import hashlib, json, os, sys
d = json.load(open(sys.argv[1])); pw, scratch = sys.argv[2:]
if os.getuid() != d["uid"]: sys.exit("this account is not number %s, by which the jobs tell our own cancellations" % d["uid"])
rows = [ln.split("\\t") for ln in open(os.path.join(os.path.dirname(d["design"]), "inputs.tsv")).read().splitlines()]
for want, name, place in rows:
    to = os.path.join(pw, "inputs", name)
    with open(os.open(os.path.join(scratch, place), os.O_RDONLY | os.O_NOATIME), "rb") as f: raw = f.read()
    if hashlib.sha256(raw).hexdigest() != want: sys.exit(place + " is not the committed product")
    os.makedirs(os.path.dirname(to), exist_ok=True)
    with open(to, "xb") as f: f.write(raw)
    os.chmod(to, 0o400)
print("inputs copied:", len(rows))' "$PW/run.json" "$PW" "$P" || stop "the inputs"
"$PY" -I -c 'import json, os, sys
d = json"""),
    (b"sys.exit(bool(gone or foreign))' \"$PW/setup.json\"", b"sys.exit(bool(gone or foreign))' \"$PW/run.json\""),
    (b"joint139/setupjobs139.py", b"joint139/rounds139.py"),
    (b"plan --run \"$PW/setup.json\"", b"plan --run \"$PW/run.json\""),
    (b"NAMES=$(cut -f1 <<< \"$plan\" | sed \"s/^/$JP/; s/-/_/g\") ", b"NAMES=$(cut -d' ' -f1 <<< \"$plan\" | tr 'A-Z-' 'a-z_' | sed \"s/^/$JP/\") "),
    (b"submit --run \"$PW/setup.json\"", b"submit --run \"$PW/run.json\""),
    (b"{gsub(\"-\", \"_\", $1); print $2 \"|\" j $1 \"|PENDING\"}", b"{gsub(\"-\", \"_\", $1); print $2 \"|\" j tolower($1) \"|PENDING\"}"),
]
FETCH = [
    (b"No product is opened here. copy needs all 80 half-simulation files\n# (16 for each of five generators), which are for the closure tests too; unpack_setup139.py puts them into their own closed folder at home. It writes,",
     b"No product and no status file is opened here. An experiment of a complete batch\n# is in the list once: under run/cal or run/pow, not under run/work, where it has a second name. It writes,"),
    (b"MAX=2000000000                                     # bytes; the products are simulation, about 430 arrays",
     b"MAX=3000000000                                     # bytes; up to 11,195 arrays of simulation, 2.1 GB at the pilot's largest size of 186,466"),
    (b"find setup.json run \\( -path run/tmp -o -path run/logs \\) -prune -o -type f -print", b"find run.json run \\( -path run/tmp -o -path run/logs -o -path 'run/work/*.npz' -links +1 \\) -prune -o -type f -print"),
    (b"""i=0; half=0
for g in mnvtune_v1 genie_cv genie_mec nuwro_cv gibuu_cv; do
  n=0; for s in $(seq $((2170000 + 100 * i)) $((2170015 + 100 * i))); do [[ $rows == *"  run/pairs/$g-half/pair_${g}_half_s$s.npz"* ]] && n=$((n + 1)); done
  echo "HALF $g $n of 16"; half=$((half + n)); i=$((i + 1))
done
""", b""),
    (b"""  [ "$half" -eq 80 ] || { echo "STOP $half of the 80 half-simulation files are there"; exit 3; }\n""", b""),
    (b"head -c 4000 ", b"head -c 20000 "),                                  # 314 job numbers
    (b"joint139/setupjobs139.py\" report --run \"$PW/setup.json\"", b"joint139/rounds139.py\" report --run \"$PW/run.json\""),
]
CONNECT = [
    (b"HALF=/home/agent/ibu-chi-data/joint139-half-closed\n", b""),
    (b" && grep -qxE $'(must|if-there)\\t'\"$HALF\" \"$CLOSED\" \\\n            || { echo \"REFUSED: $HALF is not on the closed list $CLOSED\"; exit 3; }",
     b" \\\n            || { echo \"REFUSED: /home/agent/ibu-chi-data is not on the closed list $CLOSED\"; exit 3; }"),
    (b"SCRIPT=$SL; PIN=$SL_SHA; WALL=1200\n", f"SCRIPT=$SL; PIN=$SL_SHA; WALL={SECONDS + 300}\n".encode()),
    (b"\"exec timeout -k 60 900 nice -n 19 bash -s submit\"", f"\"exec timeout -k 180 {SECONDS} nice -n 19 bash -s submit\"".encode()),
]


def in_a_clone(commit, repo=M.S.REPO):
    """(run.in.json, the plan's lines), both made by the commit's own programs in a small sparse clone of it."""
    if len(commit) != 40:
        raise SystemExit("C, the frozen commit, is not filled in")
    with tempfile.TemporaryDirectory() as td:
        w, env = Path(td) / "code", {"PATH": "/usr/bin:/bin", "HOME": td, "GIT_CONFIG_GLOBAL": "/dev/null", "PYTHONDONTWRITEBYTECODE": "1"}
        run = lambda *a, **k: subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True, env=env, **k).stdout  # noqa: E731
        run("git", "clone", "--quiet", "--shared", "--no-checkout", repo, w)
        run("git", "-C", w, "sparse-checkout", "set", "--cone", "--no-sparse-index", "--stdin", input=(HERE / "cone.txt").read_text() + M.INPUTS + "\n")
        run("git", "-C", w, "checkout", "--quiet", "--detach", commit)
        out = Path(td) / "run.json"
        run(sys.executable, "-B", w / "nd-unfolding/joint139/runfile139.py", "run", "--repo", "@PW@/code", "--root", "@PW@/run", "--inputs", "@PW@/inputs",
            "--design", f"{FROZEN}/design.json", "--v", f"{FROZEN}/V.npz", "--shifts", f"{FROZEN}/shifts", "--out", out)
        here = Path(td) / "here.json"                                       # the plan reads the design, so it needs a path of this machine
        here.write_text(out.read_text().replace("@PW@", td))
        plan = run(sys.executable, "-B", w / "nd-unfolding/joint139/rounds139.py", "plan", "--run", here)
        return out.read_bytes(), plan.splitlines()


def tail():
    raw = renamed((SETUP / "submit_tail.sh").read_bytes())
    a, z = raw.index(b"# scancel takes one name per call"), raw.index(b"stop() { trap")
    return edited(raw[:a] + CANCEL + raw[z:], TAIL)


def submit(run, plan, commit):
    out = [edited(renamed(M.head(commit, len(plan))), HEAD)]
    for name, raw in (("run.in.json", run), ("cone.txt", (HERE / "cone.txt").read_bytes())):
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    return b"".join(out) + tail()


def fetch():
    return edited(renamed((SETUP / "fetch_remote.sh").read_bytes()), FETCH)


def connect(sub, fet):
    """The setup runs' launcher for these two scripts."""
    old = (SETUP / "fetch_remote.sh").read_bytes()
    return edited(renamed(once(M.connect(sub, old), sha(old).encode(), sha(fet).encode())), CONNECT)


def generate(commit=None, made=None):
    commit = commit or C
    run, plan = made or in_a_clone(commit)
    if json.loads(run)["commit"] != commit:
        raise SystemExit("the run file names another commit")
    sub, fet = submit(run, plan, commit), fetch()
    return {"run.in.json": run, "submit_remote.sh": sub, "fetch_remote.sh": fet, "connect_joint139main.sh": connect(sub, fet)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_joint139_main.py [--check]")
    rc = 0
    for name, body in generate().items():
        p = HERE / name
        if sys.argv[1:]:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print(f"{'OK' if same else 'DIFFERS'} {name} {sha(body)}")
        else:
            p.write_bytes(body)
            p.chmod(0o755 if name.endswith(".sh") else 0o644)
            print(f"wrote {name} {sha(body)}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
