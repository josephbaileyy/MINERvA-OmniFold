#!/usr/bin/env python3
"""Re-derive v2's central-value record (README.md) from this repository's committed bytes. No NERSC, no writes.

    python3 -I -B check_central139.py        # prints one line per check; exit 0 all hold, 1 any fails

Every input is read with `git show <rev>:<path>` (HEAD, or the producer commit), so an uncommitted edit cannot pass.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "--show-toplevel"], check=True,
                      capture_output=True, text=True).stdout.strip()
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
B1 = ("docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/fetch-run2-20261203/out/"
      "of_inputs_5d_v2.npz.eavail139.json.txt")
S = f"{E}/refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out"
S_SHA = "04c918f96048f4eb2aa00206db295c96618ac0aa95a0eae01f5a79bd233dd5b8"          # submit-verdict-20261211.txt
ABDC = "abdc88c52b909cfc1eb658ae97bd9defc8f640e7"
PATCHER = "bec0fa92701d768a5a4bd2cae1f0ab1a9bf7e1fc"          # eavail139_patch.py as binding 1 run 2 ran it
NPZ, DUMP = "eav139-b1-run2/out/of_inputs_5d_v2.npz", "eav139-u1a/lane4/out/bkg/bkg_dump.npz"
SOURCE = "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"          # of_inputs_5d.npz
KEY = "w_truth_comp"
KEY_COMMIT = "3c784efc1ad967a07b6d6e47565950aad41a5b92"       # the KI-113 fix, where the key name first appears
SOURCE_COMMIT = "50402c0a3"                                    # the source npz's digest, committed 2026-09-24
WANT = {"product/data_b-_j-.npz": "91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365",
        "product/ensemble-columns/data_b-_j-.w.npz": "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5",
        "product/ensemble-union/data_b-_j-.union.npz": "72568b595bf1690927a43d725b6acce44bd3456c27e14df75015113bf68fad16",
        "run.json": "30f564ee0c891ce68fb35cd3c82fd43b054f3154a2a7f86e65201516e1b0f8b9"}
bad = 0


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(*a):
    return subprocess.run(["git", "-C", ROOT, *a], check=True, capture_output=True).stdout


def show(path, rev="HEAD"):
    return git("show", f"{rev}:{path}")


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")


def block(raw, rel):
    """the fetch's one `== FILE` block for this PW file, at exactly its printed length and digest"""
    hits = list(re.finditer(rb"^== FILE /pscratch/sd/j/josephrb/ensemble-refree-leg-20261211/" + re.escape(rel).encode() +
                            rb" sha256=([0-9a-f]{64}) bytes=(\d+)\n", raw, re.M))
    if len(hits) != 1:
        raise SystemExit(f"{rel}: {len(hits)} blocks")
    m = hits[0]
    b = raw[m.end():m.end() + int(m[2])]
    if sha(b) != m[1].decode():
        raise SystemExit(f"{rel}: bytes are not the printed digest")
    return b


raw = show(S)
check("the fetch is the one the PASS verdict read", sha(raw) == S_SHA, S_SHA)
main, rep = (json.loads(block(raw, f"{p}/r1/run.json")) for p in ("main", "repeat"))
done, sums = block(raw, "main/r1/ensemble_data.done"), block(raw, "main/r1/SHA256SUMS")

print("\n(1) inputs = the setA139 pins")
pins = {i["name"]: i["sha256"] for i in json.loads(show(f"{E}/inputs-139-20261211/inputs-139.json"))["inputs"]}
for which, run in (("main", main), ("repeat", rep)):
    check(f"{which}: r1 read exactly the two setA139 inputs, at their pins",
          run["reads"] == {f"/pscratch/sd/j/josephrb/{n}": pins[n] for n in (NPZ, DUMP)},
          " ".join(d[:8] for d in run["reads"].values()))
gen = show(f"{E}/arrays-a-20261210/make_arrays_a_tables.py").decode()
lines = [f'V2 = PS + "{NPZ.rsplit("/", 1)[0]}/"', 'IN_PLACE = {f"{mpt.S}/inputs/of_inputs_5d.npz": V2 + "of_inputs_5d_v2.npz",',
         f'            f"{{mpt.S}}/inputs/bkg_dump.npz": PS + "{DUMP}",', f'SA139_INPUT_ROOTS = (V2.rstrip("/"), PS + "{DUMP.rsplit("/", 1)[0]}")',
         'INPUTS139 = f"{ENS}/inputs-139-20261211/inputs-139.json"']
