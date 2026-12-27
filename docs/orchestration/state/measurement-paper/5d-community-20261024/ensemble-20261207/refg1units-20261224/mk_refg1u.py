#!/usr/bin/env python3
"""Write this package's generated files, or check them (refg1units-20261224).

    python3 -B mk_refg1u.py            writes the files below
    python3 -B mk_refg1u.py --check    compares them; exit 1 on any difference

inputs.sha256        the eight input files that version 2's configuration pins, hashed in full at the login step; the map of the missed events is one.
weights.tsv          the 700 weight files of the 175 universes: path, size, sha256, from the coverage test's committed list. The login step compares the size;
                     the program records each sum, for truth weights after the change of the missed events' weights, and the reader compares them with OmniFold's.
cone.txt             patterns for the code copy: every repository file that the units read, from the configuration.
submit_tail.sh       feat139's, with TAIL's edits. submit_remote.sh: feat139's edits of small139's submit_head.sh, then HEAD's, the sent files, submit_tail.sh.
connect_refg1u.sh    feat139's launcher with the names changed; its fetch puts s.out into the closed folder.

Without --check it refuses while the configuration lacks the replay's or the model unfolds' pins, because the program would refuse too."""
import ast
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
C = "080ff78be654074aa74095ae551493186c2aa5bc"      # the frozen commit: the one whose config.json pins the map, the lists of changed columns and the listing with OmniFold's new products


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


R = load(ENS / "refg1replay-20261224/mk_refg1r.py")
F, W = R.F, R.F.W
REPO, sha, once, END, edited = W.S.REPO, W.sha, W.once, W.END, R.edited
CFG = json.loads((REPO / "nd-unfolding/ref_g1_139/config.json").read_text())
OWN = CFG["inputs"]["missed_weights"]                # amendment 1
WEIGHTS = ENS / "ll5d139-launch-20261223/inputs/weights139.json"
SENT = ("inputs.sha256", "weights.tsv", "cone.txt", "made.txt", "run_units.py", "job.sh")
TITLE = b"REF-G1-139's IBU units for version 2"
HEAD = [
    (F.TITLE, TITLE), (b"(feat139-20261224)", b"(refg1units-20261224)"), (b"mk_feat139.py", b"mk_refg1u.py"),
    (b"the three input files hashed in full without moving their access times;", b"the pinned input files hashed in full without moving their access times;"),
    (b"J=feat139; ACC=m5425\n", b"J=refg1u; ACC=m5425\n"),
    (b"TL=01:55:00; NODE_H=2                              # one node; the rules' limit is 2 node-hours",
     b"TL=02:30:00; NODE_H=2.5                            # one node; the declaration's limit is 5 node-hours; run_units.py stops itself after 2.2"),
    (b"NEED_KIB=2097152; NEED_INODES=1500                 # 2 GiB: 0.75 GiB of clone, ten small products and the logs",
     b"NEED_KIB=2097152; NEED_INODES=1000                 # 2 GiB: 0.75 GiB of clone, one tar and the logs; the units stay in the node's memory"),
    (b"INODE_CAP=1200                                     # the clone (README); more is a STOP",
     b"INODE_CAP=900                                      # the clone (README); more is a STOP"),
]
TAIL = [*R.TAIL[:2],
        (b"""# The program makes its JSON files with a hard link. If scratch refuses one, stop here and not after the controls.
ln "$PW/cone.txt" "$PW/hardlink-test" && [ "$PW/cone.txt" -ef "$PW/hardlink-test" ] || stop "scratch refuses a hard link"
""", b""),
        (b"# The three input files, there and with their full sums. Python opens", b"# The pinned input files, there and with their full sums; the weight files, there and ours with the pinned size. Python opens"),
        (b"'import hashlib, sys\n", b"'import hashlib, os, stat, sys\n"),
        (b"""sys.exit(bad or len(rows) != 3)' "$W/nd-unfolding/joint139" "$PW/inputs.sha256" || stop "an input file is missing, not ours, or not the pinned one\"""",
         b"""rows_w = [ln.split("\\t") for ln in open(sys.argv[3]).read().splitlines()]
wrong = 0
for path, size, _ in rows_w:
    try:
        s = os.lstat(path)
        ok = stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and s.st_size == int(size)
    except OSError:
        ok = False
    if not ok:
        wrong += 1; print(f"{path}: NOT THERE, NOT OURS OR ANOTHER SIZE")
print(f"weight files with the pinned size: {len(rows_w) - wrong} of {len(rows_w)}")
sys.exit(bad or wrong or len(rows) != 8 or len(rows_w) != 700)' "$W/nd-unfolding/joint139" "$PW/inputs.sha256" "$PW/weights.tsv" \\
  || stop "an input file is missing, not ours, or not the pinned one\""""),
        (b" --licenses=scratch ", b" --licenses=scratch,cfs ")]     # the map is in the project space


