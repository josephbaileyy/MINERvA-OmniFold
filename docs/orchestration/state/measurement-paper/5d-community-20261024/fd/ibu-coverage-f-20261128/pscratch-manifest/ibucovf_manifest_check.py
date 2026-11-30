"""Local re-check of a fetched manifest job's outputs (no NERSC contact).

  1. SHA256SUMS lists exactly the other files in the directory, each at its digest;
  2. for each configured item, the fetched CFS manifest's digest and counts are the committed ones, and every
     comparison is redone here from the fetched files (both sides' entries and digests, the manifest, the link list),
     by this module's own classification (it shares only the list parsers with the job), and must agree with the
     job's problems.tsv, unlisted.tsv and summary.json. The job's read, change and re-walk problems, which need the
     trees themselves, are carried over;
  3. prints each item's verdict.

This is a consistency check of the job's reported measurements, not a second measurement of the trees.

usage: python3 -I -B ibucovf_manifest_check.py CONFIG DIR      exit 0 every check agrees AND every item is ELIGIBLE,
                                                               8 every check agrees and some item is INELIGIBLE,
                                                               7 a check failed
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ibucovf_manifest_job as job  # noqa: E402  (the config loader and the two list parsers only)

CARRIED = {"READ_ERROR", "CHANGED", "WALK_CHANGED", "CFS_READ_ERROR", "CFS_CHANGED", "CFS_WALK_CHANGED",
           "MANIFEST_CHANGED"}
REDONE = {"CFS_MANIFEST_DIGEST", "CFS_MANIFEST_COUNT", "CFS_LINKS_COUNT", "MANIFEST_PATH", "MANIFEST_TWIN",
          "LINKS_TWIN", "LIST_CONFLICT", "CFS_ONLY", "HASH_DIFF",
          "CFS_MISSING", "CFS_NOT_FILE", "CFS_HASH_DIFF", "LINK_CFS_ONLY", "LINK_TARGET_DIFF", "CFS_LINK",
          "DIR_CFS_ONLY", "CFS_EXTRA", "DIR_SCRATCH_ONLY", "LINK_SCRATCH_ONLY", "OTHER_TYPE", "SCRATCH_ONLY",
          "UNLISTED_DIFF"}


def rd(d, n):
    return job.read_small(os.path.join(d, n), os.O_RDONLY | os.O_NOFOLLOW)


def check_sums(d):
    listed = {}
    for ln in rd(d, "SHA256SUMS").decode().splitlines():
        h, sep, n = ln[:64], ln[64:66], ln[66:]
        if not job.HEX.match(h) or sep != "  " or not n or n in listed:
            raise job.Refuse("SHA256SUMS line %r" % ln[:120])
        listed[n] = h
    present = set(os.listdir(d)) - {"SHA256SUMS"}
    if set(listed) != present:
        raise job.Refuse("SHA256SUMS lists %d files, the directory holds %d (%s)" % (
            len(listed), len(present), sorted(set(listed) ^ present)[:5]))
    for n, h in listed.items():
        if hashlib.sha256(rd(d, n)).hexdigest() != h:
            raise job.Refuse("%s is not at its SHA256SUMS digest" % n)
    return listed


def parse_entries(data):
    out = {}
    for ln in data.decode("utf-8", "surrogateescape").split("\n")[:-1] if data else []:
        p = ln.split("\t")
        if len(p) != 5 or p[0] not in ("f", "l", "d", "o") or p[1] in out:
            raise job.Refuse("entries line %r" % ln[:120])
        out[p[1]] = (p[0], int(p[2]), p[4])
    return out


def expected(s, c, m, lt, policy):
    """This module's own reading of one key: (set of problem kinds, unlisted-match expected)."""
    k = set()
    if m is not None and lt is not None:
        k.add("LIST_CONFLICT")
    if m is not None:
        if not s or s[0] != "f":
            k.add("CFS_ONLY")
        elif s[1] is not None and s[1] != m:
            k.add("HASH_DIFF")
        if not c:
            k.add("CFS_MISSING")
        elif c[0] != "f":
            k.add("CFS_NOT_FILE")
        elif c[1] is not None and c[1] != m:
            k.add("CFS_HASH_DIFF")
        return k, False
    if lt is not None:
        if not s or s[0] != "l":
            k.add("LINK_CFS_ONLY")
        elif s[2] != lt:
            k.add("LINK_TARGET_DIFF")
        if not c or c[0] != "l" or c[2] != lt:
            k.add("CFS_LINK")
        return k, False
    if not s:
        if c:
            k.add("DIR_CFS_ONLY" if c[0] == "d" else "CFS_EXTRA")
        return k, False
    kind = s[0]
    if kind == "d":
        if not c or c[0] != "d":
            k.add("DIR_SCRATCH_ONLY")
        return k, False
    if kind == "l":
        return {"LINK_SCRATCH_ONLY"}, False
    if kind == "o":
        return {"OTHER_TYPE"}, False
    if policy != "hash-cfs":
        return {"SCRATCH_ONLY"}, False
    if not c:
        return {"CFS_MISSING"}, False
    if c[0] != "f":
        return {"CFS_NOT_FILE"}, False
    if s[1] is None or c[1] is None:
        return set(), False
    if s[1] != c[1]:
        return {"UNLISTED_DIFF"}, False
    return set(), True


