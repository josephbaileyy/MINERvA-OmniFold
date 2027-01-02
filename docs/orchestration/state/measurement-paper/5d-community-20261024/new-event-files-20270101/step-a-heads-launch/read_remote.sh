#!/bin/bash
# Step A, before a third job (step-a-heads): the headers of our 1,835 OLD event files, and one line of the second job's log. Read-only, sent on stdin as `bash -s read`.
# It prints which columns that the table code or the slim copy asks for are missing or have another type: one line for each kind of header, with the number of files and one example.
# Names and types only. No event is opened, no number of rows is printed, only whether a tree has rows. Every event file is opened with O_NOATIME and never without it.
# The new files' headers were read from home on 2 January 2027, from MINERvA's public store. Nothing is written or changed here.
# Exit 0: every file read. 3: at least one file not readable. 2: nothing read.
P=/pscratch/sd/j/josephrb
PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python3
[ "$#" -eq 1 ] && [ "$1" = read ] || { echo "STOP usage: read"; exit 2; }
W=$P/stepa-t2; PKG=$W-code/docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/step-a; LOG=$W/evlogs/old-1L.log
[ -d "$PKG" ] && [ -x "$PY" ] || { echo "STOP the package or python isn't there"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
echo "== THE LOG'S LINE"
if [ -f "$LOG" ] && [ ! -L "$LOG" ]; then grep -aoE "Can't find (branch|leaf) [A-Za-z_][A-Za-z0-9_]{0,80}(\. Bailing)?$" "$LOG" | sort -u | head -n 5; else echo "no log"; fi
env -u PYTHONPATH -u PYTHONHOME -u LD_LIBRARY_PATH OPENBLAS_NUM_THREADS=1 "$PY" -I -B - "$PKG" 2>/dev/null <<'EOP'
import collections, hashlib, io, json, os, re, sys
from multiprocessing import get_context
PKG = sys.argv[1]
SUMS = {'files.tsv': '8e21653e2f4a274263010e5aaba838419ed9d7521de28b8d58dca5439237366f', 'columns.json': '4ef6ca31669a31d802c1a43b1b97c57cf7d3245718c255f4dc6cfb12a28a40f1', 'StepATables.h': 'c29fd457a49ba87cdbb04158dba5e49f626d566116bfa9d88001eac8e8e9de8e'}
NEW = {'data': 'c9b238a0f57af472e2d8d003c7f61a1d285ae888bb479d85a70fafb9b981e59e', 'mc': 'acbbf2e6503e254756df2bfa7bb42cc878ee44da58caaafa7edc772372bae844'}                     # sum of the names and types in all 86 new files, read from home
AT_ONCE = 6
EVENTS = {"data": {"MasterAnaDev", "Meta"}, "mc": {"MasterAnaDev", "Truth", "Meta"}}


def asked(columns, header):
    """What the programs ask for: step P's list, measured from the event program itself, and the names in StepATables.h's own calls."""
    want = {s: {t: ("all" if c == "all" else set(c)) for t, c in d.items()} for s, d in json.load(columns).items() if s in EVENTS}
    for s, d in want.items():
        if set(d) != EVENTS[s]:
            raise SystemExit(f"{s}: the list has the trees {sorted(d)}")
    text = re.sub(r"//[^\n]*", "", header.read())
    own = set(re.findall(r'Get(?:Int|Double|VecDouble|VecElemInt|VecInt)\("(\w+)"', text))
    mc, data = {c for c in own if c.startswith("mc_")}, {c for c in own if c.startswith("ev_")}
    if len(own) < 10 or len(mc) != 3 or len(data) != 3:
        raise SystemExit(f"the table code's own columns: {sorted(own)}")
    want["mc"]["MasterAnaDev"] |= own - data
    want["mc"]["Truth"] |= mc
    want["data"]["MasterAnaDev"] |= own - mc
    for d in want.values():
        d["Meta"] = {"POT_Used"}
    return want


def describe(leaves):
    return "; ".join(f"{c} {t}" for c, t in leaves)


def with_uproot(path, want):
    import uproot
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME)          # refused if the file isn't ours; then nothing is read
    with os.fdopen(fd, "rb") as raw, uproot.open(raw) as f:
        have = {k.split(";")[0] for k, c in f.classnames(recursive=False).items() if c == "TTree"}
        out = {}
        for t in want:
            if t in have:
                tree = f[t]
                top = {b.name: b for b in tree.branches}
                out[t] = (tree.num_entries > 0, {c: describe((x.classname, x.member("fTitle")) for x in top[c].member("fLeaves")) for c in want[t] if c in top})
        return out


