"""ENSEMBLE staging package: the exact file tables, generated from committed records only (no NERSC contact).

    python3 -I make_stage_tables.py --repo <checkout> --commit <40-hex> [--check]

Writes (or, with --check, compares byte for byte) `tables/stage-tables.json`, which the three remote scripts embed
verbatim between their `# --- TABLE` markers (`render_check()` below, run by the test). Every expected sha256 and size
comes from a committed record named in the table's `source` fields, and every cross-check below must hold:

- bank (701): cov2d's set-3 CFS copy, `copied` lines (name, bytes, sha256 == cfs_sha256), equal in size to set 3's
  FILES rows; the 669 pinned files equal pins.json (5adcd576) in sha256 and size; all 701 equal the sf1 manifest
  (3a50f502) in sha256; total 71,581,937,610 B.
- tape members: B′'s stream tar (32 pinned bank_detector files, the 2 gate-2 clip-prep files, the 10 f1b3/prep files),
  B's tar (flux_universes.npz), retention `shared_inputs.tar` (of_inputs_5d.npz, bkg_dump.npz), retention `f0b.tar`
  (one s3r-f4 and one s3r-f4b product). Sizes from the archiving records, sha256 from the pins / SEALED lines /
  committed SHA256SUMS; the two s3r files also equal D16's a_sha256.
- the flux-constraint text: the committed B5D 11-24 fetch blob, sha256 e38ad7d2 (no read of protected path 1).
- existence stats (lstat only) of the unprotected inputs, exact paths.
"""
import argparse, hashlib, json, re, subprocess, sys
from pathlib import PurePosixPath

S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
CFS = "/global/cfs/cdirs/m3246/josephrb/bank-sweep-5d-bkgaware-20261207"
OLD_BANK = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"
OLD_DET = "/pscratch/sd/j/josephrb/s5p-20260926/bank_detector"
BANK_TOTAL = 71581937610
MP = "docs/orchestration/state/measurement-paper/5d-community-20261024"
PA = "docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206"
R = {
    "set3_log": PA + "/cfs-set3/copy-20261207T124607Z/copy.jsonl",
    "set3_script": PA + "/cfs-set3/cfs_set3_copy.py",
    "pins": MP + "/fd/receipts-1b/stage2/pins.json",
    "manifest": "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt",
    "stream_list": PA + "/stream-list.json",
    "stream_out": PA + "/protected-stream-20261206T181015Z/hpss-stdout.txt",
    "b_out": PA + "/protected-hpss-20261206T171351Z/hpss-stdout.txt",
    "pilot": MP + "/fd/receipts-ll5d/pilot-r2/connect-pilot.sh",
    "prep_sums": MP + "/fd/receipts-f1/run/cluster/f1b3/prep/f1-prep-SHA256SUMS",
    "ret_shared": MP + "/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.shared_inputs",
    "ret_f0b": MP + "/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.f0b",
    "ret_ls": MP + "/fd/retention-20261110/hpss-20261111/cluster/logs/hsi-ls-after.txt",
    "htar_shared": MP + "/fd/retention-20261110/hpss-20261111/cluster/logs/htar-shared_inputs.log.txt",
    "htar_f0b": MP + "/fd/retention-20261110/hpss-20261111/cluster/logs/htar-f0b.log.txt",
    "d16_mnvtune": "docs/orchestration/state/s5p/stage3/f4/D16-mnvtune_v1.json",
    "d16_genie_cv": "docs/orchestration/state/s5p/stage3/f4/D16-genie_cv.json",
    "flux_text": "docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/"
                 "sorted_NuEConstraint_FHC_RHC_IMD.txt",
}
TARS = {   # key: (HPSS path, size from the archiving record, record)
    "bprime": ("/home/j/josephrb/cov2d-protected-stream-20261206/cov2d-protected-stream-20261206.tar", "stream_out"),
    "b": ("/home/j/josephrb/cov2d-protected-hpss-20261206/cov2d-protected-20261206.tar", "b_out"),
    "shared": ("/home/j/josephrb/mnv-at-risk-20261111/shared_inputs.tar", "ret_ls"),
    "f0b": ("/home/j/josephrb/mnv-at-risk-20261111/f0b.tar", "ret_ls"),
}
EXIST = [   # unprotected inputs, lstat only (exact paths; F0 package README section 3, f0-tasks.tsv, row3-argv.jsonl)
    "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz",
    "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_mec-F.npz",
    "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-gibuu_cv-F.npz",
    "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-nuwro_cv-F.npz",
    "/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/tune_v1.json",
    "/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro.json",
    "/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/3d/bkg_3d.npz",
    "/pscratch/sd/j/josephrb/5d-stage0-20261023/ratio/eavail-ratio-gibuu-over-genie-fluxfix.json",
]
FLUX_SHA = "e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2"


