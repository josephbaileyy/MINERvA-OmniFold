#!/usr/bin/env python3
"""The pass rule of the F0 re-validation (final-members smoke-r and submit-r), run on the committed fetch receipt.

Usage: check_reval.py RECEIPT smoke-r|submit-r M        (exit 0 PASS, 1 REFUSED, 2 usage)

RECEIPT is fetch_f.sh's s.out for that kind. The rule is, all of:
1. ``check_smoke_receipt_f.check_receipt`` (final-members-20261210, pinned below), with the kind's job prefix, PW,
   roster and tables read from login_f.sh (pinned below): both jobs and every step COMPLETED 0:0, the wrapper at M
   and clean, exactly the roster at rc 0 with verdict PASS in both passes, C-REPEAT PASS for every member, and every
   FILE section equal to its sha256 and MANIFEST row.
2. In each pass, each member has exactly one run record. It has verdict PASS, ``refused`` null, mode reproduction,
   definition 135, F0's class, its job's id, exactly the development flags in FLAGS (s5p_nullexp's records alone
   hold that key; m4e is F0's row 4 and runs with three, as the member table says), and one side file.
3. Its (writer, role) is the member's in MEMBERS: the four F0 (writer, role) pairs, once each.
4. C-SAMECODE: its ``code_sha256`` equals CODE exactly, the code set of F0's 222 members for that writer
   (arrays-a-run-20261211/f0-fetch-20261220T142728Z/s.out.txt).
5. Reproduction by identity: its ``product_identity_sha256`` (every non-meta array's bytes, and the meta minus the
   per-run fields) equals IDENTITY. m6 and m7: F0's own products' identities, in the same file. m4e: the identity of
   the reference a1fa35bc (its bytes are in staging-20261208/run-20261208T094415Z/c.out) with ``hypothesis.path`` at
   this PW, since the writer records ``str(--hypothesis)``. The raw file sha256 cannot be the test: the npz holds
   slurm_job and seconds. m5's reference bytes are not committed and its F0 row is outside rows 1-4, so m5 has no
   identity here and the PASS line says so.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FM = HERE.parent / "final-members-20261210"
PINS = {"check_smoke_receipt_f.py": "b3963fcdbed64a2e77a30fd68c48d333c6dd1cf9c2dbbad510bcbe6cac08ccf7", "login_f.sh": "c74f6a6e78a3372a3856718cda8cb773e874f6d06323dfafffee75840c3aa453"}
COMMON = {"ens_capture.py": "5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f",
          "ensemble_common.py": "6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70",
          "ensemble_data.py": "cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6",
          "ess_capture.py": "4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da",
          "evw5d.py": "f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990"}
CODE = {
    "s5p_nullexp": {**COMMON, "ens_s5p_nullexp.py": "c18af2dea0e80d89bc0d597fa7c3038f6584364f5231b83652374fd96ebac2ee"},
    "s5n_pseudo": {**COMMON, "ens_s5n_pseudo.py": "313e8dcdfc43cbfc8f0cd8a3f7ffec37fd4620319d4f73ade4856cb4e392d255"},
    "pvl_unfold": {**COMMON, "ens_pvl_unfold.py": "4acaf5d7b410a4df1271b1e63ac6b11e212bd2a76f64d9da65b0e727d296ff0b"}}
MEMBERS = {"m5": ("s5p_nullexp", "null"), "m6": ("s5n_pseudo", "pseudo"), "m7": ("pvl_unfold", "closure"),
           "m4e": ("s5p_nullexp", "expectation")}
FLAGS = {"m5": [], "m4e": ["--expectation", "--mc-fraction", "--no-nuisance"]}   # as tables/reval-members.json runs them
BOTH = {"m6": "c45556fd0f783a5476606f7a9e8569c2e517751127666b10bc446993b5626756",
        "m7": "c4e2870f1655ca06397cbdbc62a3b0fca3188bc52b5d49812d0f62b7405bd5d3"}
IDENTITY = {
    "smoke-r": {**BOTH, "m4e": "12b270a93d71366edcd931f5e85eb4a168633fb54eb9a3aca24bcaccebe709eb"},
    "submit-r": {**BOTH, "m4e": "de30970f94552d160e12e80d31b333fff636ed0299e4dd62326f9eb029cee6c2"}}
CLASS = "closure and coverage (F0, 8,545)"
P = "/pscratch/sd/j/josephrb"


def pinned(name):
    raw = (FM / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[name]:
        raise SystemExit(f"REFUSED: {name} is {hashlib.sha256(raw).hexdigest()}, not the pinned {PINS[name]}")
    return raw


def load():
    mod = type(sys)("check_smoke_receipt_f")
    exec(compile(pinned("check_smoke_receipt_f.py"), "check_smoke_receipt_f.py", "exec"), mod.__dict__)
    return mod


def mode(kind):
    """(job prefix, PW, roster, tables) of the kind, from login_f.sh's own case arm and TABLES line."""
    text = pinned("login_f.sh").decode()
    arm = re.findall(rf"^  {kind}\) J=(\w+); PW=\$P/([\w-]+); ROSTER=([\w,]+)\n +TABLES=\$(\w+);", text, re.M)
    tab = re.findall(rf'^{arm[0][3]}="([^"]+)"$', text, re.M) if len(arm) == 1 else []
    if len(tab) != 1:
        raise SystemExit(f"REFUSED: login_f.sh has no single {kind} arm and table line")
    return arm[0][0], f"{P}/{arm[0][1]}", arm[0][2], tab[0]