def recheck(it, d, js):
    name, pre = it["name"], it["prefix"]
    mbytes, lbytes = rd(d, name + ".cfs.manifest"), rd(d, name + ".cfs.links")
    if it["links_list"] is None and lbytes:
        raise job.Refuse("%s: a link list with no links_list configured" % name)
    man, links = job.parse_manifest(mbytes), job.parse_links(lbytes)
    mtwin, ltwin = rd(d, name + ".cfs.manifest.twin"), rd(d, name + ".cfs.links.twin")
    if (it["manifest_twin"] is None and mtwin) or (it["links_twin"] is None and ltwin):
        raise job.Refuse("%s: a twin list with no twin configured" % name)
    ents = {"s": parse_entries(rd(d, name + ".entries.tsv")), "c": parse_entries(rd(d, name + ".cfs.entries.tsv"))}
    shas = {"s": job.parse_manifest(rd(d, name + ".scratch.sha256")), "c": job.parse_manifest(rd(d, name + ".cfs.sha256"))}
    got, n_lines = {}, 0
    for ln in rd(d, name + ".problems.tsv").decode("utf-8", "surrogateescape").split("\n")[:-1]:
        p = ln.split("\t")
        if len(p) < 3 or p[0] not in CARRIED | REDONE:
            raise job.Refuse("%s: problems line %r" % (name, ln[:120]))
        got.setdefault(p[1], set()).add(p[0])
        n_lines += 1
    unl = {}
    for ln in rd(d, name + ".unlisted.tsv").decode("utf-8", "surrogateescape").split("\n")[:-1]:
        p = ln.split("\t")
        if len(p) != 3 or not job.HEX.match(p[1]) or p[1] != p[2] or p[0] in unl:
            raise job.Refuse("%s: unlisted line %r" % (name, ln[:120]))
        unl[p[0]] = p[1]

    # every walked regular file has a digest, unless the job reports a read or change problem for it on that side
    for side, tag in (("s", ""), ("c", "CFS_")):
        for key, e in ents[side].items():
            if not key.startswith(pre) or job.bad_key(key[len(pre):]):
                raise job.Refuse("%s: entry %r is not a plain path below the prefix" % (name, key[:120]))
            if e[0] == "f" and key not in shas[side] \
                    and not got.get(key, set()) & {tag + "READ_ERROR", tag + "CHANGED"}:
                raise job.Refuse("%s: %s regular file %r has no digest and no read problem" % (
                    name, "CFS" if tag else "scratch", key[:120]))
        if set(shas[side]) - {k for k, e in ents[side].items() if e[0] == "f"}:
            raise job.Refuse("%s: digests for paths that are not walked regular files" % name)

    want = {}
    if hashlib.sha256(mbytes).hexdigest() != it["manifest_sha256"]:
        want.setdefault(name, set()).add("CFS_MANIFEST_DIGEST")
    if len(man) != it["files"]:
        want.setdefault(name, set()).add("CFS_MANIFEST_COUNT")
    if len(links) != it["links"]:
        want.setdefault(name, set()).add("CFS_LINKS_COUNT")
    if it["manifest_twin"] and mtwin != mbytes:
        want.setdefault(name, set()).add("MANIFEST_TWIN")
    if it["links_twin"] and ltwin != lbytes:
        want.setdefault(name, set()).add("LINKS_TWIN")
    for key in set(man) | set(links):
        if job.bad_key(key) or not key.startswith(pre) or job.bad_key(key[len(pre):]):
            want.setdefault(key, set()).add("MANIFEST_PATH")
    unl_want = set()
    for key in set(ents["s"]) | set(ents["c"]) | set(man) | set(links):
        s = ents["s"].get(key)
        c = ents["c"].get(key)
        s = s and (s[0], shas["s"].get(key), s[2])
        c = c and (c[0], shas["c"].get(key), c[2])
        ks, ok = expected(s, c, man.get(key), links.get(key), it["unlisted"])
        if ks:
            want.setdefault(key, set()).update(ks)
        if ok:
            unl_want.add(key)
    got_redone = {k: v & REDONE for k, v in got.items() if v & REDONE}
    if got_redone != want:
        diff = sorted(set(got_redone) ^ set(want)) or sorted(k for k in want if want[k] != got_redone.get(k))
        raise job.Refuse("%s: the job's problems differ from the re-check (first keys %s)" % (name, diff[:5]))
    if set(unl) != unl_want or any(unl[k] != shas["s"].get(k) or unl[k] != shas["c"].get(k) for k in unl):
        raise job.Refuse("%s: unlisted.tsv differs from the re-check" % name)
    if (js["src_dir"], js["cfs_dir"], js["cfs_manifest_sha256"]) != (it["src_dir"], it["cfs_dir"],
                                                                       hashlib.sha256(mbytes).hexdigest()):
        raise job.Refuse("%s: summary paths or manifest digest differ from the config and the fetched manifest" % name)
    count = {k: sum(1 for e in ents["s"].values() if e[0] == k) for k in "fldo"}
    if (js["regular"], js["links"], js["dirs"], js["other"]) != (count["f"], count["l"], count["d"], count["o"]):
        raise job.Refuse("%s: summary counts differ from entries.tsv" % name)
    if js["verdict"] != ("ELIGIBLE" if not got else "INELIGIBLE") or js["unlisted_matched"] != len(unl):
        raise job.Refuse("%s: summary verdict or unlisted count differs from the files" % name)
    if js["problems"] != n_lines:
        raise job.Refuse("%s: summary problem count %d is not problems.tsv's %d lines" % (name, js["problems"], n_lines))
    return {"item": name, "verdict": js["verdict"], "first": sorted((k, sorted(v)) for k, v in got.items())[:5],
            "regular": count["f"], "links": count["l"], "other": count["o"], "unlisted": len(unl),
            "bytes": sum(e[1] for e in ents["s"].values() if e[0] == "f")}