def inputs():
    i, r = CFG["inputs"], CFG["ratios"]
    rows = [(i[f"{k}_sha256"], i[k]) for k in ("of_inputs_5d", "bkg_dump", "flux_universe_file")] + [(i["bank_cv_sha256"], f"{i['bank']}/cv.npz")]
    rows += [(r["sha256"][v], f"{r['dir']}/{v}.json") for v in CFG["vertices"]]
    rows += [(OWN["map_sha256"], OWN["map"])] if OWN["map_sha256"] else []
    return "".join(f"{h}  {p}\n" for h, p in rows).encode()


def weights():
    """ref_g1_139.unit_reads and s5p_universe.weight_keys: a detector universe has its denominator as a histogram, any other as event weights."""
    line, = [x for x in (REPO / "nd-unfolding/s1_assemble.py").read_text().splitlines() if x.startswith("DETECTOR_BANDS = ")]
    detector = ast.literal_eval(line.split("=", 1)[1].strip())
    files, out = json.loads(WEIGHTS.read_text())["files"], []
    for f in json.loads((REPO / CFG["listing"]["path"]).read_text())["files"]["e_universes"]:
        tag = Path(f["path"]).name[len("S1_"):-len(".npz")]
        own = tag.rsplit("_", 1)[0] in detector
        d = CFG["inputs"]["detector_dir" if own else "bank"]
        out += [f"{d}/{tag}_{k}.npy" for k in ("wt", "wr", "denom_nd" if own else "tdw", "bkgw")]
    return "".join(f"{p}\t{files[p]['size']}\t{files[p]['sha256']}\n" for p in sorted(out)).encode()


def cone():
    icfg = json.loads((REPO / CFG["ibu1_config"]).read_text())
    want = {CFG["definition"]["path"], CFG["listing"]["path"], CFG["replay"]["path"], icfg["contract"]["path"], "nd-unfolding/joint139/noatime139.py", OWN["amendment"], *OWN["code_sha256"]}
    want |= {f["path"] for f in OWN["columns"]}
    for v in CFG["class_verdicts"].values():
        want |= {v["path"], v.get("manifest", {}).get("path")}
    code = {*CFG["code_sha256"], *icfg["code_sha256"]}
    folders = ("nd-unfolding/ibu1/", "nd-unfolding/pv-ladder/", "nd-unfolding/ref_g1_139/")
    want |= {p for p in code if not p.startswith(folders) and p.count("/") > 1}
    return "".join(f"/{p}\n" for p in ("nd-unfolding/*.py", *folders, *sorted(p for p in want - {None} if not p.startswith(folders)))).encode()


def tail():
    return edited((ENS / "feat139-20261224/submit_tail.sh").read_bytes(), TAIL)


def made():
    return {"inputs.sha256": inputs(), "weights.tsv": weights(), "cone.txt": cone()}


def submit(commit, files):
    """``files``: what replaces the made files, for the tests."""
    files = made() | files
    out = [once(edited((W.SMALL / "submit_head.sh").read_bytes(), F.HEAD + HEAD), b"@C@", commit.encode())]
    for name in SENT:
        raw = files[name] if name in files else (HERE / name).read_bytes()
        if name == "job.sh":
            raw = once(raw, b"\nC=@C@\n", f"\nC={commit}\n".encode())
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    return b"".join(out) + tail()


def connect(sub, fetch):
    b = once(F.connect(sub, fetch), F.TITLE, TITLE)
    b = once(b, b"(feat139-20261224)", b"(refg1units-20261224)")
    b = once(b, b"by mk_feat139.py from winj139's connect_winj139.sh; do not hand-edit. One gate more: the hub's NERSC-STOP file.",
             b"by mk_refg1u.py from FEATURES-139's launcher; do not hand-edit. Its gates are unchanged.")
    b = once(b, b"a folder on both closed lists that must be there already,", b"a closed folder that must be there already,")
    b = once(b, b"Nobody opens it: unpack139.py unpacks it there.", b"unpack_units.py unpacks it there.")
    return b.replace(b"feat139-closed", b"refg1u-closed").replace(b"feat139", b"refg1u")


def generate(commit=None):
    if commit is None:
        if len(C) != 40:
            raise SystemExit("C, the frozen commit, is not filled in")
        open_ = [k for k, v in {"replay": CFG["replay"], **CFG["class_verdicts"]}.items() if not v["sha256"] or not v.get("manifest", v)["sha256"]]
        open_ += [k for k, v in {"the map": OWN["map_sha256"], "the lists of changed columns": all(f["sha256"] for f in OWN["columns"])}.items() if not v]
        if open_:
            raise SystemExit(f"still open in config.json: {open_}")
        commit = C
    sub, fetch = submit(commit, {}), (HERE / "fetch_remote.sh").read_bytes()
    return {**made(), "submit_tail.sh": tail(), "submit_remote.sh": sub, "connect_refg1u.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_refg1u.py [--check]")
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
