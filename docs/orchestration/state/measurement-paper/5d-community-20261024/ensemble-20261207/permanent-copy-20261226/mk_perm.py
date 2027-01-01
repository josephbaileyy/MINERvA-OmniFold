#!/usr/bin/env python3
"""Write the scripts and the list of one permanent copy, or check them. Everything comes from the package that copied the 62 input files
(inputs-copy-20261227, at the commit from which it ran); only the names below, the list and the target folder are new.

    python3 -B mk_perm.py --repo <a clone with main> <copy> [--check]
    python3 -B mk_perm.py --repo <a clone with main> <copy> --out <a new folder>       (the whole derived package, for a closed box and the tests)

<copy> is a key of COPIES. Its folder beside this file gets files.tsv, submit_remote.sh, fetch_remote.sh and connect_<copy>.sh.
The list takes each file's sha256 from the pins with which the file was fetched home, and its size from the receipt of that fetch; it stops if the two
disagree, or if a set doesn't have the number of files and bytes on record. pins() says where each set's pins are.
permcopy6 and permcopy7 take the sizes from a look that read no file, and go on when a source isn't the recorded file (others_edits.py); permcopy7's job has a longer time limit.
permcopy4 differs: its lists come from take_sums.py, and its job also compares weight files that are in the project space already (weights_edits.py)."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import others_edits as OE
import weights_edits as WE

HERE = Path(__file__).resolve().parent
NAME = "permanent-copy-20261226"
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
M = "910e8fef534543654987a7975a748f8fbbf3d3af"                     # the merge commit of #2920, from which the copy of the 62 files ran
RECORDS = "5ec87d212933c3481ff21914f05becfc4b30d3dc"               # the records of the copies at home are read here: two receipts are newer than M
OLD, HOME = E + "inputs-copy-20261227/", E + "copyhome-20261222/"
TAKEN = ["copy_inputs.py", "job.sh", "submit.tmpl.sh", "fetch_remote.sh", "mk_launch.py", "test_copy_inputs.py", "test_launch.py"]
EAV = "docs/orchestration/state/v2-20261130/eavail139/"
MP2 = "docs/orchestration/state/measurement-paper/phase1/mp2/"
SCRATCH = "/pscratch/sd/j/josephrb/"
EVSUMS = "publication/release/preservation/anatuple-checksums/ANATUPLE-SHA256.tsv"      # sizes and sums of all 2,307 original event files, October 2026
EVFOLDER = "minerva/minerva_large_files/"                          # the folder on scratch below which that list's paths are
LOOPSUMS = "docs/orchestration/state/ibu-chi2-20261123/evloop/results/run_record.txt"     # the event program's outputs of November, with the job's own sums
LOOPFOLDER = "ibuchi-evloop-20261123/"
LOOK = "docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt"      # sizes seen on scratch on 1 January 2027
LOOK_SHA = "3cca258dacf66b8c76023f78c9b7b925026a925223f2450bc6c2ab6101939210"
SUMS = E + NAME + "/permcopy4/sums/"                              # written by take_sums.py from the fetches, which stay closed
# copy: title, job name (enscopy_ is what every login step and cov2d's fence look for), target folder, and its sets with receipt (a folder of HOME's receipts/, or a file), files and bytes
COPIES = {"permcopy1": ("49 of version 2's oldest files", "enscopy_perm1", "permanent139-1-20261226", [
    ("period2d", "period2d-20261222T100615Z", 36, 2188824),
    ("run5a", "run5a-20261222T095516Z", 5, 1870073),
    ("dnrepeat", "dnrepeat-20261222T095825Z", 2, 112889),
    ("pool", "pool-20261222T050401Z", 6, 1596996224)]),
    # rows 2 to 5 of release-list-20261226/RELEASE-LIST.md
    "permcopy2": ("5,070 of version 2's files", "enscopy_perm2", "permanent139-2to5-20261226", [
        ("events139", "fetch-events139-20261223T044411Z", 1, 1548458731),
        ("central", "central-20261222T053427Z", 3, 1347466379),
        ("ptruth", "ptruth-20261222T090537Z", 4, 859578),
        ("closure", "closure-20261222T054338Z", 224, 288487404),
        ("order3", "order3-20261223T021125Z", 14, 18470544),
        ("ms139", "ms139-20261222T045637Z", 36, 5942216),
        ("v2members", "v2members-20261222T115224Z", 630, 234040188),
        ("v2added", "v2added-20261222T125204Z", 28, 10378189),
        ("v2b2", "v2b2-20261222T222434Z", 1280, 475485736),
        ("v2b3", "v2b3-20261222T222745Z", 1280, 475493711),
        ("v2b4", "v2b4-20261223T003138Z", 1340, 497775239),
        ("periods139r", "periods139r-20261223T002924Z", 30, 2671817),
        ("tunes139", "tunes139-20261223T040631Z", 2, 1085899),
        ("gencmp", "gencmp-20261222T050823Z", 35, 52817342),
        ("gencmpH", "gencmpH-20261222T072725Z", 42, 55692725),
        ("gencmpN", "gencmpN-20261222T081524Z", 21, 26351321),
        ("small139", "small139-20261223T070045Z", 82, 13053988),
        ("purity139", "purity139-20261223T065220Z", 16, 2469642),
        ("staged139", E + "ll5d139-launch-20261223/receipts/stage-20261223T135807Z/s.err.txt", 2, 132697)]),
    # the 14 event files that the 2D run needs
    "permcopy3": ("14 event files for the 2D run", "enscopy_perm3", "permanent139-events2d-20261226", [
        ("events2d", EAV + "inventory/run-20261201/inventory.jsonl", 14, 58095346741)]),
    # the products of version 2's new runs (#3004); their weights are in the project space already, so the job only compares those with their list
    "permcopy4": ("the products of version 2's new runs", "enscopy_perm4", "permanent139-newruns-20261227", [
        ("trial", SUMS + "trial-products.tsv", 6, 6230414),
        ("all", SUMS + "all-products.tsv", 24, 133786945)]),
    # an old study's files with the interaction type of every simulated event; the job that wrote them summed them itself
    "permcopy5": ("12 files with the interaction type of every simulated event", "enscopy_perm5", "permanent-mp2-s1-20261228", [
        ("mp2s1", MP2 + "s1_receipt.json", 12, 13702781002)]),
    # the only copy of what MINERvA's event program wrote in November: one file for each run period, and all periods together
    "permcopy6": ("13 output files of the event program", "enscopy_perm6", "permanent-evloop-nov-20270101", [
        ("evloop", LOOK, 13, 13925190843)]),
    # four of the eleven run periods whose original simulated event files have no second copy
    "permcopy7": ("54 original event files, run periods 1L, 1B, 1O and 1P", "enscopy_perm7", "permanent-mc-1L-1B-1O-1P-20270101", [
        ("mc1L", LOOK, 6, 124881209202),
        ("mc1B", LOOK, 11, 237613494509),
        ("mc1O", LOOK, 16, 331081841798),
        ("mc1P", LOOK, 21, 438315729309)])}
GOES_ON = ("permcopy6", "permcopy7")                               # a source that isn't the recorded file doesn't stop the others (others_edits.py)
LIMIT = {"permcopy7": "10:00:00"}                                  # the job's time limit, where an hour isn't enough
WEIGHTS = {"permcopy4": 360}                                       # the number of weight files that the copy's job compares
BATCHES = ("v2b2", "v2b3", "v2b4")                                 # pinned in fetch_v2batches.sh, not in files.tsv
JOBS = {"gencmp": ("out.sha256", "out/"), "gencmpH": ("out.sha256", ""), "gencmpN": ("out.sha256", ""),      # pinned by the job's own sum file: its
        "small139": ("products.sha256", ""), "purity139": ("products.sha256", "")}                           # name, and what its rows leave out of a path


def show(repo, path):
    if path.startswith(SUMS):
        return (HERE / "permcopy4/sums" / path[len(SUMS):]).read_bytes()
    if path == LOOK:                                                       # newer than RECORDS: from this checkout, by its sum
        raw = (HERE.parents[6] / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != LOOK_SHA:
            raise SystemExit("the look of 1 January isn't the one on record")
        return raw
    commit = M if path.startswith(OLD) else RECORDS
    return subprocess.run(["git", "-C", repo, "show", f"{commit}:{path}"], capture_output=True, check=True).stdout


def job_pins(repo, name, receipt, log):
    """The pins of a set that its job summed itself. The sum file isn't in the repository, but its sha256 is in the fetch's command. So it is written again
    from the receipt's lines and must have that sha256: then every line is the job's own. Its length is its size."""
    listed, cut = JOBS[name]
    command = show(repo, f"{HOME}receipts/{receipt}/remote-commands.txt").decode()
    [(folder, digest, share)] = re.findall(rf" bash -s {name} (\S+) ([0-9a-f]{{64}})(?: ([0-9a-f]{{64}}))?$", command, re.M)
    rows = [(s, p.removeprefix(folder + "/")) for s, p in re.findall(r"^OK ([0-9a-f]{64}) (?:\d+ )?(\S+)$", log, re.M)]
    last = [(share, "out/background_share.json")] if share else []         # purity139 only: pinned in the command, not in the sum file
    body = rows[1:len(rows) - len(last)]
    text = "".join(f"{s}  {p.removeprefix(cut)}\n" for s, p in body)
    if rows[0] != (digest, listed) or rows[len(rows) - len(last):] != last or hashlib.sha256(text.encode()).hexdigest() != digest:
        raise SystemExit(f"{name}: the receipt doesn't give the job's own sum file")
    return [(digest, str(len(text)), f"{folder}/{listed}")] + [(s, "-", f"{folder}/{p}") for s, p in body + last]


def pins(repo, name, receipt, log):
    """[(sha256, size or "-", path below scratch)] of a set, in the order of the record that pinned it. Never from the receipt's lines alone."""
    if receipt.startswith(SUMS):                                           # the fetch's own sizes and sums, hashed again by take_sums.py
        return [(s, n, p) for p, n, s in (x.split("\t") for x in log.splitlines()[1:])]
    if name in JOBS:
        return job_pins(repo, name, receipt, log)
    if name == "events139":                                                # one file, named and pinned in its own fetch
        text = show(repo, HOME + "fetch_events139.sh").decode()
        [path], [sha] = re.findall(rf"^F={SCRATCH}(\S+)$", text, re.M), re.findall(r"^SHA=([0-9a-f]{64})$", text, re.M)
        return [(sha, "-", path)]
    if name == "staged139":                                                # two files that the coverage test's copy step put there
        text = show(repo, E + "ll5d139-launch-20261223/stage139.sh").decode()
        [folder] = re.findall(r"^D=\$P/(\S+)$", text, re.M)
        sums = dict(re.findall(r"^(ASSEMBLY|CRESP)=([0-9a-f]{64})$", text, re.M))
        return [(sums["ASSEMBLY"], "-", f"{folder}/s1/s1_assembly.npz"), (sums["CRESP"], "-", f"{folder}/cresp.npz")]
    if name == "events2d":                                                 # the event files that these two jobs checked before they read them; b5 also
        # checked runEventLoopOmniFold_5D_ALL_zero.root, which isn't one of the 14
        steps = [x for job in ("mp1", "b5") for x in json.loads(show(repo, f"{EAV}binding3/config-p-{job}.json"))["steps"]]
        name_of = re.compile(r"/merged/runEventLoopOmniFold_5D_(MEFHC|PA|PB|PC)_\w+\.root$")
        return [(x["sha256"], "-", x["path"].removeprefix(SCRATCH)) for x in steps if "sha256" in x and name_of.search(x.get("path", ""))]
    if name == "mp2s1":                                                    # the job's own sum list, with bare names
        rows = re.findall(r"^([0-9a-f]{64})  (s1_1[A-Z]\.npz)$", show(repo, MP2 + "s1_npz_sha256.txt").decode(), re.M)
        return [(sha, "-", f"measurement-paper/phase1/mp2/s1/{n}") for sha, n in rows]
    if name == "evloop":                                                   # the job's own sums; the record has no sizes
        rows = re.findall(r"^([0-9a-f]{64})  (out/runEventLoopOmniFold_\w+\.root)$", show(repo, LOOPSUMS).decode(), re.M)
        return [(sha, "-", LOOPFOLDER + n) for sha, n in rows]
    if name.startswith("mc1"):                                             # one run period of the list of October: sum, size and path of each file
        rows = [x.split("\t") for x in show(repo, EVSUMS).decode().splitlines()[1:]]
        return [(sha, n, EVFOLDER + p) for sha, n, _, p in rows if p.startswith(f"MC/StandardMC/Playlist{name[2:]}/")]
    text = show(repo, HOME + ("fetch_v2batches.sh" if name in BATCHES else "files.tsv")).decode()
    return [tuple(r[1:]) for r in (x.split("\t") for x in text.splitlines()) if r[0] == name and len(r) == 4]


