#!/usr/bin/env python3
"""Write the files of C4's development launch, or check them (c4-dev-20261224). Run it on the final code.

    python3 -B mk_c4dev.py --private DIR smoke [--check]
    python3 -B mk_c4dev.py --private DIR main --records FILE --nodes N --time HH:MM:00 [--used H] [--lanes N] [--budget H] [--ruled TEXT] [--check]     FILE: the smoke's records.json, as fetched
    python3 -B mk_c4dev.py --private DIR redo1..redo9 --records FILE --earlier FILE [FILE ..] --nodes N --time HH:MM:00 --used H [--lanes N] [--cleared TEXT]
        [--aside TEXT] [--budget H] [--ruled TEXT] [--check]
        --earlier: records.json of every stage since the smoke, for the largest peak and time; --used: node-hours of all jobs so far, from sacct;
        --lanes: fewer than the rule gives, in main only with --ruled, and then --budget limits what the job can be charged, not its price; --cleared: who allowed a redo after a STOP, and when; --aside: who allowed that a product
        without its loss file is set aside and its row runs again, and when; --used: what all jobs so far were charged; in main
        only if there was more than the smoke; --ruled: the director's ruling, for a --budget other than 8 node-hours or a job in which not all rows can start
    python3 -B mk_c4dev.py --private DIR products [--check]

DIR is outside every checkout. `smooth_rest.py --candidate C4 dev manifests` made DIR/prep there: the six configurations and prep.json, checked here against
C4-CONFIGS.sha256 (CONFIG-PRIVATE-1223: they are not committed). DIR gets the submit scripts, which carry them. In this folder:
queue/          smooth_rest.py's K1 queue at the root named in ROOT
manifests.args, INPUTS.sha256   what the job needs to make the configurations again
SENT.sha256     every file that the smoke's submit script carries, for all stages
connect_<stage>.sh, fetch_<stage>.sh, SUBMIT-<stage>.sha256   the launcher (purity139's, names and pins changed), its fetch, the submit script's sha256
"""
import argparse
import hashlib
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS, REPO = HERE.parent, HERE.parents[6]
OLD = ENS / "purity139-20261222"
sys.path[:0] = [str(HERE), str(ENS / "freeze-gate-20261223"), str(REPO / "nd-unfolding")]
import mk_gate as gate  # noqa: E402
import records  # noqa: E402
import smooth_rest  # noqa: E402

sha, once = gate.sha, gate.once
sd = smooth_rest.Development("C4").sd         # smooth_dev.py with C4's settings
ROOT = (HERE / "ROOT").read_text().strip()
ACCOUNT = "m3246_g"
STATE = "docs/orchestration/state"
SIGMA, NAMES = f"{STATE}/s5n/stage1/dev_receipt.json", f"{STATE}/s5e/cand/assess_receipt.json"
SMOKE_TL = "01:00:00"                           # one node, all four rows at once: C2's rows took 6 minutes there, and C4's largest fit adds about 3

# a lane takes a row by mkdir: with uutils' mkdir (0.2.2 and 0.8.0, by its source) two lanes can take the same row
MKDIR = """v=$(mkdir --version) || stop "mkdir --version"
v=${v%%$'\\n'*}; echo "mkdir on this login node: $v"      # that the compute nodes have the same is an assumption
[[ $v == *"GNU coreutils"* ]] || stop "mkdir is not GNU's: two lanes could take the same row"
"""


ASIDE = """shopt -s nullglob
aside() {   # aside <new folder> <product>
  local f
  if [ ! -e "$1" ]; then [ -f "$2" ] && [ ! -e "$2.loss.json" ] && mkdir -p "$1" || stop "$2 is not a product without its loss file"; fi
  for f in "$2" "$2.loss.json.partial-"*; do [ ! -e "$f" ] || mv -n -- "$f" "$1/" || stop "move $f"; done
  [ ! -e "$2" ] || stop "$2 is still there"
  echo "set aside: $1"
}
"""


def inputs() -> dict:
    import fs4_t0_entry as t0
    staged = t0.roots(REPO)
    row = (REPO / t0.FDSTAB_QUEUE).read_text().splitlines()
    a = next(line for line in row if "--expect-npz-sha256" in line).split("\t")
    return {staged[k]: a[a.index(f"--expect-{k}-sha256") + 1] for k in ("npz", "bkg")}


