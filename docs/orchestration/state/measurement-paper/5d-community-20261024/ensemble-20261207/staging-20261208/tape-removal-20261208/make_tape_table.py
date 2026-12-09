"""The tape-removal table: the exact names in $S/.tape and the record each tar is checked against before it is unlinked.

usage: python3 -I make_tape_table.py --repo <checkout> [--d-out <commit>:<path of connect D's committed d.out>] [--check]

Every value is read by `git show` from committed records at RECORDS (the merge of #1869), or from connect D's
committed OUT. No value is typed:
- the four tars connect B fetched (key, HPSS path and size): staging-20261208/tables/stage-tables.json "tars";
- each one's second name, hsi's target <tar>.part.<host>.<pid>: B's run record run-20261208T094415Z/b.out, its four
  hsi-get steps. fetch_tar links the part to the tar name and never unlinks the part (stage_tape_login.py, at the
  os.link line). The module docstring there says otherwise and is stale (see README);
- the stage-5 tar connect D fetches (path, size, sha256): flux-addendum-20261208/tables/flux-table.json; its part
  name comes from D's d.out (--d-out). Until D's OUT is committed, that part is null, and the removal script
  refuses to run (rc 9);
- the digests the bytes are checked against:
  - cov2d-protected-20261206.tar: sha256, protected-hpss-20261206T171351Z/hpss-stdout.txt line 3 ("tar bytes: N; tar sha256 H");
  - cov2d-protected-stream-20261206.tar: sha256, protected-stream-20261206T181015Z/hpss-stdout.txt ("stream: ... bytes,
    sha256 H", and its read-back line EQUAL);
  - shared_inputs.tar and f0b.tar (htar-made; no sha256 was recorded): md5, HPSS hashcreate logs of the retention run;
  - the stage-5 tar: sha256, flux-table.json (from cov2d's stage-5 record at 8079aee5).
--check regenerates the table and compares it with tables/tape-table.json (exit 1 on a difference)."""
import argparse, json, os, re, subprocess, sys

RECORDS = "75cd07c3a2394060338b1e9f77283ff93105b1cf"
S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
ST = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/"
AUDIT = "docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/"
RET = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/"
SRC = {
    "stage_tables": ST + "tables/stage-tables.json",
    "b_out": ST + "run-20261208T094415Z/b.out",
    "flux_table": ST + "flux-addendum-20261208/tables/flux-table.json",
    "b_sha": AUDIT + "protected-hpss-20261206T171351Z/hpss-stdout.txt",
    "bprime_sha": AUDIT + "protected-stream-20261206T181015Z/hpss-stdout.txt",
    "shared_md5": RET + "hashcreate-shared_inputs.log.txt",
    "f0b_md5": RET + "hashcreate-f0b.log.txt",
}
HERE = os.path.dirname(os.path.abspath(__file__))
OUTF = os.path.join(HERE, "tables", "tape-table.json")


def fail(msg):
    sys.exit("make_tape_table: " + msg)


def show(repo, rev, path):
    r = subprocess.run(["git", "-C", repo, "show", "%s:%s" % (rev, path)], capture_output=True)
    if r.returncode != 0:
        fail("git show %s:%s: %s" % (rev, path, r.stderr.decode().strip()))
    return r.stdout.decode()


def hsi_gets(text, tag):
    """the hsi-get steps of a stage script's stdout: {tar key: (hpss, part path)}; refuses a resumed run (a tape-reuse
    step has no hsi target to name) and a run that did not end DONE"""
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines or not lines[-1].startswith(tag + " DONE "):
        fail("the record does not end '%s DONE': %r" % (tag, lines[-1][:80] if lines else ""))
    out = {}
    for l in lines:
        if not l.startswith("{"):
            continue
        d = json.loads(l)
        if d.get("step") == "tape-reuse":
            fail("%s reused a tar (no hsi target recorded): %s" % (tag, d.get("tar")))
        if d.get("step") != "hsi-get":
            continue
        if d.get("rc") != 0 or d["tar"] in out:
            fail("hsi-get %s rc %s (or twice)" % (d.get("tar"), d.get("rc")))
        m = [re.fullmatch(r"get  '([^']+)' : '([^']+)' \(.*\)", t) for t in d.get("tail", [])]
        m = [x for x in m if x]
        if len(m) != 1 or m[0].group(2) != d["hpss"]:
            fail("hsi-get %s: its target line is not exactly one 'get <part> : <hpss>'" % d["tar"])
        out[d["tar"]] = (d["hpss"], m[0].group(1))
    return out