def weights(repo, copy):
    """weights.tsv: the lists of the copy's steps, one after the other."""
    parts = [show(repo, s[1].replace("-products.tsv", "-weights.tsv")).decode().splitlines(keepends=True) for s in COPIES[copy][3]]
    rows = [x for p in parts for x in p[1:]]
    if {p[0] for p in parts} != {"path\tbytes\tsha256\n"} or len({x.split("\t")[0] for x in rows}) != len(rows) or len(rows) != WEIGHTS[copy]:
        raise SystemExit(f"{len(rows)} weight files, not {WEIGHTS[copy]}, or one is named twice")
    return "".join([parts[0][0], *rows]).encode()


def lines(name, log, mine):
    """The receipt in one form for all sets: OK <sha256> [<bytes>] <path below scratch>, and SIZE <bytes> <path below scratch>."""
    if name == "events139":                                                # SIZE <bytes> and OK <sha256>, and no path
        return re.sub(r"^((?:SIZE|OK) \S+)$", rf"\1 {mine[0][2]}", log, flags=re.M)
    if name in ("small139", "purity139"):                                  # paths below the job's folder, and no size of the sum file
        return re.sub(r"^((?:SIZE|OK) \S+) ", rf"\1 {mine[0][2].split('/')[0]}/", log + f"SIZE {mine[0][1]} {JOBS[name][0]}\n", flags=re.M)
    if name == "staged139":                                                # full paths; the step also read two files of another set
        return re.sub(rf"^ok (\S+ \d+) {SCRATCH}({mine[0][2].split('/')[0]}/)", r"OK \1 \2", log, flags=re.M)
    if name == "events2d":                                                 # one JSON object for each folder, with every file's sha256 and size
        found = {f"{x['path']}/{n}".removeprefix(SCRATCH): e for x in map(json.loads, log.splitlines()) for n, e in (x.get("entries") or {}).items()}
        return "".join(f"OK {found[p]['sha256']} {found[p]['stat']['size']} {p}\n" for _, _, p in mine if p in found)
    if name == "mp2s1":                                                    # the job's receipt: one entry for each run period, with the file's path, size and sha256
        found = json.loads(log)["playlists"].values()
        return "".join(f"OK {x['sha256']} {x['bytes']} {x['file'].removeprefix(SCRATCH)}\n" for x in found)
    if name == "evloop" or name.startswith("mc1"):                          # a look that opened nothing: sizes, and no sums. So the sum in the line is the pinned
        found = {p: n for n, p in re.findall(r"^FILE\t(\d+)\t[^\t]*\t[^\t]*\t(\S+)\tOK$", log, re.M)}
        return "".join(f"OK {s} {found[p]} {p}\n" for s, _, p in mine if p in found)          # one; the job compares it with what it reads
    return log


