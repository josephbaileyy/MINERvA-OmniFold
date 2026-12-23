#!/usr/bin/env python3
"""Write the freeze gate's generated files, or check them (freeze-gate-20261223). Run it on the final code: a merge that changes a sent
file changes submit_remote.sh, and with it the launcher and its GO.

    python3 -B mk_gate.py --private DIR [--candidates C2 C3P C4] [--check]

The committed files are for C2 and C3P: torch is not installed at NERSC yet, so C4 gets a gate of its own later (README).

DIR is outside every checkout. It holds the gate-only configurations c2.json, c3p.json and c4.json (gate_configs.py wrote them), checked
here against GATE-CONFIGS.sha256, and gets submit_remote.sh, which carries them (CONFIG-PRIVATE-1223: they are not committed).
In this folder:
runs.tsv             the runs: name, time limit in seconds, a variable to set, program, arguments. G1, G2, G3 and G5 are the committed T0 rows of
                     fs4_t0_queue.py with this gate's changes only (runs()); G4 has no T0 row.
INPUTS-GATE.sha256   the staged inputs, the bank's cv.npz and the four staged fine ratios, from the committed records.
CODE.json, configs.tsv   what freeze_gate_check.py gets.
SUBMIT.sha256        the sha256 of DIR/submit_remote.sh.
SENT.sha256          the sha256 of every file it carries; a test compares the repository's with it.
connect_gate.sh      purity139's launcher with its name, its two scripts' sha256 and the place of submit_remote.sh changed.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS, REPO = HERE.parent, HERE.parents[6]
OLD = ENS / "purity139-20261222"
END = "@@END-OF-SENT-FILE@@"
CANDIDATES = ("C2", "C3P")                          # this gate's; C2 always, the checker needs it
CONFIG = {"C2": "c2.json", "C3P": "c3p.json", "C4": "c4.json"}
LIMIT, LIMIT_REFUSED = 1140, 240                    # seconds; with the checks they fit the job's 30 minutes
PINS = ENS / "ll5d-package/newpins-20261208/inputs-sha256.txt"
sys.path.insert(0, str(REPO / "nd-unfolding"))
import fs4_t0_entry as t0  # noqa: E402
import fs4_t0_queue as t0q  # noqa: E402


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"edit not unique ({text.count(old)}): {old[:70]!r}")
    return text.replace(old, new)


def configs(private: Path, cands) -> dict:
    """{candidate: bytes}, each at its committed sha256."""
    want = dict(line.split("  ")[::-1] for line in (HERE / "GATE-CONFIGS.sha256").read_text().splitlines())
    out = {c: (private / CONFIG[c]).read_bytes() for c in cands}
    for c, raw in out.items():
        if sha(raw) != want[CONFIG[c]]:
            raise SystemExit(f"{CONFIG[c]} is not at its committed sha256")
    return out


def runs(cfg: dict) -> list:
    """The table in the design, one list per run."""
    rows = t0q.build(REPO, "@PW@")["rows"]
    spec = {c: f"@PW@/config/{CONFIG[c]}:{sha(raw)}" for c, raw in cfg.items()}

    def entry(name, task, cand="C2", config=None, env="-", limit=LIMIT):
        cols = rows[task]["cols"]
        if cols[2:5] != ["fs4_t0_entry.py", "--install", "B0"]:
            raise SystemExit(f"{task} is not a B0 row of the T0 entry")
        a = t0q.set_opt(t0q.set_opt(cols[5:], "--iters", "1"), "--out", f"@PW@/runs/{name}/out")
        a = t0q.set_opt(a, "--tag", f"gate_{name.partition('-')[0]}")
        return [name, str(limit), env, "fs4_sm_entry.py", "--candidate", cand, "--config", config or spec[cand], *a]

    base, nominal = "fs4_T0B0_stability_base", "fs4_T0B0_B_nominal"
    out = [entry("G1", base), entry("G2", nominal), entry("G3", "fs4_T0B0_E_sig")]
    a = out[0]
    inputs = [x for k in ("--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256") for x in (k, a[a.index(k) + 1])]
    out.append(["G4", str(LIMIT), "-", "smooth_candidate.py", "--candidate", "C2", "--config", spec["C2"], "--", *inputs, "--bkg-mode",
                "negweight-refined", "--truth", "nominal", "--pseudo-seed", "990000", "--threads", "32", "--iters", "1", "--out", "@PW@/runs/G4/out/G4.npz"])
    out.append(entry("G5", "fs4_T0B0_B_P2g"))
    if "C3P" in cfg:
        out.append(entry("G6", nominal, "C3P"))
    if "C4" in cfg:                                 # torch takes the pinned 32 threads only with MKL's own adjustment off
        out.append(entry("G7", nominal, "C4", env="MKL_DYNAMIC=FALSE"))
    out.append([*entry("R1-data", base, limit=LIMIT_REFUSED), "--data"])
    path, _, digest = spec["C2"].rpartition(":")
    out.append(entry("R2-config", base, config=f"{path}:{'0' if digest[0] != '0' else '1'}{digest[1:]}", limit=LIMIT_REFUSED))
    if any("\t" in x or "\n" in x for r in out for x in r):
        raise SystemExit("an argument holds a tab or a line end")
    return out


def code_files() -> list:
    """The programs and every module of this repository that they can import, at any depth, by their import statements."""
    todo, seen = ["fs4_sm_entry", "smooth_candidate"], {}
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


def state_files(rows: list) -> list:
    """The committed records the entry reads, and the files the runs name."""
    rel = json.loads((REPO / t0.RATIO_RELOCATION).read_text())
    named = {x for r in rows for x in r if x.startswith("docs/")}
    return sorted({t0.RELOCATION, t0.RATIO_RELOCATION, t0.FDSTAB_QUEUE, *(f["hypothesis"] for f in rel["files"]), *named})


def inputs(rows: list) -> str:
    staged = t0.roots(REPO)
    a = rows[0]
    cv = f"{staged['bank']}/cv.npz"
    (cv_sha,) = [line.split()[0] for line in PINS.read_text().splitlines() if line.endswith(f"  {cv}")]
    out = {staged["npz"]: a[a.index("--expect-npz-sha256") + 1], staged["bkg"]: a[a.index("--expect-bkg-sha256") + 1], cv: cv_sha,
           **dict(staged["ratios"].values())}
    return "".join(f"{h}  {p}\n" for p, h in out.items())


HEAD = [
    ("The purity-subtracted fits at 139.57 MeV (purity139-20261222)", "The freeze gate of the smooth candidates (freeze-gate-20261223)"),
    ("# submit_remote.sh is GENERATED by mk_purity139.py from submit_head.sh and submit_tail.sh; do not hand-edit it.\n",
     "# submit_remote.sh is GENERATED by mk_gate.py from purity139's submit_head.sh and this package's submit_tail.sh; do not hand-edit it.\n"
     "# It carries the gate's configuration files, so it is not committed (CONFIG-PRIVATE-1223); its sha256 is.\n"),
    ("one\n# sparse clone at the producer commit, checked; both inputs re-hashed in full; ONE held job on one CPU node, read back,\n",
     "every\n# pinned input looked for (the job hashes them); ONE held debug job on one CPU node, read back,\n"),
    ("URL=https://github.com/josephbaileyy/MINERvA-OmniFold\nC=1a08792570e688c0ff428a5d0c57848559b49531; TAG=producer-abdc88c5-ki113\n", ""),
    ("J=purity139; ACC=m5425", "J=freezegate; ACC=m5425"),
    ('TL=01:00:00; NODE_H=1.0                            # one node; about 0.4 node-hours expected (README, "Time")',
     "TL=00:30:00; NODE_H=0.5                            # one node"),
    ("5 GiB: 0.75 GiB of clone, 14 products and the logs", "5 GiB: at most 7 products of about 1 MB and the logs"),
    ("INODE_CAP=700                                      # the clone: 516 when measured (README); more is a STOP\n", ""),
    ("PW=$P/$J-$(date -u +%Y%m%dT%H%M%SZ); W=$PW/code", "PW=$P/$J-$(date -u +%Y%m%dT%H%M%SZ)"),
    ('old=$(compgen -G "$P/$J-*/status") && stop "a $J job has already started: $old"   # job.sh makes status/ first\n',
     'old=$(compgen -G "$P/$J-*/job.jobid") && stop "a $J job was already submitted: $old"   # a rerun has a GO of its own, and a script that allows it\n'),
    ('  ( set -C; cat > "$f" ) || stop "write $1"', '  mkdir -p "${f%/*}" && ( set -C; cat > "$f" ) || stop "write $1"'),
]


def submit(sent: list) -> bytes:
    head = (OLD / "submit_head.sh").read_text()
    for a, b in HEAD:
        head = once(head, a, b)
    out = [head.encode()]
    for name, raw in sent:
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    return b"".join(out) + (HERE / "submit_tail.sh").read_bytes()


def connect(private: Path, sub: bytes) -> bytes:
    con = (OLD / "connect_purity139.sh").read_text()
    con = once(con, sha((OLD / "submit_remote.sh").read_bytes()), sha(sub))
    con = once(con, sha((OLD / "fetch_remote.sh").read_bytes()), sha((HERE / "fetch_remote.sh").read_bytes()))
    con = once(con, "SL=$HERE/submit_remote.sh\n", f"SL={private}/submit_remote.sh   # private: it carries the gate's configurations\n")
    con = once(con, "The purity-subtracted fits at 139.57 MeV: the launcher (purity139-20261222)", "The freeze gate: the launcher (freeze-gate-20261223)")
    con = once(con, "# by mk_purity139.py from", "# by mk_gate.py from")
    con = once(con, "there, makes one sparse clone and submits", "there and submits")
    con = con.replace("connect_purity139.sh", "connect_gate.sh").replace("ibu-chi-data/purity139", "estimators-data/freezegate")
    return con.replace("purity139", "freezegate").encode()


def generate(private: Path, cands=CANDIDATES) -> dict:
    cfg = configs(private, cands)
    rows = runs(cfg)
    files = code_files()
    code = {Path(f).name: sha((REPO / f).read_bytes()) for f in files}
    need = ("smooth_candidate.py", "fs4_sm_entry.py", "fs4_t0_entry.py", *({"C2": "srff_refine.py", "C3P": "spl_refine.py", "C4": "mlp_refine.py"}[c] for c in cfg))
    gen = {"runs.tsv": "".join("\t".join(r) + "\n" for r in rows).encode(), "INPUTS-GATE.sha256": inputs(rows).encode(),
           "CODE.json": (json.dumps({k: code[k] for k in need}, indent=1) + "\n").encode(),
           "configs.tsv": ("\t".join(x for c, raw in cfg.items() for x in ("--config", c, f"@PW@/config/{CONFIG[c]}", sha(raw))) + "\n").encode()}
    own = ("job.sh", "GATE-CONFIGS.sha256")
    sent = [*gen.items(), *((n, (HERE / n).read_bytes()) for n in own),
            *((f"gate/{n}", (HERE / n).read_bytes()) for n in ("cheap_check.py", "gate_configs.py", "freeze_gate_check.py")),
            *((f"repo/{f}", (REPO / f).read_bytes()) for f in (*files, *state_files(rows))),
            *((f"config/{CONFIG[c]}", raw) for c, raw in cfg.items())]
    sub = submit(sent)
    gen["SENT.sha256"] = "".join(f"{sha(raw)}  {n}\n" for n, raw in sent).encode()
    gen["SUBMIT.sha256"] = f"{sha(sub)}  submit_remote.sh\n".encode()
    gen["connect_gate.sh"] = connect(private, sub)
    return {**{HERE / n: b for n, b in gen.items()}, private / "submit_remote.sh": sub}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--private", type=Path, required=True)
    ap.add_argument("--candidates", nargs="+", choices=tuple(CONFIG), default=list(CANDIDATES))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if not a.private.is_absolute() or any((p / ".git").exists() for p in (a.private, *a.private.parents)):
        raise SystemExit("--private must be an absolute folder outside every checkout")
    if a.candidates != [c for c in CONFIG if c in a.candidates] or a.candidates[0] != "C2":
        raise SystemExit("--candidates: C2 first, then C3P, then C4")
    rc = 0
    for p, body in generate(a.private, a.candidates).items():
        if a.check:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print("OK" if same else "DIFFERS", p.name, sha(body))
        else:
            p.write_bytes(body)
            p.chmod(0o600 if p.parent == a.private else 0o755 if p.suffix == ".sh" else 0o644)
            print("wrote", p.name, sha(body))
    return rc


if __name__ == "__main__":
    sys.exit(main())