def pinned(name):
    with open(os.path.join(PKG, name), "rb") as f:
        raw = f.read()
    if hashlib.sha256(raw).hexdigest() != SUMS[name]:
        print("STOP %s has another sum" % name)
        raise SystemExit(2)
    return raw.decode()


def one(job):
    name, sample, path, want = job
    try:
        got = with_uproot(path, want)
    except Exception as e:
        return name, sample, None, type(e).__name__
    trees = tuple((t, "no tree" if t not in got else "rows" if got[t][0] else "no rows") for t in sorted(want))
    return name, sample, trees, {"%s/%s" % (t, c): got[t][1].get(c, "missing") if t in got else "missing" for t in want for c in want[t]}


def kinds(rows, sample):
    good = [r for r in rows if r[1] == sample and r[2] is not None]
    if not good:
        print("== %s: no file" % sample)
        return
    usual = {c: collections.Counter(r[3][c] for r in good).most_common(1)[0][0] for c in sorted(good[0][3])}
    found = {}
    for r in good:
        found.setdefault((r[2], tuple((c, r[3][c]) for c in usual if r[3][c] != usual[c])), []).append(r[0])
    print("== %s: %d files, %d columns asked for, %d kinds of header" % (sample, len(good), len(usual), len(found)))
    same = hashlib.sha256(json.dumps(usual, sort_keys=True).encode()).hexdigest() == NEW[sample]
    print("   usual names and types the same as in the new files: %s" % ("yes" if same else "no; all of them:"))
    if not same:
        for c in usual:
            print("     %s: %s" % (c, usual[c]))
    print("   missing in the usual header: %s" % ([c for c in usual if usual[c] == "missing"] or "none"))
    for (trees, other), names in sorted(found.items(), key=lambda x: (-len(x[1]), x[1][0])):
        print("KIND %d files, e.g. %s: %s; %d columns are not the usual ones" % (len(names), names[0], ", ".join("%s %s" % t for t in trees), len(other)))
        for c, v in other[:60]:
            print("     %s: %s, usual: %s" % (c, v, usual[c]))
        if len(other) > 60:
            print("     and %d more" % (len(other) - 60))


want = asked(io.StringIO(pinned("columns.json")), io.StringIO(pinned("StepATables.h")))
jobs = [(r[0], r[2], r[6], want[r[2]]) for r in (x.split("\t") for x in pinned("files.tsv").splitlines()) if r[1] == "old"]
import uproot                                           # before the children start, so each one has it
with get_context("fork").Pool(AT_ONCE) as pool:
    rows = pool.map(one, jobs, chunksize=8)
for s in ("data", "mc"):
    kinds(rows, s)
bad = [r for r in rows if r[2] is None]
print("== NOT READABLE: %d" % len(bad))
for r in bad[:20]:
    print("   %s: %s" % (r[0], r[3]))
print("== END, %d files asked for" % len(jobs))
sys.exit(3 if bad or not jobs else 0)
EOP
RC=$?
[ "$RC" = 0 ] || [ "$RC" = 2 ] || [ "$RC" = 3 ] || { echo "STOP the program ended with $RC"; RC=2; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