def table(repo, copy):
    """files.tsv, in the sets' order and in each set in the order of its pins."""
    rows = ["order\tgroup\tpath\tbytes\tsha256\trecord"]
    for name, receipt, files, size in COPIES[copy][3]:
        record = receipt if "/" in receipt else f"{HOME}receipts/{receipt}/s.err.txt"
        log = show(repo, record).decode()
        mine = pins(repo, name, receipt, log)
        log = "".join(f"OK {s} {n} {p}\n" for s, n, p in mine) if record.startswith(SUMS) else lines(name, log, mine)
        sizes = {p: int(n) for n, p in re.findall(r"^(?:SIZE|OK [0-9a-f]{64}) (\d+) (\S+)$", log, re.M)}
        sums = {p: s for s, p in re.findall(r"^OK ([0-9a-f]{64}) (?:\d+ )?(\S+)$", log, re.M)}
        for sha, want, path in mine:
            if path not in sizes or want not in ("-", str(sizes[path])) or sums.get(path) != sha:
                raise SystemExit(f"{name}: {path}: the pinned list and the receipt disagree, or one has no value")
            rows.append(f"{len(rows)}\t{name}\t{path}\t{sizes[path]}\t{sha}\t{record}")
        if (len(mine), len(sums), sum(sizes[p] for _, _, p in mine)) != (files, files, size):
            raise SystemExit(f"{name}: {len(mine)} files, {len(sums)} in the receipt, {sum(sizes[p] for _, _, p in mine)} bytes, not {files} and {size}")
    return ("\n".join(rows) + "\n").encode()


