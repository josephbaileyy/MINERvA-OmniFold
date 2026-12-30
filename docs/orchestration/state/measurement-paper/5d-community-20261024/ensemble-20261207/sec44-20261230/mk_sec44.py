#!/usr/bin/env python3
"""Write this package's generated files, or check them (sec44-20261230).

    python3 -B mk_sec44.py            writes the three files below
    python3 -B mk_sec44.py --check    compares them; exit 1 on any difference

inputs.sha256       the event file and Sec. 4.4's numbers.json, with the sums that the two programs demand.
submit_remote.sh    feat139's login step with the edits in HEAD and TAIL, this package's sent files, then submit_tail.sh.
connect_sec44.sh    feat139's launcher with the names, the closed folder and the two scripts' sums changed.

C is the frozen commit: the merge that brings the two bound plans' sums into the programs. Until it is filled in, nothing is generated.
"""
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
FEAT = HERE.parent / "feat139-20261224"
C = None
PS = "/pscratch/sd/j/josephrb"
PATHS = {"npz": f"{PS}/eav139-b1-run2/out/of_inputs_5d_v2.npz", "record": f"{PS}/feat139-20261226T094446Z/out/numbers.json"}
SENT, END = ("inputs.sha256", "cone.txt", "job.sh"), "@@END-OF-SENT-FILE@@"
TITLE = (b"Added features and a changed resolution at 139.57 MeV", b"Two further tests for Sec. 4.4")
STOP = b"""  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \\
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
"""
NEWSTOP = b"""  if [ -n "$SENT" ]; then local x   # by number, and by name too: sbatch may have made a job without giving its number
    for x in ${JOBS[@]+"${JOBS[@]}"}; do timeout 20 scancel "$x" && echo "cancelled $x" || echo "CANCEL FAILED $x: tell cov2d and the director"; done
    for x in "${J}_res" "${J}_eav"; do timeout 20 scancel -u josephrb -n "$x" && echo "cancelled any job named $x; look for one before anything else" \\
      || echo "CANCEL FAILED by name $x: tell cov2d and the director"; done; fi
"""
HEAD = [
    TITLE, (b"(feat139-20261224)", b"(sec44-20261230)"), (b"by mk_feat139.py from submit_head.sh and submit_tail.sh", b"by mk_sec44.py from feat139's login step and submit_tail.sh"),
    (b"the three input files hashed in full without moving their access times; ONE held job on one CPU node, read back,\n# then released. Any failure from sbatch on cancels that job, by name if sbatch gave no number.",
     b"the two input files hashed in full without moving their access times; TWO held jobs, one CPU node each, read back,\n# then released. Any failure from sbatch on cancels both, by number and by name."),
    (b"C=3d5062b8b043621f2bac1ede198d8445763f86a0\n", b"C=@C@\n"),
    (b"J=feat139; ACC=m5425\n", b"J=sec44; ACC=m5425                                 # the jobs: sec44_res and sec44_eav\n"),
    (b"TL=01:55:00; NODE_H=2                              # one node; the rules' limit is 2 node-hours", b"TL_res=01:15:00; TL_eav=02:15:00; NODE_H=3.5       # one node each; the plans' limits are 1.25 and 2.25 node-hours"),
    (b"ten small products and the logs", b"fifteen small products and the logs"),
    (b"JOB=; SENT=\n", b"JOBS=(); SENT=\n"), (STOP, NEWSTOP),
    (b"""awk -v j="$J" '$2 == j {f=1} END {exit f}' <<< "$sq" || stop "a $J job is queued or running\"""", b"""awk -v j="^${J}_" '$2 ~ j {f=1} END {exit f}' <<< "$sq" || stop "a $J job is queued or running\""""),
    (b"""old=$(compgen -G "$P/$J-*/tmp") && stop "a $J job has already started: $old"      # job.sh makes tmp/ first""", b"""old=$(compgen -G "$P/$J-*/tmp-*") && stop "a $J job has already started: $old"    # job.sh makes tmp-<test>/ first"""),
]
TAIL = [(b"# The three input files, there", b"# The two input files, there"), (b"len(rows) != 3)", b"len(rows) != 2)")]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def once(b, a, new):
    if b.count(a) != 1:
        raise SystemExit(f"{b.count(a)} times, not once: {a[:90]!r}")
    return b.replace(a, new)


def expected():
    """The sums that the programs demand, read from their text (importing them would need their libraries)."""
    def pin(name, text):
        got = re.findall(rf'(?m)^{name} = "([0-9a-f]{{64}})"', text)
        if len(got) != 1:
            raise SystemExit(f"{name} is not filled in")
        return got[0]
    nd = REPO / "nd-unfolding"
    eav, res = ((nd / p).read_text() for p in ("eavail_feature139/eavail_feature_139.py", "resolution139/resolution_139.py"))
    for name, text in (("PLAN", eav), ("PLAN", res), ("CONTROL_XSEC", res)):
        pin(name, text)
    npz, = re.findall(r'(?m)^SHA = \{"npz": "([0-9a-f]{64})"', (nd / "features139/features_139.py").read_text())
    return {"npz": npz, "record": pin("RECORD", eav)}


def submit(commit, inputs):
    """The login step: feat139's text before its first sent file and after its last one, up to its sbatch, both with their edits."""
    old = (FEAT / "submit_remote.sh").read_bytes()
    head, mid = old[:old.index(b"put inputs.sha256 ")], old[old.rindex(END.encode() + b"\n") + len(END) + 1:]
    mid = mid[:mid.index(b"SENT=1\n")]
    for x, y in HEAD:
        head = once(head, x, y)
    for x, y in TAIL:
        mid = once(mid, x, y)
    out = [once(head, b"@C@", commit.encode())]
    for name in SENT:
        raw = inputs if name == "inputs.sha256" else (HERE / name).read_bytes()
        if name == "job.sh":
            raw = once(raw, b"\nC=@C@\n", f"\nC={commit}\n".encode())
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    return b"".join(out) + mid + (HERE / "submit_tail.sh").read_bytes()


def connect(sub, fetch):
    b = once((FEAT / "connect_feat139.sh").read_bytes(), *TITLE)
    b = once(b, b"by mk_feat139.py from winj139's connect_winj139.sh; do not hand-edit. One gate more: the hub's NERSC-STOP file.", b"by mk_sec44.py from @FEAT@'s connect_@FEAT@.sh; do not hand-edit. Its gates and its step are unchanged.")
    b = once(b, b"(feat139-20261224)", b"(sec44-20261230)")
    b = once(b, b"submits ONE CPU job on m5425; fetch brings its log and results.", b"submits TWO CPU jobs on m5425; fetch brings their logs and results.")
    for k, new in (("SL_SHA", sub), ("SF_SHA", fetch)):
        b, n = re.subn(rf"(?m)^{k}=[0-9a-f]{{64}}$".encode(), f"{k}={sha(new)}".encode(), b)
        if n != 1:
            raise SystemExit(f"{n} lines {k}")
    return b.replace(b"feat139", b"sec44").replace(b"@FEAT@", b"feat139")


def generate(commit=None, inputs=None):
    commit = commit or C
    if not re.fullmatch(r"[0-9a-f]{40}", commit or ""):
        raise SystemExit("C, the frozen commit, is not filled in")
    if inputs is None:
        inputs = "".join(f"{h}  {PATHS[k]}\n" for k, h in expected().items()).encode()
    sub, fetch = submit(commit, inputs), (HERE / "fetch_remote.sh").read_bytes()
    return {"inputs.sha256": inputs, "submit_remote.sh": sub, "connect_sec44.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_sec44.py [--check]")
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