def code_files() -> list:
    """Both programs of the rows, smooth_rest.py and what it loads, and every module of this repository that they can import."""
    import ast
    todo, seen = ["smooth_candidate", "s5e_candidate", "smooth_rest", "smooth_dev", "smooth_select"], {}     # smooth_rest loads the last two by path
    while todo:
        m = todo.pop()
        p = next((d / f"{m}.py" for d in (REPO / "nd-unfolding", REPO / "2d-unfolding") if (d / f"{m}.py").is_file()), None)
        if p is None or m in seen:
            continue
        seen[m] = p
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.Import):
                todo += [a.name.split(".")[0] for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                todo.append(n.module.split(".")[0])
    return sorted(str(p.relative_to(REPO)) for p in seen.values())


def queue(prep: Path) -> dict:
    npz, bkg = inputs()
    with tempfile.TemporaryDirectory() as d:
        sd.queue(f"{prep}:{sha(prep.read_bytes())}", npz, bkg, ROOT, Path(d) / "q", None, ACCOUNT, config_dir=f"{ROOT}/config")
        return {p.name: p.read_bytes() for p in sorted((Path(d) / "q").iterdir())}


def hours(tl: str) -> float:
    h, m, s = (int(x) for x in tl.split(":"))
    return h + m / 60 + s / 3600


def head(stage: str, nodes: int, tl: str, qos: str, lanes: int, reserve: str) -> str:
    text = (OLD / "submit_head.sh").read_text()
    for a, b in (
        ("The purity-subtracted fits at 139.57 MeV (purity139-20261222)", f"C4's development runs, stage {stage} (c4-dev-20261224)"),
        ("submit_remote.sh is GENERATED by mk_purity139.py from submit_head.sh and submit_tail.sh; do not hand-edit it.",
         f"submit_{stage}.sh is GENERATED by mk_c4dev.py from purity139's submit_head.sh and this package's submit_tail.sh; do not hand-edit it."),
        ("the queue, cov2d's jobs, the m5425 balance and the scratch room; one new PW; the sent files, each against its sha256; one\n"
         "# sparse clone at the producer commit, checked; both inputs re-hashed in full; ONE held job on one CPU node, read back,\n",
         f"the queue, cov2d's jobs, the {ACCOUNT} balance and the scratch room; the root and what this stage needs there; every\n"
         f"# pinned input looked for (the programs hash them); ONE held job on {nodes} GPU node(s) in CPU mode, read back,\n"),
        ("URL=https://github.com/josephbaileyy/MINERvA-OmniFold\nC=1a08792570e688c0ff428a5d0c57848559b49531; TAG=producer-abdc88c5-ki113\n",
         f"STAGE={stage}; NODES={nodes}; Q={qos}; LANES={lanes}; RESERVE={reserve}\n"),
        ("J=purity139; ACC=m5425", f"J=c4dev_{stage}; ACC={ACCOUNT}"),
        ('TL=01:00:00; NODE_H=1.0                            # one node; about 0.4 node-hours expected (README, "Time")',
         f"TL={tl}; NODE_H={nodes * hours(tl):g}"),
        ("NEED_KIB=5242880; NEED_INODES=2000                 # 5 GiB: 0.75 GiB of clone, 14 products and the logs",
         "NEED_KIB=1048576; NEED_INODES=3000                 # 1 GiB and 3,000 files and folders for all of K1"),
        ("INODE_CAP=700                                      # the clone: 516 when measured (README); more is a STOP\n", ""),
        ("PW=$P/$J-$(date -u +%Y%m%dT%H%M%SZ); W=$PW/code", f"PW={ROOT}"),
        ('old=$(compgen -G "$P/$J-*/status") && stop "a $J job has already started: $old"   # job.sh makes status/ first\n', ""),
        ('  ( set -C; cat > "$f" ) || stop "write $1"', '  mkdir -p "${f%/*}" && ( set -C; cat > "$f" ) || stop "write $1"'),
    ):
        text = once(text, a, b)
    return text


def connect(stage: str, private: Path, submit: bytes, fetch: bytes) -> bytes:
    con = (OLD / "connect_purity139.sh").read_text()
    con = once(con, sha((OLD / "submit_remote.sh").read_bytes()), sha(submit))
    con = once(con, sha((OLD / "fetch_remote.sh").read_bytes()), sha(fetch))
    con = once(con, "SL=$HERE/submit_remote.sh\n", f"SL={private}/submit_{stage}.sh   # private: the smoke's carries the configurations\n")
    con = once(con, "SF=$HERE/fetch_remote.sh\n", f"SF=$HERE/fetch_{stage}.sh\n")
    con = once(con, "The purity-subtracted fits at 139.57 MeV: the launcher (purity139-20261222)", f"C4's development runs, stage {stage}: the launcher (c4-dev-20261224)")
    con = once(con, "# by mk_purity139.py from", "# by mk_c4dev.py from")
    con = once(con, "submit makes one new PW, writes the package's files there, makes one sparse clone and submits ONE CPU job on m5425",
               f"submit works in one root and submits ONE job on GPU nodes in CPU mode on {ACCOUNT}")
    con = con.replace("connect_purity139.sh", f"connect_{stage}.sh").replace("ibu-chi-data/purity139", "estimators-data/c4dev")
    return con.replace("purity139", "c4dev").encode()


def generate(private: Path, stage: str, rec=None, nodes=None, tl=None, used=None, earlier=(), lanes=None, cleared=None, budget=None, ruled=None, aside=None) -> dict:
    prep = private / "prep"
    want = dict(line.split("  ")[::-1] for line in (HERE / "C4-CONFIGS.sha256").read_text().splitlines())
    if sorted(want) != sorted(f"c4_{n}.json" for n in sd.NAMES) or any(sha((prep / n).read_bytes()) != h for n, h in want.items()):
        raise SystemExit("a configuration is not at its committed sha256")
    fetch = once((HERE / "fetch_remote.sh").read_text(), "STAGE=@STAGE@", f"STAGE={stage}").encode()
    gen = {}
    if stage == "products":             # a fetch only: its submit script refuses
        submit = b"#!/bin/bash\necho 'STOP this stage only fetches'; exit 2\n"
    elif stage == "smoke":
        q = queue(prep / "prep.json")
        ins = inputs()
        (npz, npz_sha), (bkg, bkg_sha) = ins.items()
        args = ["--npz", npz, "--bkg", bkg, "--expect-npz-sha256", npz_sha, "--expect-bkg-sha256", bkg_sha,
                "--sigma", f"@ROOT@/repo/{SIGMA}:{sd.SIGMA_SHA256}", "--names", f"@ROOT@/repo/{NAMES}:{sd.NAMES_SHA256}"]
        gen = {**{f"queue/{n}": b for n, b in q.items()}, "manifests.args": ("\t".join(args) + "\n").encode(),
               "INPUTS.sha256": "".join(f"{h}  {p}\n" for p, h in ins.items()).encode()}
        sent = [*gen.items(), *((n, (HERE / n).read_bytes()) for n in ("job.sh", "records.py", "C4-CONFIGS.sha256")),
                *((f"repo/{f}", (REPO / f).read_bytes()) for f in (*code_files(), SIGMA, NAMES)),
                *((f"config/{p.name}", p.read_bytes()) for p in sorted(prep.iterdir()))]
        out = [head(stage, 1, SMOKE_TL, "regular", len(records.SMOKE), ",".join(["1200"] * len(records.ORDER))).encode()]
        for name, raw in sent:
            if not raw.endswith(b"\n") or gate.END.encode() in raw or b"\0" in raw:
                raise SystemExit(f"{name} cannot be carried in a heredoc")
            out.append(f"put {name} {sha(raw)} <<'{gate.END}'\n".encode() + raw + f"{gate.END}\n".encode())
        submit = b"".join(out) + (HERE / "submit_tail.sh").read_bytes()
        gen["SENT.sha256"] = "".join(f"{sha(raw)}  {n}\n" for n, raw in sent).encode()
    else:
        import json
        docs = [json.loads(e) for e in earlier]
        budget = budget or records.BUDGET
        p = records.plan(json.loads(rec), records.N_ROWS, docs, nodes, int(3600 * hours(tl)), used, float("inf") if stage == "main" and lanes else budget, lanes)
        print(json.dumps(p), file=sys.stderr)
        if [d["stage"] for d in docs] != (["main"] + [f"redo{i}" for i in range(1, int(stage[4:]))] if stage != "main" else []):
            raise SystemExit("--earlier: the records of main and of every redo so far, in order")
        if any(d["stop"] for d in docs) and not cleared:
            raise SystemExit("to the director and tier3-design: an earlier stage stopped; memory may have run out although the rule for the lanes was kept")
        half = sorted(r for r, d in docs[-1]["rows"].items() if d.get("half")) if docs else []
        if bool(half) != bool(aside):
            raise SystemExit(f"to the director and tier3-design, then --aside: a product without its loss file: {' '.join(half) or 'none'}")
        before, most = json.loads(rec)["node_hours"] if used is None else used, nodes * hours(tl)
        if not (before > 0 and before + most <= budget):
            raise SystemExit(f"to the director: {before:g} node-hours used and {most:g} more at most, over {budget}")
        if used is not None and used < json.loads(rec)["node_hours"]:
            raise SystemExit("--used is less than the smoke alone")
        if not p["all_can_start"] and not ruled:
            raise SystemExit(f"to the director, or another --nodes and --time: not all {p['rows']} rows can start if they take {records.SLOWER:g} times as long as in the smoke")
        text = head(stage, nodes, tl, "regular", p["lanes"], p["reserve_s"])
        i = text.index('mkdir "$PW" "$PW/logs"')
        root = (MKDIR + f'[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || stop "no root $PW"\n'
                + "".join(f"[ \"$(sha256sum < {n}/records.json)\" = '{sha(b)}  -' ] || stop \"the records of {n} are not the ones this job was planned from\"\n"
                          for n, b in (("smoke", rec), *((d["stage"], e) for d, e in zip(docs, earlier))))
                + (f"# after a STOP; allowed by: {' '.join(cleared.split())}\n" if cleared else "")
                + (f"# limit {budget:g} node-hours{f' for what is charged, with {lanes} rows at once on a node' if stage == 'main' and lanes else ''}; ruled by: {' '.join(ruled.split())}\n" if ruled else "") +
                f'sha256sum -c --quiet --strict sent.sha256 || stop "a sent file changed"\n'
                f'[ ! -e "$STAGE" ] && [ ! -e "$STAGE.jobid" ] || stop "stage $STAGE was already submitted"\n'
                '[ ! -e k1/SHA256SUMS ] || stop "K1 is already complete"\n')
        if half:                        # moved, never deleted, and not opened; a submit that stopped later can be repeated
            where = dict(records.rows(HERE / "queue/queue.tsv"))
            root += (f"# a product without its loss file is set aside; allowed by: {' '.join(aside.split())}\n" + ASIDE
                     + "".join(f"aside aside/{docs[-1]['stage']}/{r} {where[r]}\n" for r in half))
        submit = (text[:i] + root).encode() + (HERE / "submit_tail.sh").read_bytes()
    out = {HERE / n: b for n, b in gen.items()}
    out[HERE / f"fetch_{stage}.sh"] = fetch
    out[HERE / f"SUBMIT-{stage}.sha256"] = f"{sha(submit)}  submit_{stage}.sh\n".encode()
    out[HERE / f"connect_{stage}.sh"] = connect(stage, private, submit, fetch)
    out[private / f"submit_{stage}.sh"] = submit
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--private", type=Path, required=True)
    ap.add_argument("stage")
    ap.add_argument("--records", type=Path)
    ap.add_argument("--nodes", type=int, choices=range(1, 11))
    ap.add_argument("--time", choices=[f"{h:02}:{m:02}:00" for h in range(1, 7) for m in (0, 15, 30, 45)])
    ap.add_argument("--budget", type=float)
    ap.add_argument("--ruled")
    ap.add_argument("--used", type=float)
    ap.add_argument("--earlier", type=Path, nargs="+")
    ap.add_argument("--lanes", type=int, choices=range(1, records.MAX_LANES + 1))
    ap.add_argument("--cleared")
    ap.add_argument("--aside")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if not a.private.is_absolute() or any((p / ".git").exists() for p in (a.private, *a.private.parents)):
        raise SystemExit("--private must be an absolute folder outside every checkout")
    if not re.fullmatch(r"smoke|main|redo[1-9]|products", a.stage) or (a.records is None) == bool(re.match("main|redo", a.stage)):
        raise SystemExit("the stage is smoke, main, redo1 to redo9 or products; --records belongs to main and redo")
    redo = a.stage.startswith("redo")
    if (a.earlier is not None) != redo or redo and a.used is None or a.used is not None and a.records is None or (a.cleared or a.aside) and not redo or a.lanes and not (redo or a.stage == "main" and a.ruled):
        raise SystemExit("--used and --earlier belong to a redo, both, and --used also to main; --cleared and --aside only to a redo; --lanes to a redo, and to main with --ruled")
    if any((x is None) == (a.records is not None) for x in (a.nodes, a.time)) or a.budget is not None and not a.ruled or a.ruled and a.records is None:
        raise SystemExit("--nodes and --time belong to main and redo; another --budget needs the director's ruling as --ruled")
    rc = 0
    for p, body in generate(a.private, a.stage, a.records and a.records.read_bytes(), a.nodes, a.time, a.used,
                            [p.read_bytes() for p in a.earlier or ()], a.lanes, a.cleared, a.budget, a.ruled, a.aside).items():
        if a.check:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print("OK" if same else "DIFFERS", p.name, sha(body))
        else:
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(body)
            p.chmod(0o600 if p.parent == a.private else 0o755 if p.suffix == ".sh" else 0o644)
            print("wrote", p.name, sha(body))
    return rc


if __name__ == "__main__":
    sys.exit(main())