def package(repo, copy):
    """{name: bytes} of the derived package. A name that isn't found as often as expected stops it."""
    title, job, dest, sets = COPIES[copy]
    out = {n: show(repo, OLD + n) for n in TAKEN}
    for old, new, where in (
            (b"version 2's 62 input files", title.encode(), ("job.sh", "submit.tmpl.sh", "fetch_remote.sh", "mk_launch.py")),
            (b"incopy", copy.encode(), ("submit.tmpl.sh", "fetch_remote.sh", "mk_launch.py", "test_launch.py")),
            (b"enscopy_inputs", job.encode(), ("submit.tmpl.sh", "test_launch.py")),
            (b"inputs139-20261227", dest.encode(), ("job.sh", "test_launch.py")),
            (b"inputs-copy-20261227", NAME.encode(), ("mk_launch.py",)),
            (b"self.assertEqual(len(rows), 62)", b"self.assertEqual(len(rows), %d)" % sum(s[2] for s in sets), ("test_launch.py",)),
            (b"import mk_files as MF  # noqa: E402\n", b"", ("test_launch.py",)),
            (b"        self.assertEqual((PKG / \"files.tsv\").read_bytes(), MF.table(REPO))\n", b"", ("test_launch.py",))):
        found = tuple(n for n in TAKEN if old in out[n])
        if found != tuple(n for n in TAKEN if n in where):
            raise SystemExit(f"{old!r} is in {found}, not in {where}")
        for n in where:
            out[n] = out[n].replace(old, new)
    if copy in GOES_ON:
        OE.apply(out)
    if copy in LIMIT:
        for n, old in (("submit.tmpl.sh", b"; TL=01:00:00\n"), ("test_launch.py", b"01:00:00")):
            if out[n].count(old) != (1 if n == "submit.tmpl.sh" else 3):
                raise SystemExit(f"{old!r} is {out[n].count(old)} times in {n}")
            out[n] = out[n].replace(old, old.replace(b"01:00:00", LIMIT[copy].encode()))
    out["files.tsv"] = table(repo, copy)
    if copy in WEIGHTS:
        out["check_weights.py"], out["weights.tsv"] = (HERE / "check_weights.py").read_bytes(), weights(repo, copy)
        WE.apply(out)
    mk = {"__name__": "mk_launch", "__file__": str(HERE / copy / "mk_launch.py")}
    exec(compile(out["mk_launch.py"], "mk_launch.py", "exec"), mk)

    class Here:                                            # mk_launch reads its template and the fetch from beside itself
        def __truediv__(self, name):
            return type("File", (), {"read_bytes": lambda _: out[name], "read_text": lambda _: out[name].decode()})()
    mk["HERE"] = Here()
    out["submit_remote.sh"] = mk["submit"]({n: out[n] for n in mk["SENT"]})
    out[f"connect_{copy}.sh"] = mk["connect"](repo, out["submit_remote.sh"])
    return out