missing = [ln for ln in lines if sum(g.split("  #")[0] == ln for g in gen.splitlines()) != 1]
check("the setA139 table generator reads both, at those pins", not missing, "; ".join(missing))

print(f"\n(2) no {KEY} key in the npz")
rec = json.loads(show(B1))
patch = show("nd-unfolding/eavail139_patch.py", PATCHER)
check("the npz's own write receipt", rec["out_sha256"] == pins[NPZ] and rec["source_sha256"] == SOURCE, f"{rec['out_sha256'][:8]} from {SOURCE[:8]}")
check("it was written by the committed patcher", rec["code_sha256"]["eavail139_patch.py"] == sha(patch), sha(patch)[:8])
want = ('    arrays = {k: z[k] for k in z.files}\n'
        '    arrays.update(MCgen=MCgen_v2, denom_nd=denom_v2, **{epm.DUMP_KEY: np.float64(V2)},\n'
        '                  eavail139_source_sha256=np.array(src_sha))\n').encode()
epm = show("nd-unfolding/eavail_pion_mass.py", PATCHER)
dump_key = re.search(rb'^DUMP_KEY = "([^"]+)"', epm, re.M)
check("which writes the source's keys, two replaced arrays and two marker keys, nothing else",
      patch.count(want) == 1 and KEY.encode() not in patch and dump_key and dump_key[1] != KEY.encode(),
      f"DUMP_KEY={dump_key[1].decode() if dump_key else None}")
first = git("log", "--reverse", "--format=%H %cI", f"-S{SOURCE}", "HEAD").decode().split("\n")[0].split()
check("the source npz's digest was committed before the key name existed",
      first[0].startswith(SOURCE_COMMIT) and
      subprocess.run(["git", "-C", ROOT, "merge-base", "--is-ancestor", first[0], KEY_COMMIT + "^"]).returncode == 0 and
      subprocess.run(["git", "-C", ROOT, "grep", "-q", KEY, KEY_COMMIT + "^", "--", "nd-unfolding", "2d-unfolding"]).returncode == 1,
      f"{first[1]} vs {git('log', '-1', '--format=%cI', KEY_COMMIT).decode().strip()}")
check("the code r1 ran does not contain the key name", all(KEY.encode() not in show(re.sub(r"^.*/producer-[0-9a-f]{40}/", "", p), ABDC)
                                                           for p in main["code"]))

print("\n(3) the executed code = abdc88c5, file by file")
for p, d in sorted(main["code"].items()):
    rel = p.split(f"/producer-{ABDC}/")[1]
    check(rel, sha(show(rel, ABDC)) == d, d[:8])
check("the repeat executed the same set", {p: d for p, d in rep["code"].items()} == main["code"], f"{len(main['code'])} files")

print("\n(4) the products")
marker = json.loads(done)
check("the done marker lists exactly these, PASS", marker["products"] == WANT and marker["verdict"] == "PASS")
check("SHA256SUMS is the marker's and lists the same", sha(sums) == marker["sha256sums_sha256"] and
      dict(reversed(ln.split("  ")) for ln in sums.decode().splitlines()) == WANT)
man = dict((ln.split("\t")[2], ln.split("\t")[0]) for ln in raw.decode().split("== MANIFEST")[1].splitlines() if ln.count("\t") == 2)
check("the fetch re-hashed each file on disk to the same digest", all(man.get(f"main/r1/{r}") == d for r, d in WANT.items()))
for r, d in WANT.items():
    print(f"     {d}  main/r1/{r}")
c = json.loads(block(raw, "repeat/c-repeat.json"))["attempts"]["r1"]
check("C-REPEAT: column and union bit for bit on two nodes", c["pass"] is True and len(set(c["nodes"])) == 2 and
      c["bitwise"] == {r: [WANT[r]] * 2 for r in WANT if "ensemble-" in r}, " ".join(c["nodes"]))
for which, run in (("main", main), ("repeat", rep)):
    check(f"{which}: verdict PASS, every control true, definition 139, class central", run["verdict"] == "PASS" and
          all(v["pass"] is True for v in run["controls"].values()) and run["definition"] == "139" and
          run["data_classes"] == ["central (CV) result"], f"{len(run['controls'])} controls")
ref = [ln.split("\t") for ln in show(f"{E}/refree-leg-20261210/rosters/anchor-139.tsv").decode().splitlines() if ln.startswith("central")]
check("C-BIND's reference is U-A's central", len(ref) == 1 and main["reference_sha256"] in ref[0], main["reference_sha256"][:8])

print(f"\nRESULT {'FAIL' if bad else 'PASS'} ({bad} failed)")
sys.exit(1 if bad else 0)