def check(blob, kind, m):
    csr = load()
    prefix, pw, roster, tables = mode(kind)
    if sorted(roster.split(",")) != sorted(MEMBERS):
        raise csr.Refuse(f"the roster is {roster}, not {sorted(MEMBERS)}")
    jobs = dict(zip(("main", "repeat"), csr.check_receipt(blob, m, prefix, pw, roster, tables)))
    files = {it[0]: it[2] for it in csr.frame(blob) if not isinstance(it, str)}
    for p, jid in jobs.items():
        for a, (writer, role) in MEMBERS.items():
            at = f"{p}/{a}"
            recs = [f for f in files if re.fullmatch(re.escape(f"{pw}/{at}/ensemble-union/RUN-") + r"[^/]+\.json", f)]
            if len(recs) != 1:
                raise csr.Refuse(f"{at}: {len(recs)} run records, not one")
            r = json.loads(files[recs[0]])
            want = {"verdict": "PASS", "refused": None, "mode": "reproduction", "definition": "135", "class": CLASS,
                    "writer": writer, "role": role}
            got = {k: r.get(k, "ABSENT") for k in want}
            flags = r.get("development_flags", "ABSENT")      # ens_s5p_nullexp.py:114 alone writes the key
            if flags != FLAGS.get(a, "ABSENT"):
                raise csr.Refuse(f"{at}: the run record has development_flags {flags}")
            if got != want or str(r["slurm_job"]) != jid:
                raise csr.Refuse(f"{at}: the run record has {got}, job {r['slurm_job']}; need {want}, job {jid}")
            if r["code_sha256"] != CODE[writer]:
                diff = sorted(k for k in set(r["code_sha256"]) | set(CODE[writer])
                              if r["code_sha256"].get(k) != CODE[writer].get(k))
                raise csr.Refuse(f"{at}: C-SAMECODE: {diff} differ from F0's {writer} code set")
            if len(r["side_files"]) != 1:
                raise csr.Refuse(f"{at}: {len(r['side_files'])} side files, not one")
            ident = r["side_files"][0]["product_identity_sha256"]
            if a in IDENTITY[kind] and ident != IDENTITY[kind][a]:
                raise csr.Refuse(f"{at}: product identity {ident}, not {IDENTITY[kind][a]}")
    return jobs


def main(argv):
    if len(argv) != 3 or argv[1] not in IDENTITY or not re.fullmatch(r"[0-9a-f]{40}", argv[2]):
        print("usage: check_reval.py RECEIPT smoke-r|submit-r M(40 hex)")
        return 2
    blob = Path(argv[0]).read_bytes()
    try:
        jobs = check(blob, argv[1], argv[2])
    except Exception as exc:                                  # any unreadable record refuses
        print(f"REFUSED: {argv[1]}: {type(exc).__name__}: {exc}")
        return 1
    print(f"{argv[1]} PASS M={argv[2]} jobs={jobs['main']},{jobs['repeat']} receipt sha256="
          f"{hashlib.sha256(blob).hexdigest()} | 4/4 members, both passes; F0 code set equal; identity equal for m6, "
          f"m7, m4e (= a1fa35bc); m5 has no committed reference identity")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