def main(argv):
    if not (len(argv) >= 3 and argv[0] == "--repo" and argv[2] in COPIES and (argv[3:] in ([], ["--check"]) or (len(argv) == 5 and argv[3] == "--out"))):
        raise SystemExit("usage: mk_perm.py --repo <clone> <copy> [--check | --out <new folder>]")
    repo, copy = argv[1], argv[2]
    out, folder, rc = package(repo, copy), HERE / copy, 0
    names = ["files.tsv", *["weights.tsv"][:copy in WEIGHTS], "submit_remote.sh", "fetch_remote.sh", f"connect_{copy}.sh"]
    if argv[3:4] == ["--out"]:
        folder, names = Path(argv[4]), sorted(out)
    if argv[3:] != ["--check"]:
        folder.mkdir(exist_ok=copy in WEIGHTS and argv[3:4] != ["--out"])                        # permcopy4's folder has its sums already
    for n in names:
        p = folder / n
        if argv[3:] == ["--check"]:
            same = p.is_file() and p.read_bytes() == out[n]
            rc |= not same
            print("OK" if same else "DIFFERS", n, hashlib.sha256(out[n]).hexdigest())
        else:
            p.write_bytes(out[n])
            p.chmod(0o755 if n in ("submit_remote.sh", f"connect_{copy}.sh") else 0o644)
            print("wrote", p, hashlib.sha256(out[n]).hexdigest())
    return int(rc)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
