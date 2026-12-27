#!/usr/bin/env python3
"""Write the files of both steps, or check them: trial/ and all/, each with inputs.txt, submit_remote.sh, fetch_remote.sh and, once COMMIT is set, its launcher.

    python3 -I -B mk_steps.py --repo <a clone with main> [--check]

The first two scripts come from submit.tmpl and fetch.tmpl, inputs.txt from runs.tsv. The launcher is the one of small139-20261222 with its name, title,
output folder and two script digests changed, and with the hub's NERSC-STOP file as one gate more, like the match's (../match/mk_launch.py)."""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[7] / "nd-unfolding/few_vars"))
import fv_batch  # noqa: E402

COMMIT = "0" * 40                                        # the commit with these programs; zeros: not pinned yet
PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/runs"
SMALL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/small139-20261222/connect_small139.sh"
SMALL_SHA = "7286b2782bda7c112e50ecdb91d30291c40bc5f6a5c8d1ebee12719a6df3d1fe"  # the bytes that submitted small139
NEEDS_TRIAL = '''before=$(compgen -G "$P/fv5d-trial-*/run/log/DONE-0" | wc -l)
[ "$before" -eq 1 ] || stop "the trial has $before parts done, not 1"
'''
# step: selection, nodes, time limit, node-hours at most, last start of a run in seconds
STEPS = {"trial": ("first", 1, "00:45:00", "0.75", 1500), "all": ("rest", 4, "01:45:00", "7", 5100)}
GATE = b'[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK"'
STOPGATE = b'[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || { echo "REFUSED: $STOPFILE is there: no new NERSC step"; exit 3; }\n'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def once(b, old, new):
    if b.count(old) != 1:
        raise SystemExit(f"{old!r} occurs {b.count(old)} times, not once")
    return b.replace(old, new)


def fill(name, marks):
    text = (HERE / name).read_text()
    for k, v in marks.items():
        text = text.replace(f"@{k}@", str(v))
    if left := re.search(r"@[A-Z_0-9]+@", text):
        raise SystemExit(f"{name}: {left[0]} has no value")
    return text.encode()


def scripts(step):
    """inputs.txt, submit_remote.sh and fetch_remote.sh of one step."""
    selection, parts, limit, hours, last = STEPS[step]
    paths = sorted({p for r in fv_batch.select(HERE / "runs.tsv", selection) for _, p, _ in [*r["shared"], *r["own"], [None, *r["released"]]]})
    inputs = "".join(p + "\n" for p in paths).encode()
    marks = {"PKG": PKG, "STEP": step, "C": COMMIT + (" # the commit with these programs" if COMMIT != "0" * 40 else " # NOT PINNED YET: the commit with these programs"),
             "J": f"fv5d_{step}", "TL": limit, "NODE_H": hours, "PARTS": parts, "ARRAY": "0" if parts == 1 else f"0-{parts - 1}", "SELECT": selection, "LAST": last,
             "BRACE": "0" if parts == 1 else "{" + ",".join(map(str, range(parts))) + "}", "INPUTS_SHA": sha(inputs), "BEFORE": NEEDS_TRIAL if step == "all" else "",
             "BEFORE_TEXT": " and the trial" if step == "all" else ""}
    return {"inputs.txt": inputs, "submit_remote.sh": fill("submit.tmpl", marks), "fetch_remote.sh": fill("fetch.tmpl", marks)}


def launcher(step, body, repo):
    con = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{COMMIT}:{SMALL}"], capture_output=True, check=True).stdout
    if sha(con) != SMALL_SHA:
        raise SystemExit("small139's launcher is not the one that ran")
    title = {"trial": b"the trial", "all": b"all other runs"}[step]
    for old, new in ((b"The rounding repeats and the closure runs at 139.57 MeV", b"Version 2's variations with the missed events' own weights, " + title),
                     (b"(small139-20261222)", b"(missed-weights-20261226/runs)"),
                     (b"submit makes one new PW, writes the package's files there, makes one sparse clone and submits ONE CPU job on m5425;",
                      b"submit makes one new PW with one sparse clone and submits ONE CPU array job on m5425;"),
                     (b"/ibu-chi-data/small139\n", b"/ens-build-data/fv5d\n"),
                     (b"REPOROOT=$HERE/../../../../../../..\n", b"REPOROOT=$HERE/../../../../../../../../..\nSTOPFILE=/home/agent/director-tools/hub/NERSC-STOP\n"),
                     (b"by mk_small139.py from arrays-a's connect_arrays_a.sh; do not hand-edit. Its gates, snapshot and step are unchanged.",
                      b"by mk_steps.py from small139's launcher; do not hand-edit. One gate more: the hub's NERSC-STOP file."), (GATE, STOPGATE + GATE)):
        con = once(con, old, new)
    con = con.replace(b"connect_small139", b"connect_fv5d_" + step.encode()).replace(b"small139-[0-9]", b"fv5d-" + step.encode() + b"-[0-9]")
    con = once(con, b"not a small139 PW name", b"not a PW name of this step")
    for var, name in (("SL_SHA", "submit_remote.sh"), ("SF_SHA", "fetch_remote.sh")):
        con = once(con, re.search(rf"\n{var}=[0-9a-f]{{64}}\n".encode(), con)[0], f"\n{var}={sha(body[name])}\n".encode())
    return con


def generate(repo):
    out = {}
    for step in STEPS:
        body = scripts(step)
        if COMMIT != "0" * 40:
            body[f"connect_fv5d_{step}.sh"] = launcher(step, body, repo)
        out.update({f"{step}/{name}": b for name, b in body.items()})
    return out


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_steps.py --repo <clone> [--check]")
    bad = 0
    for name, body in generate(argv[1]).items():
        p = HERE / name
        if argv[2:]:
            same = p.is_file() and p.read_bytes() == body
            bad += not same
        else:
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(body)
            p.chmod(0o755 if name.endswith(".sh") else 0o644)
        print("wrote" if not argv[2:] else "OK" if same else "DIFFERS", name, sha(body))
    if COMMIT == "0" * 40:
        print("no launcher: the commit isn't pinned yet")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
