"""The local re-check of fetched removal runs (no NERSC).

Each run's OUT (its removal.log, summary.json and SHA256SUMS, extracted from the fetched tar) is checked against the
committed config and list:

  - SHA256SUMS lists exactly removal.log and summary.json, at their digests;
  - every listed key of every configured item has exactly one decision line in the run: UNLINK, ABSENT, KEEP or
    NOTREACHED for a file or link; RMDIR, ABSENT, KEEPDIR or NOTREACHED for a directory. UNLISTED lines name only
    keys that are not listed; each item has exactly one closing line (ROOT or STOP);
  - summary.json's counts equal the log's, and its result is what the log implies.

Over all the runs given (in the order they ran), every key is removed (UNLINK or RMDIR) at most once, a key removed in
one run is ABSENT in every later one, and an item is COMPLETE when every key was removed once and its root was removed
(ROOT RMDIR, or ROOT ABSENT in a later run). It prints each item's tally and every KEEP, KEEPDIR and UNLISTED line, for
the report to the director.

usage: python3 -I -B ibucovf_remove_check.py CONFIG LIST OUT [OUT ...]
Exit 0 when every item is COMPLETE over the runs; 8 when the runs are consistent and some item is not; 7 otherwise.
"""
import hashlib
import json
import sys
from pathlib import Path

FILE_ACTS = {"UNLINK", "ABSENT", "KEEP", "NOTREACHED"}
DIR_ACTS = {"RMDIR", "ABSENT", "KEEPDIR", "NOTREACHED"}
COUNTED = ("UNLINK", "ABSENT", "KEEP", "RMDIR", "KEEPDIR", "UNLISTED", "NOTREACHED")