def main(argv):
    if len(argv) != 2:
        print("REFUSED: usage: ibucovf_manifest_check.py CONFIG DIR")
        return 2
    try:
        cfg = job.load_config(argv[0])
        d = argv[1]
        check_sums(d)
        summ = json.loads(rd(d, "summary.json").decode())
        by = {s["item"]: s for s in summ["items"]}
        if [s["item"] for s in summ["items"]] != [it["name"] for it in cfg["items"]]:
            raise job.Refuse("summary items %s are not the config's" % list(by))
        verdicts = []
        for it in cfg["items"]:
            r = recheck(it, d, by[it["name"]])
            verdicts.append(r["verdict"])
            print("%s %s regular=%d links=%d other=%d unlisted_matched=%d bytes=%d (non-dir entries %d = regular + "
                  "links + other)%s" % (r["item"], r["verdict"], r["regular"], r["links"], r["other"], r["unlisted"],
                                        r["bytes"], r["regular"] + r["links"] + r["other"],
                                        "" if not r["first"] else "; first problems: %s" % r["first"]))
    except (job.Refuse, OSError, ValueError, KeyError, TypeError) as e:
        print("REFUSED: %s: %s" % (type(e).__name__, e))
        return 7
    if all(v == "ELIGIBLE" for v in verdicts):
        print("RECHECK AGREES: every item ELIGIBLE")
        return 0
    print("RECHECK AGREES: INELIGIBLE %s" % " ".join(it["name"] for it, v in zip(cfg["items"], verdicts)
                                                      if v != "ELIGIBLE"))
    return 8


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
