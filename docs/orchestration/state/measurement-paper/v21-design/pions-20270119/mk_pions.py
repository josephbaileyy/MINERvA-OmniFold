#!/usr/bin/env python3
"""Write this package's generated files, or check them (pions and protons, step 1).

    python3 -B mk_pions.py            writes INPUTS-PIONS.sha256, submit_remote.sh and connect_pions.sh
    python3 -B mk_pions.py --check    compares them; exit 1 on any difference

As proton-next-20261224: gencmp139's submit_head.sh and submit_tail.sh round the sent files, and gencmp139's launcher, with the names changed.
The queue (debug), the time limit (30 minutes) and the price (0.5 node-hours) are gencmp139's own.
RULE is the sum of the bound rule. While it is empty, or RULE.md has another sum, nothing is written.
"""
import hashlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
PAPER = REPO / "docs/orchestration/state/measurement-paper"
OLD = PAPER / "5d-community-20261024/ensemble-20261207/gencmp139-20261222"
RULE = "a6e8f932d5c95897e2ef911512b682e875619bb9e5def69ac25537d02024a426"  # RULE.md, bound by the director on 30 December 2026
GOOD_OLD = {"mk_gencmp139.py": "3797e102ca826a3bbb2f5fc36f2a78232126a445d53f0ce0ea15b4083675efa7", "submit_head.sh": "cebbee18a4bec9d7b162021cbe4efb0b1f0d2ae1552c281df1c455671088989c", "submit_tail.sh": "a1c46c26d2f5a063958e0cc7664bd27b07d3ffc59d9b19e9eb347b6fdb2f51fb"}
# {name in the job's folder: (file in the repository, sha256)}; job.sh and the three programs are this folder's
CARRIED = {
    "g0_produce.py": ("docs/orchestration/state/measurement-paper/v21-design/proton-mult-g0-20261220/g0_produce.py", "27360e7d60fb88f89ca2b3605ffe01cac614e0cbe9ac60eb2534629bff6a8c47"),
    "manifests/1B_MC.txt": ("2d-unfolding/playlist_manifests/1B_MC.txt", "89328d4fafe4d59818cbd0ea5c30427fe3221b800a057d100ed79866fb8a5bad"),
    "s1_npz_sha256.txt": ("docs/orchestration/state/measurement-paper/phase1/mp2/s1_npz_sha256.txt", "5227cf566f2445123bd88198e7027c3698cc6dcf75b6ca21d64a63cd1d182d0b"),
    "carried/bins.tsv": (HERE.relative_to(REPO).as_posix() + "/bins.tsv", "cfc90b5af833e4d7258b2259623bae630f5ee988c9c81b09c09a1b9481858925"),
    "carried/omnifold_nn_core.py": ("nd-unfolding/omnifold_nn_core.py", "24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582"),
    "carried/s5c_unfold.py": ("nd-unfolding/s5c_unfold.py", "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de"),
    "carried/s5p_stage1_inspect.py": ("nd-unfolding/s5p_stage1_inspect.py", "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71"),
    "carried/xsec_nd.py": ("nd-unfolding/xsec_nd.py", "454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5"),
}
OWN = ("job.sh", "pp_lists.py", "pp_read.py", "pp_fit.py")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def old(name):
    raw = (OLD / name).read_bytes()
    if sha(raw) != GOOD_OLD[name]:
        raise SystemExit(f"{name} is not the pinned file")
    return raw


def once(b, a, new):
    if b.count(a) != 1:
        raise SystemExit(f"edit not unique ({b.count(a)}): {a[:70]!r}")
    return b.replace(a, new)


def gencmp():
    spec = importlib.util.spec_from_file_location("mk_gencmp139", OLD / "mk_gencmp139.py")
    module = importlib.util.module_from_spec(spec)
    exec(compile(old("mk_gencmp139.py"), str(OLD / "mk_gencmp139.py"), "exec"), module.__dict__)
    return module


def from_job(name):
    """a path or number that job.sh holds, so that it stands in one place only"""
    found = re.findall(rf"(?m)^{name}=(\S+)", (HERE / "job.sh").read_text())
    if len(found) != 1:
        raise SystemExit(f"job.sh has no single {name}")
    return found[0]


