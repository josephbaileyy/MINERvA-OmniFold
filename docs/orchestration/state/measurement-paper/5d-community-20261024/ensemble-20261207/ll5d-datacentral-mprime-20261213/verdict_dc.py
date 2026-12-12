"""The LL5D data-central M' check's verdict, read from the committed fetch OUT (fs4-readout; README.md "Verdict").

    python3 -I -B verdict_dc.py OUT

OUT is what ``connect_dc.sh ... fetch run`` printed (fetch_dc.sh). It is parsed in order. A ``== FILE <path>
sha256=<h> bytes=<n>`` header is followed by exactly n bytes, which must hash to h; parsing resumes after them, so
text inside a file is never read as framing. A ``== TAIL <label>`` runs to the next header. ``== MANIFEST`` holds
fetch-time ``<sha256>\\t<bytes>\\t<path under PW>`` rows and ends at the footer ``end=<time> rc=<rc>``, which must
be the last line, with rc 0 and no top-level FETCH-ERROR or STOP line (a truncated OUT has no footer).

PASS needs, for main AND repeat (the data central under PW/<pass>/data-central):

* run.json: verdict PASS; ``controls["C-DELTA-VERDICT"]`` passing with (i) two equal sha256 arrays identities,
  (ii) the normalized identity equal to the committed table's RS4 identity, (iii) a sha256 raw identity equal to the
  record's ``product_identity_sha256`` and not RS4's; the normalization passing on exactly the table's five files,
  each declared at its M' sha; ``code_delta`` naming this package's table (its sha256), its files and both commits;
* ensemble_data.done and SHA256SUMS: verdict PASS; the same digests; ``run.json`` the run.json block's; the
  products exactly the unfold, column and union npz, each equal to the fetch-time MANIFEST row AND to the
  ``<sha256>  <path>`` line the pass's job log printed; the record blocks equal to their MANIFEST rows;
* the member's stdout tail: exactly one ``DELTA-VERDICT PASS record=PASS rc=0 normalized=<RS4's> raw=<the record's>``;

and pilot-c's c-repeat.json: pass, its data-central row passing, its jobs and nodes main's then repeat's (two
different jobs and nodes); main's normalized and raw identities equal to repeat's.
Exit 0 PASS, 1 FAIL, 2 refused (an unreadable or ill-framed OUT, a record missing or twice).
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLE = HERE / "tables/code-delta.json"
PW = "/pscratch/sd/j/josephrb/ensemble-ll5d-datacentral-mprime-20261213"
JOB = "ensdcm"
MODE = "cbind-code-delta-data"
NPZ = ("product/data_b-_j-.npz", "product/ensemble-columns/data_b-_j-.w.npz",
       "product/ensemble-union/data_b-_j-.union.npz")
HEAD = re.compile(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n$")
ROW = re.compile(r"^([0-9a-f]{64})\t(\d+)\t(.+)$")
HEX64 = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    pass


def parse(raw: bytes) -> dict:
    """the OUT's sections, in order (module docstring)"""
    files, tails, manifest, top, footer = {}, {}, {}, [], None
    pos, section, label = 0, "top", None
    while pos < len(raw):
        eol = raw.find(b"\n", pos)
        line = raw[pos:] if eol < 0 else raw[pos:eol + 1]
        nxt = len(raw) if eol < 0 else eol + 1
        if footer is not None:
            if line.strip():
                raise Refused(f"text after the footer: {line[:120]!r}")
            pos = nxt
            continue
        m = HEAD.match(line)
        if m and section != "manifest":
            path, n = m[1].decode(), int(m[3])
            body = raw[nxt:nxt + n]
            if len(body) != n or hashlib.sha256(body).hexdigest() != m[2].decode():
                raise Refused(f"the block of {path} is not its header's sha256 and size")
            if path in files:
                raise Refused(f"{path} is printed twice")
            files[path] = body
            pos = nxt + n
            if raw[pos:pos + 1] == b"\n":
                pos += 1
            section = "top"
            continue
        text = line.decode("utf-8", "replace").rstrip("\n")
        if text.startswith("== TAIL ") and section != "manifest":
            label = text[len("== TAIL "):]
            if label in tails:
                raise Refused(f"the tail {label} is printed twice")
            tails[label], section = [], "tail"
        elif text.startswith("== MANIFEST"):
            if manifest or section == "manifest":
                raise Refused("two manifests")
            section = "manifest"
        elif section == "manifest":
            if re.fullmatch(r"end=\S+ rc=\d+", text):
                footer = text
            elif ROW.match(text):
                h, n, rel = ROW.match(text).groups()
                if rel in manifest:
                    raise Refused(f"the manifest lists {rel} twice")
                manifest[rel] = (h, int(n))
            else:
                top.append(text)
        elif section == "tail":
            tails[label].append(text)
        else:
            top.append(text)
        pos = nxt
    if footer is None:
        raise Refused("no footer (end=... rc=...) after the manifest: the OUT is truncated or not a fetch")
    return {"files": files, "tails": tails, "manifest": manifest, "top": top, "footer": footer}