def build(repo, d_out):
    st = json.loads(show(repo, RECORDS, SRC["stage_tables"]))
    gets = hsi_gets(show(repo, RECORDS, SRC["b_out"]), "ENS-STAGE-B")
    if sorted(gets) != sorted(st["tars"]) or sorted(gets) != ["b", "bprime", "f0b", "shared"]:
        fail("b.out fetched %s, the staging table names %s" % (sorted(gets), sorted(st["tars"])))
    flux = json.loads(show(repo, RECORDS, SRC["flux_table"]))["tar"]

    # the digests, each from its own record
    t = show(repo, RECORDS, SRC["b_sha"]).splitlines()
    m = re.fullmatch(r"staged files: 3; tar bytes: (\d+); tar sha256 ([0-9a-f]{64})", t[2])
    if not m or not t[0].endswith(" target " + st["tars"]["b"]["hpss"]):
        fail("protected-hpss record line 1/3")
    dig = {"b": ("sha256", m.group(2), int(m.group(1)), SRC["b_sha"] + " line 3")}
    t = show(repo, RECORDS, SRC["bprime_sha"])
    m = re.findall(r"^stream: \d+ members, (\d+) bytes, sha256 ([0-9a-f]{64})$", t, re.M)
    rb = re.findall(r"^read-back: (\d+) of \1 members equal to the manifest; stream sha256 ([0-9a-f]{64}) EQUAL$", t, re.M)
    if len(m) != 1 or not rb or {x[1] for x in rb} != {m[0][1]}:     # the record prints its read-back line twice
        fail("protected-stream record: the stream line and its read-back")
    dig["bprime"] = ("sha256", m[0][1], int(m[0][0]), SRC["bprime_sha"] + " 'stream:' line (read-back EQUAL)")
    for k, src in (("shared", "shared_md5"), ("f0b", "f0b_md5")):
        h = re.findall(r"^([0-9a-f]{32}) \(md5\) (\S+)$", show(repo, RECORDS, SRC[src]), re.M)
        if len(h) != 1 or h[0][1] != st["tars"][k]["hpss"]:
            fail("%s: one md5 line for %s" % (SRC[src], st["tars"][k]["hpss"]))
        dig[k] = ("md5", h[0][0], None, SRC[src] + " (HPSS hashcreate)")

    tars = []
    for k in ("b", "bprime", "shared", "f0b"):
        hpss, part = gets[k]
        if hpss != st["tars"][k]["hpss"]:
            fail("b.out %s fetched %s, the table says %s" % (k, hpss, st["tars"][k]["hpss"]))
        algo, h, size_rec, dsrc = dig[k]
        if size_rec is not None and size_rec != st["tars"][k]["size"]:
            fail("%s: the digest record's size %d is not the staging table's %d" % (k, size_rec, st["tars"][k]["size"]))
        tars.append({"key": k, "hpss": hpss, "size": st["tars"][k]["size"], "algo": algo, "digest": h,
                     "name": os.path.basename(hpss), "part": part_name(part, hpss),
                     "source": {"size": SRC["stage_tables"] + " tars." + k, "digest": dsrc,
                                "part": SRC["b_out"] + " hsi-get " + k}})
    part, psrc = None, None
    if d_out:
        rev, path = d_out.split(":", 1)
        g = hsi_gets(show(repo, rev, path), "ENS-STAGE-D")
        if list(g) != ["stage5"] or g["stage5"][0] != flux["hpss"]:
            fail("d.out fetched %s, not exactly the stage-5 tar" % list(g))
        part, psrc = part_name(g["stage5"][1], flux["hpss"]), "%s:%s hsi-get stage5" % (rev, path)
    tars.append({"key": "stage5", "hpss": flux["hpss"], "size": flux["size"], "algo": "sha256", "digest": flux["sha256"],
                 "name": os.path.basename(flux["hpss"]), "part": part,
                 "source": {"size": SRC["flux_table"] + " tar", "digest": SRC["flux_table"] + " tar (" + flux["source"] + ")",
                            "part": psrc}})
    names = sorted([x["name"] for x in tars] + [x["part"] for x in tars if x["part"]])
    if len(set(names)) != len(names):
        fail("duplicate names")
    return {"schema": "tape-removal/1", "dir": S + "/.tape", "records_at": RECORDS, "d_out": d_out,
            "tars": tars, "names": names}


def part_name(path, hpss):
    """the basename of an hsi target in $S/.tape: <tar>.part.<host>.<pid>"""
    base = os.path.basename(hpss)
    if os.path.dirname(path) != S + "/.tape" or not re.fullmatch(re.escape(base) + r"\.part\.[A-Za-z0-9-]+\.[0-9]+",
                                                                   os.path.basename(path)):
        fail("%s is not %s/.tape/%s.part.<host>.<pid>" % (path, S, base))
    return os.path.basename(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--d-out")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = json.dumps(build(a.repo, a.d_out), indent=1, sort_keys=True) + "\n"
    if a.check:
        if open(OUTF).read() != text:
            fail("tables/tape-table.json is not what the records give")
        print("tape-table.json current")
        return
    open(OUTF, "w").write(text)
    print("wrote", OUTF)


if __name__ == "__main__":
    main()