def sent():
    out = {f: (HERE / f).read_bytes() for f in OWN}
    for name, (path, s) in CARRIED.items():
        out[name] = (REPO / path).read_bytes()
        if sha(out[name]) != s:
            raise SystemExit(f"{name} is not the pinned file")
    return out


def inputs(files):
    """what has to be there before a job is submitted: the selected events and the twelve particle files, with their sums"""
    selset, = re.findall(r'(?m)^SELSET_SHA = "([0-9a-f]{64})"', files["pp_read.py"].decode())
    rows = [f"{selset}  {from_job('SELSET')}"]
    for line in files["s1_npz_sha256.txt"].decode().splitlines():
        s, name = line.split("  ")
        rows.append(f"{s}  {from_job('S1')}/{name}")
    if len(rows) != 13:
        raise SystemExit(f"{len(rows)} input files instead of 13")
    return ("\n".join(rows) + "\n").encode()


def submit(pins, files):
    end = gencmp().END
    head = old("submit_head.sh").replace(b"gencmp139", b"pions")
    head = once(head, b"Table IV's generator rebuild at DEF 139", b"Pions and protons, step 1")
    head = once(head, b"(pions-20261222)", b"(pions-20270119)")
    head = once(head, b"from submit_head.sh and submit_tail.sh", b"from gencmp139-20261222's submit_head.sh and submit_tail.sh")
    head = once(head, b"# 5 GiB: 33 products of about 1.6 MB and the logs", b"# 5 GiB: one file with a row per event, and the logs")
    out = [head]
    for name, raw in {"INPUTS-PIONS.sha256": pins, **files}.items():
        if not raw.endswith(b"\n") or end.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{end}'\n".encode() + raw + f"{end}\n".encode())
    tail = once(old("submit_tail.sh"), b"INPUTS-139.sha256", b"INPUTS-PIONS.sha256")
    tail = once(tail, b"@NPINS@", str(len(pins.splitlines())).encode())
    # as the proton package: one line in sacct's form, job|name|state, which cov2d's register step reads
    tail = once(tail, b'echo "SUBMITTED job=', b'st=UNKNOWN; [[ $kv =~ \\ JobState=([A-Z_]+)\\  ]] && st=${BASH_REMATCH[1]}\necho "$JOB|$J|$st"\necho "SUBMITTED job=')
    return b"".join(out) + tail


def build():
    """{file name: bytes} of the generated files"""
    files = sent()
    pins = inputs(files)
    sub = submit(pins, files)
    con = gencmp().connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes()))
    con = once(con, b"(gencmp139-20261222)", b"(pions-20270119)").replace(b"gencmp139", b"pions")
    con = once(con, b"Table IV's generator rebuild at DEF 139", b"Pions and protons, step 1")
    # the repository is public: the fetch's s.out holds the verdicts and isn't committed before the director has opened them (30 December 2026)
    con = once(con, b"# remote-commands.txt, window.txt, utc.txt. The OUT is committed before it is read.\n",
               b"# remote-commands.txt, window.txt, utc.txt. After submit, the OUT is committed before it is read. After fetch, only the sha256 and size of\n"
               b"# s.out are committed, before anybody reads it. s.out itself holds the verdicts and waits for the director.\n")
    told = b'  echo "step $x ssh_rc=$rc (output not shown: commit OUT first)"\n'
    con = once(con, told, b'  if [ "$MODE" = fetch ]; then\n    echo "step $x ssh_rc=$rc (output not shown: first commit the sha256 and size of s.out, but not s.out itself)"\n  else\n  ' + told + b"  fi\n")
    return {"INPUTS-PIONS.sha256": pins, "submit_remote.sh": sub, "connect_pions.sh": con}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_pions.py [--check]")
    if not RULE or sha((HERE / "RULE.md").read_bytes()) != RULE:
        raise SystemExit("RULE.md isn't the bound rule: nothing is written")
    rc = 0
    for name, body in build().items():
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