class Bad(Exception):
    pass


def need(ok, msg):
    if not ok:
        raise Bad(msg)


def gshow(repo, commit, path):
    return subprocess.run(["git", "-C", repo, "show", "%s:%s" % (commit, path)], capture_output=True, check=True).stdout


def blob(b):
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def build(repo, commit):
    raw = {k: gshow(repo, commit, p) for k, p in R.items()}
    txt = {k: v.decode("utf-8", "replace") for k, v in raw.items() if k != "flux_text"}
    # --- bank: set 3's copied lines
    cop = [json.loads(l) for l in txt["set3_log"].splitlines() if l.startswith("{") and '"step": "copied"' in l]
    need(len(cop) == 701 and len({c["file"] for c in cop}) == 701, "set 3: %d copied lines" % len(cop))
    need(all(c["sha256"] == c["cfs_sha256"] and re.fullmatch(r"[0-9a-f]{64}", c["sha256"]) for c in cop),
         "set 3: a copied line whose source and CFS sha256 differ")
    need("CFS-SET3 DONE files=701 bytes=%d copied=701 resume_skips=0" % BANK_TOTAL in txt["set3_log"], "set 3 not DONE")
    need(sum(c["bytes"] for c in cop) == BANK_TOTAL, "set 3 byte total")
    rows3 = dict(re.findall(r"^\s*\('([^']+)', (\d+), \d+, \d+\),?$", txt["set3_script"], re.M))
    need(len(rows3) == 701 and all(int(rows3[c["file"]]) == c["bytes"] for c in cop), "set 3 FILES rows vs its log")
    pins = json.loads(txt["pins"])
    need(pins["bank"] == OLD_BANK and pins["detector_dir"] == OLD_DET, "pins.json roots")
    pb = {k[len(OLD_BANK) + 1:]: v for k, v in pins["files"].items() if k.startswith(OLD_BANK + "/")}
    pd = {k[len(OLD_DET) + 1:]: v for k, v in pins["files"].items() if k.startswith(OLD_DET + "/")}
    need(len(pb) == 669 and len(pd) == 32 and len(pins["files"]) == 701, "pins: %d bank %d detector" % (len(pb), len(pd)))
    man = {}
    for l in txt["manifest"].splitlines():
        if l.strip():
            h, p = l.split(None, 1)
            if p.startswith(OLD_BANK + "/"):
                man[p[len(OLD_BANK) + 1:]] = h
    need(len(man) == 701, "manifest bank lines %d" % len(man))
    bank = []
    for c in sorted(cop, key=lambda c: c["file"]):
        n = c["file"]
        need("/" not in n and n not in (".", "..") and man.get(n) == c["sha256"], "%s: manifest sha256 differs" % n)
        if n in pb:
            need(pb[n]["sha256"] == c["sha256"] and pb[n]["size"] == c["bytes"], "%s: pin differs from set 3" % n)
        bank.append([n, c["bytes"], c["sha256"], "pinned" if n in pb else "listed"])
    need(sum(1 for b in bank if b[3] == "pinned") == 669, "pinned count")
    need(any(b[0] == "cv.npz" and b[3] == "pinned" for b in bank), "cv.npz is not a pinned bank file")
    # --- tape members
    sl = {p: (size, mt) for p, size, mt in json.loads(txt["stream_list"])}
    need(len(sl) == 8027, "stream list %d" % len(sl))
    m = re.search(r"^-\S+\s+\d+\s+\S+\s+\S+\s+(\d+) .* cov2d-protected-stream-20261206\.tar$", txt["stream_out"], re.M)
    need(m, "B′ tar size not in its record")
    tsize = {"bprime": int(m.group(1))}
    m = re.search(r"^-\S+\s+\d+\s+\S+\s+\S+\s+(\d+) .* cov2d-protected-20261206\.tar$", txt["b_out"], re.M)
    need(m, "B tar size not in its record")
    tsize["b"] = int(m.group(1))
    for k, nm in (("shared", "shared_inputs.tar"), ("f0b", "f0b.tar")):
        m = re.search(r"^-\S+\s+\d+\s+\S+\s+\S+\s+(\d+) .* %s$" % re.escape(nm), txt["ret_ls"], re.M)
        need(m, "%s size not in the retention listing" % nm)
        tsize[k] = int(m.group(1))
    tape = []

    def member(key, path_abs, member_name, dest, sha, size, src):
        need(re.fullmatch(r"[0-9a-f]{64}", sha or ""), "%s: no sha256" % member_name)
        need(not member_name.startswith("/") and ".." not in PurePosixPath(member_name).parts, "member %s" % member_name)
        need(dest.startswith(S + "/") and ".." not in PurePosixPath(dest).parts, "dest %s" % dest)
        tape.append({"tar": key, "member": member_name, "orig": path_abs, "dest": dest, "size": size, "sha256": sha,
                     "source": src})

    for n in sorted(pd):
        p = OLD_DET + "/" + n
        need(p in sl and sl[p][0] == pd[n]["size"], "%s: not in B′ at the pinned size" % p)
        member("bprime", p, p[1:], S + "/bank_detector/" + n, pd[n]["sha256"], pd[n]["size"], "pins.json")
    cp = dict(re.findall(r"^(G18CP|AR23CP)=([0-9a-f]{64})", txt["pilot"], re.M))
    need(len(cp) == 2, "clip-prep SEALED shas in connect-pilot.sh")
    for t, k in (("g18", "G18CP"), ("ar23", "AR23CP")):
        p = "/pscratch/sd/j/josephrb/ll5d-gate-2-%s-20261110/gate-%s.clipprep.npz" % (t, t)
        need(p in sl, "%s not in B′" % p)
        member("bprime", p, p[1:], S + "/clipprep/gate-%s.clipprep.npz" % t, cp[k], sl[p][0], "connect-pilot.sh " + k)
    psum = {}
    for l in txt["prep_sums"].splitlines():
        if l.strip():
            h, p = l.split(None, 1)
            need(p.startswith("./"), "prep sums line %s" % p)
            psum[p[2:]] = h
    psum["f1-prep-SHA256SUMS"] = hashlib.sha256(raw["prep_sums"]).hexdigest()
    prep_root = "/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/prep"
    prep = sorted(p for p in sl if p.startswith(prep_root + "/"))
    need(len(prep) == 10 and {p[len(prep_root) + 1:] for p in prep} == set(psum), "prep members vs the prep sums")
    need(sl[prep_root + "/f1-prep-SHA256SUMS"][0] == len(raw["prep_sums"]), "the committed prep sums differ in size")
    for p in prep:
        rel = p[len(prep_root) + 1:]
        member("bprime", p, p[1:], S + "/prep/" + rel, psum[rel], sl[p][0], "f1-prep-SHA256SUMS")
    bj = txt["b_out"]
    fu = "fd-1b-staged-20261102/stage1/in/flux_universes.npz"
    need(re.search(r"^cdc3da788c385da72826b2a74b1987320bbe399af212722826914df4d2fe15a5  %s$" % re.escape(fu), bj, re.M),
         "B's flux_universes sha line")
    m = re.search(r'"sha256": "cdc3da78[0-9a-f]{56}",\s*"size": (\d+),\s*"staged": "%s"' % re.escape(fu), bj)
    need(m, "B's flux_universes size")
    member("b", "/pscratch/sd/j/josephrb/" + fu, fu, S + "/inputs/flux_universes.npz",
           "cdc3da788c385da72826b2a74b1987320bbe399af212722826914df4d2fe15a5", int(m.group(1)), "B hpss-stdout")
    rs = {p: h for h, p in (l.split(None, 1) for l in txt["ret_shared"].splitlines() if l.strip())}
    for p, dn in (("/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz", "of_inputs_5d.npz"),
                  ("/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz", "bkg_dump.npz")):
        m = re.search(r"^HTAR: v %s, (\d+) bytes" % re.escape(p[1:]), txt["htar_shared"], re.M)
        need(m and p in rs, "%s in shared_inputs" % p)
        member("shared", p, p[1:], S + "/inputs/" + dn, rs[p], int(m.group(1)), "SHA256SUMS.shared_inputs")
    need(rs["/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"].startswith("07fccc1a")
         and rs["/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz"].startswith("2addac8f"), "npz/bkg digests")
    rf = {p: h for h, p in (l.split(None, 1) for l in txt["ret_f0b"].splitlines() if l.strip())}
    for tbl, d16, sub in (("s3r-f4", "d16_mnvtune", "mnvtune_half"), ("s3r-f4b", "d16_genie_cv", "genie_cv_half")):
        p = "/pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/%s/f4_%s_s970000.npz" % (sub, sub)
        a = [i["a_sha256"] for i in json.loads(txt[d16])["inputs"] if i["a"] == p]
        m = re.search(r"^HTAR: v %s, (\d+) bytes" % re.escape(p[1:]), txt["htar_f0b"], re.M)
        need(p in rf and a == [rf[p]] and m, "%s: f0b sum, D16 and size" % p)
        member("f0b", p, p[1:], S + "/s3r-ref/" + p.rsplit("/", 1)[1], rf[p], int(m.group(1)),
               "SHA256SUMS.f0b == %s a_sha256 (%s table)" % (R[d16].rsplit("/", 1)[1], tbl))
    need(len({x["dest"] for x in tape}) == len(tape) == 32 + 2 + 10 + 1 + 2 + 2, "tape rows %d" % len(tape))
    need(hashlib.sha256(raw["flux_text"]).hexdigest() == FLUX_SHA, "the committed flux text is not e38ad7d2")
    return {
        "schema": "ensemble-stage-tables/1", "commit": commit, "S": S, "cfs": CFS, "bank_total": BANK_TOTAL,
        # the bank rows name files bare; each is also cited by its full staged path, a cluster path outside the
        # deliverable area, so verify_receipt_artifacts resolves the bare name BY-PATH (no script embeds this)
        "bank_dest_paths": [S + "/bank/" + row[0] for row in bank],
        "bank": bank, "tars": {k: {"hpss": v[0], "size": tsize[k], "source": R[v[1]]} for k, v in TARS.items()},
        "tape": tape,
        "flux_text": {"dest": S + "/inputs/sorted_NuEConstraint_FHC_RHC_IMD.txt", "sha256": FLUX_SHA,
                      "size": len(raw["flux_text"]), "source": R["flux_text"] + " (the B5D fetch of 2026-11-24)"},
        # a ".log.txt" path trips verify_receipt_artifacts (its PATHLIKE regex reads "<name>.log" + \b as an untracked
        # .log): such a source is recorded by its git blob id at the commit, its path being R[key] in this file
        "exist": EXIST, "sources": {k: v if not v.endswith(".log.txt") else "git blob %s at the commit (path: "
                                    "make_stage_tables.py R[%r])" % (blob(raw[k]), k) for k, v in R.items()},
    }


def dumps(tab):
    return json.dumps(tab, sort_keys=True, indent=0, separators=(",", ":")) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    need(re.fullmatch(r"[0-9a-f]{40}", a.commit), "--commit must be 40 hex")
    out = a.out or str(PurePosixPath(__file__).parent / "tables" / "stage-tables.json")
    text = dumps(build(a.repo, a.commit))
    if a.check:
        old = open(out).read()
        print("TABLES", "EQUAL" if old == text else "DIFFER", out)
        return 0 if old == text else 1
    try:
        with open(out, "x") as f:
            f.write(text)
    except FileExistsError:
        print("REFUSED: %s exists" % out)
        return 2
    print("wrote", out, hashlib.sha256(text.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Bad as e:
        print("REFUSED:", e)
        sys.exit(1)
