"""The LL5D data-central M' check's verdict, read from the committed fetch OUT (fs4-readout; README.md "Verdict").

    python3 -I -B verdict_dc.py OUT

OUT is what ``connect_dc.sh ... fetch run`` printed (fetch_dc.sh). It is parsed in order. A ``== FILE <path>
sha256=<h> bytes=<n>`` header is followed by exactly n bytes, which must hash to h; parsing resumes after them, so
text inside a file is never read as framing; a ``== TAIL <label> bytes=<n>`` likewise. ``== MANIFEST`` holds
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
* the records also equal the job log's job-time hash lines, and no other record of the data central is printed; the
  data central's directory (fetch MANIFEST) holds exactly the three records and the three npz;
* C-BIND's own pass and capture flags, and the record's reference and roster digests equal to RS4's (the table);
* one numeric job per pass, the same in the fetch's job line, the job log's name and the record; sacct's allocation
  row ``<job>_<pass>|COMPLETED|0:0``; the job log's ``run_pilot_c rc=0`` once;

and pilot-c's c-repeat.json: equal to its MANIFEST row and to the repeat job log's line; pass, its data-central row
passing with both steps PASS, the unfold product equal (meta equal minus per-run fields), the column and union
bitwise pairs equal to the members' published digests, its jobs and nodes main's then repeat's (two different
numeric jobs and non-empty nodes); main's normalized and raw identities equal to repeat's. The table read must be
the one the entrypoint pins (TABLE_SHA256).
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
HEAD = re.compile(rb"^== FILE (.+) sha256=([0-9a-f]{64}) bytes=(\d+)\n$")
TAILH = re.compile(rb"^== TAIL (.+) bytes=(\d+)\n$")
ROW = re.compile(r"^([0-9a-f]{64})\t(\d+)\t(.+)$")
MANIFEST_HEAD = "== MANIFEST (every file under PW except the deploy; a file with another name is listed, not hashed)"
FOOTER = re.compile(r"end=\S+ rc=\d+")
HEX64 = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    pass


def parse(raw: bytes, framed_tails: bool = True) -> dict:
    """the OUT's sections, in order (module docstring). Every FILE and TAIL body is consumed by its byte count, so no
    text a job or a member wrote is read as framing; any other top-level ``== `` line is refused; the manifest holds
    only rows, ``not-hashed`` rows and FETCH-ERROR lines, and its footer is the newline-terminated last line.
    ``framed_tails=False`` reads the older fetch format (an unframed ``== TAIL <label>`` running to the next header:
    RS4's fetch), for the tests only."""
    files, tails, manifest, top, footer = {}, {}, {}, [], None
    pos, section, label, seen_manifest = 0, "top", None, False
    while pos < len(raw):
        eol = raw.find(b"\n", pos)
        if eol < 0:
            raise Refused(f"the OUT's last line has no newline: {raw[pos:pos + 120]!r}")
        line, nxt = raw[pos:eol + 1], eol + 1
        if footer is not None:
            raise Refused(f"text after the footer: {line[:120]!r}")
        text = line.decode("utf-8", "replace").rstrip("\n")
        if section == "manifest":
            if FOOTER.fullmatch(text):
                footer = text
            elif ROW.match(text):
                h, n, rel = ROW.match(text).groups()
                if rel in manifest:
                    raise Refused(f"the manifest lists {rel} twice")
                manifest[rel] = (h, int(n))
            elif text.startswith(("FETCH-ERROR ", "not-hashed\t")):
                top.append(text)
            else:
                raise Refused(f"an unexpected line in the manifest: {text[:120]!r}")
            pos = nxt
            continue
        m, t = HEAD.match(line), TAILH.match(line) if framed_tails else None
        if m or t:
            path, n = (m or t)[1].decode("utf-8", "surrogateescape"), int(t[2] if t else m[3])
            body = raw[nxt:nxt + n]
            if len(body) != n or (m and hashlib.sha256(body).hexdigest() != m[2].decode()):
                raise Refused(f"the block of {path} is not its header's size{' and sha256' if m else ''}")
            store = files if m else tails
            if path in store:
                raise Refused(f"{path} is printed twice")
            store[path] = body if m else body.decode("utf-8", "replace").splitlines()
            pos = nxt + n
            if raw[pos:pos + 1] != b"\n":
                raise Refused(f"the block of {path} does not end with its newline")
            pos += 1
            section = "top"
            continue
        if text == MANIFEST_HEAD:
            if seen_manifest:
                raise Refused("two manifests")
            section, seen_manifest = "manifest", True
        elif not framed_tails and text.startswith("== TAIL "):
            label = text[len("== TAIL "):]
            if label in tails:
                raise Refused(f"the tail {label} is printed twice")
            tails[label], section = [], "tail"
        elif section == "tail":
            tails[label].append(text)
        elif text.startswith("==") and not text.startswith("== sacct "):
            raise Refused(f"an ill-formed header: {text[:120]!r}")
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


def entry_table_sha() -> str:
    """the entrypoint's own pin of the committed table (ens_data_delta.TABLE_SHA256), read as text"""
    found = re.findall(r'^TABLE_SHA256 = "([0-9a-f]{64})"$', (HERE / "ens_data_delta.py").read_text(), re.M)
    if len(found) != 1:
        raise Refused(f"ens_data_delta.py pins {len(found)} TABLE_SHA256 values, not 1")
    return found[0]


def check(out_raw: bytes, table_raw: bytes, pw: str = PW, job: str = JOB, expect_table_sha: str | None = None,
          framed_tails: bool = True) -> tuple[bool, list]:
    table = json.loads(table_raw)
    rs4 = table["rs4"]["product_identity_sha256"]
    table_sha = hashlib.sha256(table_raw).hexdigest()
    if expect_table_sha is not None and table_sha != expect_table_sha:
        raise Refused(f"the table read ({table_sha}) is not the entrypoint's pinned table {expect_table_sha}")
    want_norm = {Path(r["path"]).name: r["new_sha256"] for r in table["files"]}
    want_old = {Path(r["path"]).name: r["old_sha256"] for r in table["files"]}
    out = parse(out_raw, framed_tails=framed_tails)
    files, man = out["files"], out["manifest"]
    rows, ids, runs = [], {}, {}

    def row(name, ok, detail=""):
        rows.append((name, bool(ok), detail))

    bad_top = [l for l in out["top"] if l.startswith(("FETCH-ERROR", "STOP", "not-hashed")) or "none recorded" in l]
    row("fetch complete: footer rc=0, no FETCH-ERROR, STOP, partial-submit or not-hashed line",
        out["footer"].endswith(" rc=0") and not bad_top, f"{out['footer']} {bad_top[:2]}")
    top_jobs = {}
    for l in out["top"]:
        jm = re.fullmatch(r"(main|repeat) job (\S+)", l)
        if jm:
            top_jobs.setdefault(jm[1], []).append(jm[2])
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
        row(f"{pas} normalization pass on the table's five files, reference at the old sha, remade at M'",
            norm.get("pass") is True and set(nfiles) == set(want_norm)
            and all(norm.get(f) is True for f in ("key_sets_equal", "reference_holds_old", "all_delta_keys"))
            and all(isinstance(r, dict) and r.get("pass") is True and r.get("declared") == want_norm[k]
                    and r.get("remade") == want_norm[k] and r.get("reference") == want_old[k]
                    for k, r in nfiles.items()))
        row(f"{pas} code_delta is this package's table at M'",
            cd.get("mode") == MODE and cd.get("table_sha256") == table_sha and cd.get("files") == table["files"]
            and cd.get("new_commit") == table["new_commit"] and cd.get("old_commit") == table["old_commit"])
        prods = done.get("products") or {}
        sums, sums_ok = {}, True
        for l in sums_raw.decode("utf-8", "replace").splitlines():
            sm = re.fullmatch(r"([0-9a-f]{64})  (\S.*)", l)
            if not sm or sm[2] in sums:
                sums_ok = False
                continue
            sums[sm[2]] = sm[1]
        row(f"{pas} ensemble_data.done verdict PASS, run.json and SHA256SUMS are the blocks",
            done.get("verdict") == "PASS" and prods.get("run.json") == hashlib.sha256(run_raw).hexdigest()
            and done.get("sha256sums_sha256") == hashlib.sha256(sums_raw).hexdigest() and sums_ok and sums == prods)
        logs = job_log_hashes(files, pw, job, pas)
        npz = {rel: d for rel, d in prods.items() if rel != "run.json"}
        mism = {rel: (d, man.get(f"{rel0}/{rel}", ("-",))[0], logs.get(f"{base}/{rel}"))
                for rel, d in npz.items() if man.get(f"{rel0}/{rel}", ("-",))[0] != d or logs.get(f"{base}/{rel}") != d}
        row(f"{pas} the products are the three npz, each the MANIFEST's and the job log's digest",
            sorted(npz) == sorted(NPZ) and not mism and run.get("product_sha256") == npz.get(NPZ[0]),
            json.dumps(mism) if mism else "")
        inv = sorted(r[len(rel0) + 1:] for r in man if r.startswith(f"{rel0}/"))
        row(f"{pas} the data central's directory holds exactly the three records and the three npz (fetch MANIFEST)",
            inv == sorted(["run.json", "ensemble_data.done", "SHA256SUMS", *NPZ]), " ".join(inv)[:200])
        jid = [p.rsplit("_", 1)[1][:-4] for p in files
               if re.fullmatch(rf"{re.escape(pw)}/logs/{re.escape(job)}_{pas}_\d+\.out", p)]
        row(f"{pas} one numeric job: the fetch's job line, the job log's name and the record's slurm_job",
            top_jobs.get(pas) == jid == [str(run.get("slurm_job"))] and len(jid) == 1 and jid[0].isdigit(),
            f"{top_jobs.get(pas)} {jid} {run.get('slurm_job')}")
        recs = {f: b for f, b in (("run.json", run_raw), ("ensemble_data.done", done_raw), ("SHA256SUMS", sums_raw))}
        framed = sorted(p[len(base) + 1:] for p in files if p.startswith(f"{base}/"))
        row(f"{pas} the record blocks are their MANIFEST rows and the job log's lines, and no other record is printed",
            all(man.get(f"{rel0}/{f}") == (hashlib.sha256(b).hexdigest(), len(b))
                and logs.get(f"{base}/{f}") == hashlib.sha256(b).hexdigest() for f, b in recs.items())
            and framed == sorted(recs), " ".join(framed)[:200])
        cb = (run.get("controls") or {}).get("C-BIND") or {}
        row(f"{pas} C-BIND passed with the capture equal to the remade product, on RS4's reference and roster",
            cb.get("pass") is True and cb.get("captured_equals_remade") is True
            and cb.get("captured_shape_equals_remade") is True and cb.get("meta_equal_minus_per_run") is True
            and run.get("reference_sha256") == table["rs4"].get("reference_sha256")
            and run.get("roster_sha256") == table["rs4"].get("roster_sha256"),
            f"C-BIND {cb.get('pass')} reference {run.get('reference_sha256')}")
        log = files.get(f"{pw}/logs/{job}_{pas}_{jid[0]}.out", b"") if len(jid) == 1 else b""
        acct = [l.split("|") for l in out["top"] if jid and l.startswith(f"{jid[0]}|")]
        row(f"{pas} sacct: the job's allocation COMPLETED with exit 0:0, and its log printed run_pilot_c rc=0 once",
            len(acct) == 1 and acct[0][1:4] == [f"{job}_{pas}", "COMPLETED", "0:0"]
            and re.findall(rb"^run_pilot_c rc=(\S+)$", log, re.M) == [b"0"], json.dumps(acct)[:200])
        tail = out["tails"].get(f"{pas}/logs/data-central.out", [])
        final = [l for l in tail if l.startswith("DELTA-VERDICT ")]
        want = f"DELTA-VERDICT PASS record=PASS rc=0 normalized={rs4} raw={run.get('product_identity_sha256')}"
        row(f"{pas} the member printed one DELTA-VERDICT PASS for this record", final == [want], " | ".join(final)[:200])
        ids[pas] = (ii.get("remade"), iii.get("remade"))
    rep_raw = one(files, f"{pw}/repeat/c-repeat.json")
    rep = json.loads(rep_raw)
    dc = (rep.get("attempts") or {}).get("data-central") or {}
    pubs = {p: json.loads(one(files, f"{pw}/{p}/data-central/ensemble_data.done")).get("products") or {}
            for p in ("main", "repeat")}
    unfold = (dc.get("products") or {}).get(NPZ[0]) or {}
    want_bit = {n: [pubs["main"].get(n), pubs["repeat"].get(n)] for n in NPZ[1:]}
    row("c-repeat.json is its MANIFEST row and the repeat job log's line; its data-central steps PASS, the unfold product equal, the two columns "
        "bitwise equal at the members' published digests",
        man.get("repeat/c-repeat.json") == (hashlib.sha256(rep_raw).hexdigest(), len(rep_raw))
        and rep.get("schema") == "ensemble-pilot-c-repeat/1" and dc.get("steps") == [[0, "PASS"], [0, "PASS"]]
        and job_log_hashes(files, pw, job, "repeat").get(f"{pw}/repeat/c-repeat.json") == hashlib.sha256(rep_raw).hexdigest()
        and unfold.get("pass") is True and unfold.get("members_equal") is True
        and unfold.get("meta_equal_minus_per_run") is True
        and dc.get("bitwise") == want_bit and all(hexok(a) and a == b for a, b in want_bit.values()),
        json.dumps({"steps": dc.get("steps"), "bitwise": dc.get("bitwise")})[:200])
    jobs = [str(runs[p].get("slurm_job")) for p in ("main", "repeat")]
    nodes = [runs[p].get("node") for p in ("main", "repeat")]
    row("C-REPEAT pass, its data-central row on main's then repeat's job and node",
        rep.get("pass") is True and dc.get("pass") is True and dc.get("jobs") == jobs and dc.get("nodes") == nodes
        and len(set(jobs)) == 2 and len(set(nodes)) == 2 and all(j.isdigit() for j in jobs)
        and all(isinstance(n, str) and n for n in nodes),
        f"jobs {dc.get('jobs')} vs {jobs}, nodes {dc.get('nodes')} vs {nodes}")
    row("main and repeat identities equal (normalized, raw)", ids["main"] == ids["repeat"] and hexok(*ids["main"]),
        json.dumps(ids))
    return all(ok for _, ok, _ in rows), rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    try:
        ok, rows = check(a.out.read_bytes(), TABLE.read_bytes(), expect_table_sha=entry_table_sha())
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"DC-VERDICT REFUSED: {exc}")
        return 2
    for name, good, detail in rows:
        print(f"{'PASS' if good else 'FAIL'}  {name}{'  [' + detail + ']' if detail else ''}")
    print(f"DC-VERDICT {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
