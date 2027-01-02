#!/usr/bin/env python3
"""Write the job with GiBUU's starting shape, old and corrected, in five variables and in pT and p-parallel alone, or check what is here.

    python3 -B mk_gibuu.py --repo <a clone with main> [--check]

runs-gibuu.tsv has four rows, made from the two rows that stand for GiBUU in version 2's covariances: ../../missed-weights-20261226/runs/runs.tsv (five variables) and ../runs.tsv
(pT and p-parallel). Each comes twice: with the ratio file it used, where the cross section on record has to come out again bit for bit, and with the corrected one. Nothing else differs.
THE CORRECTED RATIO stands in one place, CORRECTED below. As long as its file isn't here, the old file stands in both places, and the package can be read and tested but not used (READY is False).
sbatch_gibuu.sh is ../sbatch_batch.sh with the changes below; the login and fetch scripts are ../mk_batch.py's for an array step, the launcher is ../mk_launch.py's."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import mk_batch as MB  # noqa: E402
import mk_launch as MK  # noqa: E402

PIN = "7f092cfcb8543dcdea5f75649dfdc5e748205971"                                     # the commit with the programs and the list of this job
CORRECTED = "87d70f44221e47617158cb75051a5e5fe6ccba6d71248a8fa955b06f330a83ec"                                   # sha256 of gibuu-corrected.json in this folder
READY = CORRECTED is not None
STEP, LIMIT, LAST, HOURS = "gibuu", "01:00:00", 600, 1
PK = MB.PK + "gibuu/"
OLD = ("/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/gibuu.json", "99b3c379485d8034bfacefc83529abbe7772925f58c3e7728b43b7ae11ff860a")
NEW = ("@CLONE@/" + PK + "gibuu-corrected.json", CORRECTED) if READY else OLD
RUN = "ms139_gibuu"                                # its name in both lists
SOURCES = (("five_", "../../missed-weights-20261226/runs/runs.tsv", "4513e4bfc1432c0b0f22231dded0dad8aedd7b4e34637d8d7fbde3af8425b58d"),      # new name, list, cross section on record
           ("", "../runs.tsv", "b40a4effdfac054123a71b7619d3a8c17d3b798990b017d6b62b1b048bf51eaf"))
# as in mk_batch.STEPS; nothing has to run before this job, so the last two are cut out again below
MB.STEPS[STEP] = ("and in five variables: GiBUU's starting shape, old and corrected", "first", 1, LIMIT, LAST, HOURS, "central", 0)
FEW, ONE = "nd-unfolding/few_vars/", "nd-unfolding/one_program/"


def runs():
    """The list: for each source its own row with the cross section on record, and the same row with the corrected ratio."""
    head, out = None, []
    for name, path, xsec in SOURCES:
        lines = (HERE / path).read_text().splitlines()
        cols = lines[0].split("\t")
        row, = [dict(zip(cols, x.split("\t"), strict=True)) for x in lines[1:] if x.startswith(RUN + "\t")]
        if head not in (None, cols) or json.loads(row["known"]) not in ({"weights": False, "xsec": x} for x in (None, xsec)):
            raise SystemExit(f"{path} has other columns or another known answer")
        head = cols
        for tail, ratio, known in (("", OLD, xsec), ("_corrected", NEW, None)):
            shared = json.loads(row["shared"])
            at, = [i for i, x in enumerate(shared) if x[0] == "--ratio"]
            if tuple(shared[at][1:]) != OLD:
                raise SystemExit(f"{path}: {RUN} used another ratio file")
            shared[at] = ["--ratio", *ratio]
            out.append({**row, "run": name + RUN + tail, "first": "1", "known": json.dumps({"weights": False, "xsec": known}), "shared": json.dumps(shared)})
    return "\t".join(head) + "\n" + "".join("\t".join(r[c] for c in head) + "\n" for r in out)


# The login step compares the clone with the files that were read here: the list, the corrected ratio and the job, before the tests and once more right before sbatch.
REVIEWED = f'''reviewed() {{   # reviewed <when>
  local have
  have=$(cd "$W/{PK[:-1]}" && sha256sum runs-gibuu.tsv gibuu-corrected.json sbatch_gibuu.sh) || stop "$1: a reviewed file isn't in the clone"
  [ "$have" = "$LISTSUM  runs-gibuu.tsv
$RATIOSUM  gibuu-corrected.json
$JOBSUM  sbatch_gibuu.sh" ] || stop "$1: the list, the corrected ratio or the job isn't the reviewed one: $have"
  have=$(python3 -I -c 'import csv, json, sys
rows = csv.DictReader(open(sys.argv[1]), delimiter="\\t", quoting=csv.QUOTE_NONE)
print(*[r["run"] + "=" + "+".join(x[2] for x in json.loads(r["shared"]) if x[0] == "--ratio") for r in rows])' "$W/{PK}runs-gibuu.tsv") \\
    && [ "$have" = "{" ".join(f"{n}{RUN}=$OLDSUM {n}{RUN}_corrected=$RATIOSUM" for n, _, _ in SOURCES)}" ] || stop "$1: the four runs don't have the old and the corrected ratio in turn: $have"
}}
reviewed "after the checkout"
'''


def cut(text, start, end):
    """Removes everything from the one place of ``start`` up to the next ``end``."""
    if text.count(start) != 1:
        raise SystemExit(f"{start!r} is there {text.count(start)} times, not once")
    a = text.index(start)
    return text[:a] + text[text.index(end, a):]


def job():
    t = MB.change((HERE.parent / "sbatch_batch.sh").read_text(),
                  ("# The runs in pT and p-parallel after the central value (docs/.../unfold2d-20261226/README.md): an array job, one CPU node of m5425 per part.\n",
                   "# GiBUU's starting shape, old and corrected, in five variables and in pT and p-parallel (README.md here): four unfoldings on one CPU node of m5425.\n"
                   "# Written by mk_gibuu.py from ../sbatch_batch.sh; do not hand-edit.\n", 1),
                  ("... sbatch_batch.sh <clone>", "... sbatch_gibuu.sh <clone>", 1), (" <selection> <parts> <last start, s> <map> <its sha256>\n", " <selection> <parts> <last start, s>\n", 1),
                  ("; LAST=${7:?last start}; MAP=${8:?map}; MAPSUM=${9:?sum of the map}\n", "; LAST=${7:?last start}\n", 1),
                  (" map=$MAPSUM start=", " start=", 1),
                  ("[[ $me == fv2d_* ]] || stop \"this job is [$me], not one of fv2d_\"", f"[ \"$me\" = fv2d_{STEP} ] || stop \"this job is [$me], not fv2d_{STEP}\"", 1),
                  (f"--runs \"$D/{MB.PK}runs.tsv\" ", "--runs \"$OUT/runs.tsv\" ", 1),
                  (" --map \"$MAP\" --map-sha256 \"$MAPSUM\" ||", " ||", 1),
                  ("sha256sum \"part-$K.tsv\" \"part-$K.tar\" )", "sha256sum \"part-$K.tsv\" \"part-$K.tar\" runs.tsv )", 1))
    t = cut(t, "# In a weight-only variation, the missed events", "# A part writes log/DONE-<k>")
    t = cut(t, 'if [ "$SEL" = first ]; then\n', 'python3 -I -B "$D/nd-unfolding/few_vars/fv_batch.py"')
    return MB.change(t, ('python3 -I -B "$D/nd-unfolding/few_vars/fv_batch.py"',
                         "# The corrected ratio lies in the clone: here the list gets the clone's path. Every file is still compared with its sha256 in the list.\n"
                         f'( set -C; sed "s,@CLONE@,$D," "$D/{PK}runs-gibuu.tsv" > "$OUT/runs.tsv" ) || stop "the list"\n'
                         'python3 -I -B "$D/nd-unfolding/few_vars/fv_batch.py"', 1))


def sums(made):
    """Lines for the login step: what was read here. Without a corrected ratio, or with the old one in its place, it stops before it looks at anything."""
    h = {k: hashlib.sha256(made[k].encode()).hexdigest() for k in ("runs-gibuu.tsv", "sbatch_gibuu.sh")}
    return (f"OLDSUM={OLD[1]}\nRATIOSUM={CORRECTED or 'NONE'}\nLISTSUM={h['runs-gibuu.tsv']}\nJOBSUM={h['sbatch_gibuu.sh']}\n",
            '[[ $RATIOSUM =~ ^[0-9a-f]{64}$ ]] && [ "$RATIOSUM" != "$OLDSUM" ] || stop "the corrected ratio isn\'t in the package yet: [$RATIOSUM]"\n')


def scripts():
    s, made = MB.scripts(STEP), {"runs-gibuu.tsv": runs(), "sbatch_gibuu.sh": job()}
    named, first = sums(made)
    ratio = f"{PK}gibuu-corrected.json\n" if READY else ""
    submit = MB.change(s["submit_remote.sh"],
                       ("Written by mk_batch.py.", "Written by mk_gibuu.py.", 1),
                       (f"C={MB.PIN} ", f"C={PIN} ", 1),
                       (f"{MB.PK}runs.tsv\n{MB.PK}sbatch_batch.sh\n", f"{PK}runs-gibuu.tsv\n{ratio}{PK}sbatch_gibuu.sh\n", 1),
                       (f"{ONE}check_paired_events.py\n", f"{ONE}check_paired_events.py\n{ONE}part_replica.py\n", 1),
                       ('data_b-_j-.w.npz"\n', f'data_b-_j-.w.npz {OLD[0].replace("/pscratch/sd/j/josephrb", "$P")}"\n', 1),
                       (f'{MB.PK}sbatch_batch.sh" "$W" "$C" "$OUT" "$STORE" first 1 {LAST} "$MAP" "$MAPSUM")', f'{PK}sbatch_gibuu.sh" "$W" "$C" "$OUT" "$STORE" first 1 {LAST})', 1),
                       ('[ -d "$CFS" ] || mkdir "$CFS" || stop "could not make $CFS"\n', '', 1),
                       ('mkdir "$PW" "$PW/logs"', '[ -d "$CFS" ] && [ ! -e "$STORE" ] || stop "no $CFS, or $STORE is there already"\nmkdir "$PW" "$PW/logs"', 1),
                       ('mkdir "$PW" "$PW/logs" "$PW/tmp" "$OUT" "$OUT/log" || stop "could not make $PW"\n',
                        'mkdir "$PW" || stop "could not make $PW: nothing was written into it"\nmkdir "$PW/logs" "$PW/tmp" "$OUT" "$OUT/log" || stop "could not make the folders in $PW"\n', 1),
                       ("umask 077\n", named + "umask 077\n", 1),
                       ("trap 'stop signal' TERM INT HUP PIPE\n", "trap 'stop signal' TERM INT HUP PIPE\n" + first, 1),
                       ('clean "after the tests"\n', 'clean "after the tests"\nreviewed "after the tests"\n', 1),
                       ('clean "after the checkout"\n', 'clean "after the checkout"\n' + REVIEWED, 1))
    submit = cut(submit, "\nMCFS=", "\nMAX_KIB=")
    submit = cut(submit, "before=$(compgen", "fenced\nsa=$(sacct")
    for w in ("$MAP", "MCFS"):
        if w in submit:
            raise SystemExit(f"{w} is still in the login script")
    return {**made, "submit_remote.sh": submit, "fetch_remote.sh": s["fetch_remote.sh"]}


def files(repo):
    if READY and hashlib.sha256((HERE / "gibuu-corrected.json").read_bytes()).hexdigest() != CORRECTED:
        raise SystemExit("gibuu-corrected.json isn't the file that CORRECTED names")
    out = {k: v.encode() for k, v in scripts().items()}
    if PIN != "0" * 40:
        here = {"runs-gibuu.tsv": out["runs-gibuu.tsv"], "sbatch_gibuu.sh": out["sbatch_gibuu.sh"], **({"gibuu-corrected.json": (HERE / "gibuu-corrected.json").read_bytes()} if READY else {})}
        for name, body in here.items():            # the commit that runs has the files that were read here
            got = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{PIN}:{PK}{name}"], capture_output=True)
            if got.returncode or got.stdout != body:
                raise SystemExit(f"{name} at the pinned commit isn't the one here")
        con = MK.launcher(STEP, MK.small139(repo, PIN), out["submit_remote.sh"], out["fetch_remote.sh"])
        out[f"connect_fv2d_{STEP}.sh"] = con
    return out


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_gibuu.py --repo <clone> [--check]")
    bad = 0
    for name, body in files(argv[1]).items():
        p = HERE / name
        if argv[2:]:
            same = p.is_file() and p.read_bytes() == body
            bad += not same
        else:
            p.write_bytes(body)
            if name.endswith(".sh"):
                p.chmod(0o755)
        print("wrote" if not argv[2:] else "OK" if same else "DIFFERS", name, hashlib.sha256(body).hexdigest())
    if PIN == "0" * 40:
        print("no launcher: the commit with the programs isn't pinned yet")
    if not READY:
        print("NOT READY: the old ratio stands in both places")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