def one(files: dict, path: str) -> bytes:
    if path not in files:
        raise Refused(f"the OUT prints no block {path}")
    return files[path]


def job_log_hashes(files: dict, pw: str, job: str, pas: str) -> dict:
    """path -> sha256 from the `<sha256>  <path>` lines the pass's job log printed (sbatch_dc.sh's find)"""
    logs = [p for p in files if re.fullmatch(rf"{re.escape(pw)}/logs/{re.escape(job)}_{pas}_\d+\.out", p)]
    if len(logs) != 1:
        raise Refused(f"{len(logs)} {job}_{pas} job logs in the OUT, not 1")
    seen = {}
    for h, path in re.findall(r"^([0-9a-f]{64})  (/\S+)$", files[logs[0]].decode("utf-8", "replace"), re.M):
        if seen.setdefault(path, h) != h:
            raise Refused(f"the {pas} job log prints {path} with two sha256")
    return seen


def hexok(*values) -> bool:
    return all(isinstance(v, str) and HEX64.fullmatch(v) for v in values)


def check(out_raw: bytes, table_raw: bytes, pw: str = PW, job: str = JOB) -> tuple[bool, list]:
    table = json.loads(table_raw)
    rs4 = table["rs4"]["product_identity_sha256"]
    table_sha = hashlib.sha256(table_raw).hexdigest()
    want_norm = {Path(r["path"]).name: r["new_sha256"] for r in table["files"]}
    out = parse(out_raw)
    files, man = out["files"], out["manifest"]
    rows, ids, runs = [], {}, {}

    def row(name, ok, detail=""):
        rows.append((name, bool(ok), detail))

    bad_top = [l for l in out["top"] if l.startswith(("FETCH-ERROR", "STOP"))]
    row("fetch complete: footer rc=0, no FETCH-ERROR or STOP line", out["footer"].endswith(" rc=0") and not bad_top,
        f"{out['footer']} {bad_top[:2]}")
    for pas in ("main", "repeat"):
        base, rel0 = f"{pw}/{pas}/data-central", f"{pas}/data-central"
        run_raw, done_raw = one(files, f"{base}/run.json"), one(files, f"{base}/ensemble_data.done")
        sums_raw = one(files, f"{base}/SHA256SUMS")
        run, done = json.loads(run_raw), json.loads(done_raw)
        runs[pas] = run
        v = (run.get("controls") or {}).get("C-DELTA-VERDICT") or {}
        i, ii, iii = (v.get(k) or {} for k in ("i_arrays_identity", "ii_normalized_identity", "iii_raw_identity"))
        norm = v.get("normalization") or {}
        cd = run.get("code_delta") or {}
        row(f"{pas} run.json verdict PASS", run.get("verdict") == "PASS", str(run.get("verdict")))
        row(f"{pas} C-DELTA-VERDICT pass", v.get("pass") is True)
        row(f"{pas} (i) arrays identity equal", i.get("pass") is True and hexok(i.get("remade"))
            and i.get("remade") == i.get("reference"), f"{i.get('remade')} vs {i.get('reference')}")
        row(f"{pas} (ii) normalized identity is RS4's", ii.get("pass") is True and ii.get("remade") == rs4
            and ii.get("expected") == rs4, f"{ii.get('remade')} vs {rs4}")
        row(f"{pas} (iii) raw identity is the record's and not RS4's",
            hexok(iii.get("remade")) and iii.get("remade") == run.get("product_identity_sha256")
            and iii.get("remade") != rs4 and iii.get("differs_from_expected") is True, str(iii.get("remade")))
        nfiles = norm.get("files") or {}
        row(f"{pas} normalization pass on the table's five files at M'",
            norm.get("pass") is True and set(nfiles) == set(want_norm)
            and all(isinstance(r, dict) and r.get("pass") is True and r.get("declared") == want_norm[k]
                    for k, r in nfiles.items()))
        row(f"{pas} code_delta is this package's table at M'",
            cd.get("mode") == MODE and cd.get("table_sha256") == table_sha and cd.get("files") == table["files"]
            and cd.get("new_commit") == table["new_commit"] and cd.get("old_commit") == table["old_commit"])
        prods = done.get("products") or {}
        sums = {}
        for l in sums_raw.decode("utf-8", "replace").splitlines():
            h, _, rel = l.partition("  ")
            sums[rel] = h
        row(f"{pas} ensemble_data.done verdict PASS, run.json and SHA256SUMS are the blocks",
            done.get("verdict") == "PASS" and prods.get("run.json") == hashlib.sha256(run_raw).hexdigest()
            and done.get("sha256sums_sha256") == hashlib.sha256(sums_raw).hexdigest() and sums == prods)
        logs = job_log_hashes(files, pw, job, pas)
        npz = {rel: d for rel, d in prods.items() if rel != "run.json"}
        mism = {rel: (d, man.get(f"{rel0}/{rel}", ("-",))[0], logs.get(f"{base}/{rel}"))
                for rel, d in npz.items() if man.get(f"{rel0}/{rel}", ("-",))[0] != d or logs.get(f"{base}/{rel}") != d}
        row(f"{pas} the products are the three npz, each the MANIFEST's and the job log's digest",
            sorted(npz) == sorted(NPZ) and not mism and run.get("product_sha256") == npz.get(NPZ[0]),
            json.dumps(mism) if mism else "")
        recs = {f: b for f, b in (("run.json", run_raw), ("ensemble_data.done", done_raw), ("SHA256SUMS", sums_raw))}
        row(f"{pas} the record blocks are their MANIFEST rows",
            all(man.get(f"{rel0}/{f}") == (hashlib.sha256(b).hexdigest(), len(b)) for f, b in recs.items()))
        tail = out["tails"].get(f"{pas}/logs/data-central.out", [])
        final = [l for l in tail if l.startswith("DELTA-VERDICT ")]
        want = f"DELTA-VERDICT PASS record=PASS rc=0 normalized={rs4} raw={run.get('product_identity_sha256')}"
        row(f"{pas} the member printed one DELTA-VERDICT PASS for this record", final == [want], " | ".join(final)[:200])
        ids[pas] = (ii.get("remade"), iii.get("remade"))
    rep = json.loads(one(files, f"{pw}/repeat/c-repeat.json"))
    dc = (rep.get("attempts") or {}).get("data-central") or {}
    jobs = [str(runs[p].get("slurm_job")) for p in ("main", "repeat")]
    nodes = [runs[p].get("node") for p in ("main", "repeat")]
    row("C-REPEAT pass, its data-central row on main's then repeat's job and node",
        rep.get("pass") is True and dc.get("pass") is True and dc.get("jobs") == jobs and dc.get("nodes") == nodes
        and len(set(jobs)) == 2 and len(set(nodes)) == 2 and None not in nodes,
        f"jobs {dc.get('jobs')} vs {jobs}, nodes {dc.get('nodes')} vs {nodes}")
    row("main and repeat identities equal (normalized, raw)", ids["main"] == ids["repeat"] and hexok(*ids["main"]),
        json.dumps(ids))
    return all(ok for _, ok, _ in rows), rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    try:
        ok, rows = check(a.out.read_bytes(), TABLE.read_bytes())
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"DC-VERDICT REFUSED: {exc}")
        return 2
    for name, good, detail in rows:
        print(f"{'PASS' if good else 'FAIL'}  {name}{'  [' + detail + ']' if detail else ''}")
    print(f"DC-VERDICT {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