class Bad(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load(cfg_path: Path, list_path: Path):
    cfg = json.loads(cfg_path.read_bytes())
    lb = list_path.read_bytes()
    if sha(lb) != cfg["list_sha256"]:
        raise Bad("the list's sha256 is not the config's list_sha256")
    lst = {it["name"]: {} for it in cfg["items"]}
    for ln in lb.decode("utf-8", "surrogateescape").split("\n")[:-1]:
        item, kind, rel = ln.split("\t")[:3]
        lst[item][rel] = kind
    return cfg, lst


def check_run(out: Path, cfg, lst):
    """{item: {"acts": {rel: action}, "root": str, "closing": str, "counts": {...}}} for one run."""
    names = sorted(p.name for p in out.iterdir())
    if names != ["SHA256SUMS", "removal.log", "summary.json"]:
        raise Bad(f"{out}: files {names}")
    sums = {}
    for ln in (out / "SHA256SUMS").read_text().splitlines():
        sums[ln[66:]] = ln[:64]
    for n in ("removal.log", "summary.json"):
        if sums.get(n) != sha((out / n).read_bytes()):
            raise Bad(f"{out}: {n} does not match SHA256SUMS")
    if set(sums) != {"removal.log", "summary.json"}:
        raise Bad(f"{out}: SHA256SUMS lists {sorted(sums)}")
    runs = {n: {"acts": {}, "notes": [], "closing": None, "root": None, "unlisted": set(),
                "counts": {k: 0 for k in COUNTED}} for n in lst}
    text = (out / "removal.log").read_bytes().decode("utf-8", "surrogateescape")
    if text and not text.endswith("\n"):
        raise Bad(f"{out}: removal.log does not end with a newline (a truncated log)")
    for ln in text.split("\n")[:-1] if text else []:
        f = ln.split("\t")
        if len(f) != 5 or f[1] not in runs:
            raise Bad(f"{out}: a bad log line {ln[:160]!r}")
        act, item, kind, rel, detail = f
        r = runs[item]
        if r["closing"] is not None:
            raise Bad(f"{out}: {item} has a line after its closing line: {ln[:160]!r}")
        if act in ("ROOT", "STOP"):
            if rel != ".":
                raise Bad(f"{out}: a bad {act} line {ln[:160]!r}")
            r["closing"], r["root"] = act, detail
            continue
        if act == "UNLISTED":
            if rel in lst[item]:
                raise Bad(f"{out}: {item}: UNLISTED names the listed key {rel!r}")
            if rel in r["unlisted"]:
                raise Bad(f"{out}: {item}: UNLISTED names {rel!r} twice")
            r["unlisted"].add(rel)
            r["counts"]["UNLISTED"] += 1
            r["notes"].append(ln)
            continue
        if rel not in lst[item] or kind != lst[item][rel]:
            raise Bad(f"{out}: {item}: {rel!r} is not listed as kind {kind}")
        if act not in (DIR_ACTS if kind == "d" else FILE_ACTS):
            raise Bad(f"{out}: {item}: {act} for kind {kind} ({rel!r})")
        if rel in r["acts"]:
            raise Bad(f"{out}: {item}: {rel!r} has two decision lines")
        r["acts"][rel] = act
        r["counts"][act] += 1
        if act in ("KEEP", "KEEPDIR"):
            r["notes"].append(ln)
    summ = {s["item"]: s for s in json.loads((out / "summary.json").read_bytes())["items"]}
    if list(summ) != list(lst):
        raise Bad(f"{out}: summary.json's items are not the config's")
    for item, r in runs.items():
        # nothing kept may sit inside a directory the run removed, nor anywhere under a removed root
        kept = r["unlisted"] | {rel for rel, a in r["acts"].items() if a in ("KEEP", "KEEPDIR", "NOTREACHED")}
        for rel, a in r["acts"].items():
            if a == "RMDIR" and any(k.startswith(rel + "/") for k in kept):
                raise Bad(f"{out}: {item}: RMDIR of {rel!r}, which still holds a kept path")
        if r["closing"] == "ROOT" and r["root"] == "RMDIR" and kept:
            raise Bad(f"{out}: {item}: the root was removed while {len(kept)} paths were kept")
        # ABSENT means the run found it already gone: nothing below an ABSENT directory (or an ABSENT root) may have
        # been removed, kept or found unlisted by that run (NOTREACHED is allowed: a stop can follow the ABSENT line)
        absent_dirs = [rel for rel, a in r["acts"].items() if a == "ABSENT" and lst[item][rel] == "d"]
        for d in absent_dirs:
            below = [k for k in list(r["acts"]) + sorted(r["unlisted"]) if k.startswith(d + "/")]
            if any(k in r["unlisted"] or r["acts"].get(k) not in ("ABSENT", "NOTREACHED") for k in below):
                raise Bad(f"{out}: {item}: {d!r} is ABSENT, yet the run acted below it")
        if r["closing"] == "ROOT" and r["root"] == "ABSENT" and (
                r["unlisted"] or any(a != "ABSENT" for a in r["acts"].values())):
            raise Bad(f"{out}: {item}: the root is ABSENT, yet the run removed, kept or found something")
        missing = set(lst[item]) - set(r["acts"])
        if missing:
            raise Bad(f"{out}: {item}: {len(missing)} listed keys have no line, e.g. {sorted(missing)[:3]}")
        if r["closing"] is None:
            raise Bad(f"{out}: {item} has no closing line")
        if summ[item]["counts"] != r["counts"] or summ[item]["listed"] != len(lst[item]):
            raise Bad(f"{out}: {item}: summary.json's counts differ from the log's")
        gone = r["counts"]["UNLINK"] + r["counts"]["ABSENT"] + r["counts"]["RMDIR"]
        if r["closing"] == "STOP":
            implied = "STOPPED"
        elif r["root"] in ("RMDIR", "ABSENT") and gone == len(lst[item]):
            implied = "COMPLETE"
        else:
            implied = "INCOMPLETE"
        if summ[item]["result"] != implied:
            raise Bad(f"{out}: {item}: summary.json says {summ[item]['result']}, the log implies {implied}")
    return runs


def union(all_runs, lst):
    """{item: (complete, gone count, root gone)} over the runs in order. A key is gone when a run removed it (UNLINK or
    RMDIR, at most once over the runs) or found it ABSENT; once removed, it may only be ABSENT later. The root is gone
    when a ROOT line says RMDIR or ABSENT; once removed, a later ROOT line may only say ABSENT."""
    res = {}
    for item, keys in lst.items():
        removed, last = {}, {}
        root_gone = root_removed = False
        for i, runs in enumerate(all_runs):
            r = runs[item]
            for rel, act in r["acts"].items():
                if act in ("UNLINK", "RMDIR"):
                    if rel in removed:
                        raise Bad(f"{item}: {rel!r} removed in run {removed[rel] + 1} and again in run {i + 1}")
                    removed[rel] = i
                elif rel in removed and act != "ABSENT":
                    raise Bad(f"{item}: {rel!r} removed in run {removed[rel] + 1}, then {act} in run {i + 1}")
                last[rel] = act
            if r["closing"] == "ROOT":
                if root_removed and r["root"] != "ABSENT":
                    raise Bad(f"{item}: the root was removed, then {r['root']} in run {i + 1}")
                if r["root"] == "RMDIR":
                    root_removed = True
                root_gone = r["root"] in ("RMDIR", "ABSENT") or root_removed
        gone = sum(1 for rel in keys if last.get(rel) in ("UNLINK", "RMDIR", "ABSENT"))
        res[item] = (gone == len(keys) and root_gone, gone, root_gone)
    return res


def main(argv) -> int:
    if len(argv) < 3:
        print("REFUSED: usage: ibucovf_remove_check.py CONFIG LIST OUT [OUT ...]")
        return 2
    try:
        cfg, lst = load(Path(argv[0]), Path(argv[1]))
        all_runs = [check_run(Path(o), cfg, lst) for o in argv[2:]]
        res = union(all_runs, lst)
    except (Bad, OSError, ValueError, KeyError) as e:
        print(f"CHECK FAILED: {e}")
        return 7
    for i, runs in enumerate(all_runs):
        for item, r in runs.items():
            c = r["counts"]
            print(f"run {i + 1} {item}: " + " ".join(f"{k}={c[k]}" for k in COUNTED) + f" closing={r['closing']} {r['root']}")
            for ln in r["notes"]:
                print(f"  {ln}")
    for item, (done, n, root) in res.items():
        print(f"OVER THE RUNS {item}: {'COMPLETE' if done else 'NOT COMPLETE'} ({n} of {len(lst[item])} gone, "
              f"root {'gone' if root else 'kept'})")
    return 0 if all(v[0] for v in res.values()) else 8


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
