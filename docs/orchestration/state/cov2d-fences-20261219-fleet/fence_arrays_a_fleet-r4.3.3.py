"""cov2d's independent fence (FENCE_OUT) of ibu-chi's arrays-a package (arrays-a-20261210/) for ONE class's window
(debug, submit or fetch) at M, on omni-fleet. Rev 4.2.1 (2026-12-18, DIR-RULING-ARRAYSA-R421-1218: the rebind classes may
share read roots, but any WRITE under a shared read root by either class is a STOP): section 3c gains one gate and one line,
in every run whatever the class. Each class the fence knows (CFG) has two PW prefixes P/ensemble-debug-arraysa-K- and
P/ensemble-arraysa-K-; each must have relation 0 with every read/root/anchor/validation path of BOTH rebind siblings
(REBIND_SIBS: laterals139, periods139; their tables read from M): a path that starts with a prefix (under some PW) or that
a prefix lies under (a PW under it) is a relation. A sibling table absent at M is an INFO note only when
run_arrays_a.PENDING_TABLES at M names the class (exactly one such line, else a gate); absent and not pending is a gate.
The READ/WRITE use of the 9 ALLOW_LIT rows is a one-time record (allowlit-9-rw-7e9c7821.txt), not a gate. Rev 4.2 (2026-12-18; #2283, periods139 out of PENDING_TABLES): CFG adds
periods139 (tag p39; debug ensarradbg_p39, submit ensarra_{first,main,rep}_p39, fetch none; its #2283 pins measured at the
PR head 7e9c7821); WINDOW_CFG holds per (class, window) overrides: laterals139's SUBMIT runs at #2283 (connect/login
re-pinned, its PENDING_TABLES line moved to the #2283 bytes), while its debug/fetch config stays rev 4.1's at b3b26efb
byte for byte. Section 1 reads the table's anchors (run_arrays_a.CLASSES n_anchors; periods139's ONE C-ANCHOR 5b_ALL):
their count must be n_anchors, each yields reads (producer_argv absolute paths, reference, reads/read_pins keys) and
--input-root roots, and these join the class's reads/roots (so 3c, 7 and 9 see U-B's eav139-u1b paths). 3c compares the
class with each table of its CFG "overlap" tuple (default cresp135; periods139: cresp135 and cresp139). Rev 4.1 (2026-12-17): NAMED_CLS["laterals139"] holds the one atime NAMED
entry of DIR-RULING-ARRAYSA-R4-NAMED-20261217 (its candidate is CFG extra_own[0], printed count-only); section 7 merges
NAMED with the window class's NAMED_CLS entry. Section 9 adds MAPS (the FINALP row of fence_f1copy_fleet rev 2.1:
enspilotf(sp|o)_(main|repeat) at 9c6d41d9, final-members + pilot-c dirs): a live job of a mapped family is mapped
only while those dirs name none of the class's reads/roots/extra_own/tokens. Rev 4 (2026-12-17, laterals139; #2259 merged b3b26efb): the class and
window are arguments (default laterals139 debug; --class cresp135 --window debug is rev 3.1's check, its GO sha kept);
per class CFG holds the launcher GO sha, the exact FAMILIES per window (debug ensarradbg_l39; submit
ensarra_first_l39,ensarra_main_l39,ensarra_rep_l39; fetch none), the table pin keys (laterals139's table has no
receipt pin), the attempts dir (laterals139's comes from REBIND139, not CLASSES), the RERUN-map tokens, exact
run_arrays_a.py lines (0b), blob shas at M and at the table commit C (0b), the extra committed inputs scanned for
literals (inputs-139-rebind.json, rebind139.json), the validation PW + done marker (own candidates in 3/4/7), and the
ALLOW_LIT hit fingerprint the director OKs with the rev-4 sha (R1 does not extend to a new class: 3 lists the class's
hits and gates on a fingerprint change). 3c: the class's reads/roots/done/PW vs cresp135's table (any relation gates).
0: the window's own RCMD is exact. 8: the window's FAMILIES are run_arrays_a.job_names(CLS) for its passes, the
login's TAG case and NAMES line agree. Rev 3.1 (2026-12-17): #2253 (merged 74b62a65) added the classes laterals139/periods139
(tags l39/p39) to the launcher: GO_SHA re-pinned 553882b1 -> 6c80d38c, NAME_RE_EXACT and section 8's FAMILY-in-NAME_RE
copy take |l39|p39; nothing else changed. Rev 3 (2026-12-16, the director's rulings on the rev-2 baseline STOP): D1 the class regex
may occur more than once if every copy is identical and admits CLS; D2 ledger TERMINAL rows parse as utc,TERMINAL,-,ID:NAME
(fail closed on any other shape); R1 DIR-RULING-ARRAYSA-ALLOWLIT-20261216 rev 2: literals named only by the two ALLOW_LIT
blobs at their BOUND shas are allowed, and section 3b computes the execution set E at run time and gates G1-G5; R2 the 4
package shells may be 100755; R3 section 7 gates on the class's own candidates only (the rest INFO counts).
Rev 2 (2026-12-16): (a) the class-regex extractor admits upper case (setA); (b) section 3
scans one class's scope: package code outside tables/, plus tables/arrays-a-CLS.json and the class's own attempts dir
(other classes' tables are out of a one-class window); (c) COUNT-ONLY output (the director, 2026-12-15): no protected
entry, union entry or hitting candidate is ever printed; hits print as <PROTECTED-HIT> and gates give counts.
Rev 1 (2026-12-15), a rebuild: the 12-11 fence (FENCE_OUT f4a075d6) lived in a laptop
scratchpad and was lost. Adapted from fence_ll5d_b_fleet.py ca53bfae (the arrays-a launcher derives from connect_ll5d.sh).

It imports nothing from the package. Sections (any gate -> STOP rc 1; usage/read error rc 2):
  0. M is on origin/main; prot.txt is the 36; the launcher at M hashes to the GO's sha; its SL_SHA/SF_SHA pins are the
     login/fetch scripts at M; the debug RCMD is exact; the class regex admits CLS; fill_arrays_a_pins.py --check at M
     passes (run in a detached worktree at M, removed after).
  1. the class table: tables/arrays-a-CLS.json at M is its SHA256SUMS line and its BOUND row; regenerated by the
     package's make_arrays_a_tables.py (in the worktree) at the table's own commit/producer_commit, it is byte-equal;
     the login's PRODUCER for CLS is the table's producer_commit. Every absolute path in it vs the 36; no ".tape"
     component anywhere in it (the blinding rule).
  2. the shell literals (P, PY, PYL) and the PW roots the login builds (P/ensemble-debug-arraysa-CLS-UTC,
     P/ensemble-arraysa-CLS-UTC) vs the 36.
  3. every NERSC path literal in the package code (tests, mutants, reads excluded) and in the BOUND rows outside the
     package, and the ancestors of every candidate below the user roots that are ABOVE a protected path.
  3b. E = the AST import closure of run_arrays_a.py + every repo .py an E file names by full path in a string constant
     + their closures + evw5d -> ess_capture. G1 make_pilot_tables.py not in E; G2 only evw5d.py (at its BOUND sha)
     imports/loads ess_capture; G3 no SHARED node outside ess_capture.py and evw5d.py accepted/run/main, no
     run/main/stage call on the evw5d/ess_capture module (direct, getattr/vars/__dict__, from-import), neither named by
     full path; G4 ess_capture's module level is docstring/imports/assignments/defs/__main__ guard, SHARED Load-used only
     in main(); G5 no call in evw5d.accepted() takes a SHARED argument but all()/any().
  4. the union of cov2d_protected_paths in *.json at M vs every candidate.
  5. the table's fence, manifest and receipt pins re-hash at M.
  6. every package blob is mode 100644, but the 4 package shells may be 100755 (R2).
  7. atime-named files at M naming one of the class's own candidates (member reads, input/staging roots, the two PW
     prefixes): a gate unless the file is NAMED/RULED below (both empty); other deep candidates are INFO counts (R3).
  8. job names: the login's NAME_RE at M is exact; FAMILY (the window's FAMILIES) is run_arrays_a.job_names(CLS)
     ["debug"] by the tag rule, matches NAME_RE, and is ensarradbg_<tag>.
  9. live jobs (fenced-jobs.tsv minus TERMINAL ledger rows): each is mapped. RERUN map: the ll5d-launch package at
     RERUN_M (on origin/main) names none of the class's read paths or its staging/input roots.
Verdict: "RESULT: CLEAR" rc 0, or "RESULT: STOP (n gates)" rc 1; rc 2 (RESULT: STOP (read error)) on a read error.

usage: python3 -I -B fence_arrays_a_fleet.py M [--class laterals139|periods139|cresp135|seeds] [--window debug|submit|fetch]
"""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = "/home/agent/wt-cov2d"
PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210"
PROT_FILE = os.path.expanduser("~/cov2d-ops/fence-ll5drerun-7301ac57/prot.txt")
PROT_SHA = "9de02274bd834d11"
PY = os.path.expanduser("~/miniconda3/bin/python3")
CLS = "laterals139"     # rev 4 default; --class cresp135 is rev 3.1's class
WINDOW = "debug"        # --window debug|submit|fetch
_E = PKG.rsplit("/", 1)[0]
ALLOW_P139 = (9, "6342b483e2b66513")   # rev 4.2: (count, fingerprint16) of periods139's ALLOW_LIT hits, measured by the rev-4.2 trial at 7e9c7821
CFG = {
    "seeds": {   # rev 4.3 (DIR-RULING-SEEDS-FENCE-R43-1218): seeds135, the KI-113 fix validation (tag see), at main 5b1fb2e8;
                 # ibu-chi's answers 2026-12-18: (a) the shared tables/attempts/ (the driver's spec.get('attempts', 'attempts'));
                 # (b) the receipt stays a bare string (pinned below by its sha at M); (c) the fix pin is gated in 5f
        "go": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57",   # rev 4.3.2: connect_arrays_a.sh at #2283 (68273e62), the seeds GO M; was cecc1abf (#2259)
        "families": {"debug": ("ensarradbg_see",),
                     "submit": ("ensarra_first_see", "ensarra_main_see", "ensarra_rep_see"),
                     "fetch": ()},
        "pins": ("fence", "manifest", "receipt"),
        "fix": True,                         # rev 4.3: the table's fix pin is gated (section 5f)
        # rev 4.3.1 (DIR-OK r4.3 condition): exactly the declared file set (README: "#2116's four files"); {} never passes
        "fix_files": ("fd_xcov.py", "s5c_pseudo.py", "s5c_unfold.py", "s5n_pseudo.py"),
        "receipt_str": ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/run-20261208T094415Z/c.out",
                        "c77784f85ce809a2d6cde012cbd69c243ade5ef2b03c92fc1ca95fc63f6ee326"),   # rev 4.3: the bare-string receipt, re-hashed at M
        "attempts": None,                    # rev 4.3: no "attempts" key in CLASSES[seeds] -> the driver's default dir "attempts"
        "toks": ("arraysa-seeds-",),         # the class's PW names ensemble-(debug-)arraysa-seeds-<UTC> (README)
        "lines": (), "shas": {}, "C": None, "shas_c": {}, "extra_scan": (), "extra_own": (), "allow": None,
    },
    "cresp135": {
        "go": "6c80d38c0578fbbf1ae61b8b4f7cfa8295a9966d3c8838457cfee524b632a13f",   # DIR-GO-CRESP135-DEBUG-20261215; re-pinned at #2253 (main 74b62a65)
        "families": {"debug": ("ensarradbg_cre",)},
        "pins": ("fence", "manifest", "receipt"),
        "attempts": None,                    # from CLASSES[CLS]["attempts"] (rev 3.1)
        "toks": ("cresp/lateral", "ensemble-tapestage-20261212"),
        "lines": (), "shas": {}, "C": None, "shas_c": {}, "extra_scan": (), "extra_own": (), "allow": None,
    },
    "laterals139": {
        "go": "cecc1abfc4655785f60399ce78607c0708e3ce420b48b160bf40cfc71ed06add",   # connect_arrays_a.sh at #2259 (b3b26efb)
        "families": {"debug": ("ensarradbg_l39",),
                     "submit": ("ensarra_first_l39", "ensarra_main_l39", "ensarra_rep_l39"),
                     "fetch": ()},
        "reserve": {"debug": "cpu=0 gpu=0.5 pscratch=21 cfs=0", "submit": "cpu=0 gpu=2.5 pscratch=21 cfs=0",
                    "fetch": "cpu=0 gpu=0 pscratch=0 cfs=0"},
        "pins": ("fence", "manifest"),       # the table carries no receipt pin
        "attempts": "attempts-laterals139",  # REBIND139["laterals139"]["attempts"] (pinned line below)
        "toks": ("eav139-b2-pilot2", "eav139-b2-prod", "ensemble-latredump-20261210b", "ensemble-rebind139-"),
        # exact run_arrays_a.py lines at M (rstrip; each exactly once)
        "lines": (
            '            "laterals139": {"n_members": 10, "writer": "s5p_numerics", "roster_class": "laterals", "definition": "139",',
            '                            "job_tag": "l39", "validations": ("laterals",), "per_member_tables": True,',
            '                            "member_budget_s": 1050},',
            'PENDING_TABLES = ("setA139", "periods139")',
            '                 "laterals139": ("lat_Muon_Energy_MINOS_1_b-_j-", "lat_BeamAngleX_1_b-_j-"),',
            '    "laterals139": {"producer": "c1cba7bfb214a82abde5580c72c9ef3c4704e73f",',
            '                    "attempts": f"{PKG}/tables/attempts-laterals139",',
            '_PS = "/pscratch/sd/j/josephrb/"',
            '                    "pw": _PS + "ensemble-latredump-20261210b",',
            '                    "done": _PS + "ensemble-latredump-20261210b/main/BeamAngleX_0/ensemble_data.done",',
        ),
        "shas": {
            PKG + "/tables/arrays-a-laterals139.json": "d1ca64f3e7e7caffc2fdcf9e4b114ecde0f19f5778dee87cf425e578429eed69",
            PKG + "/login_arrays_a.sh": "379b484254f7750dbef93f91f0ab3cda2b8a9b012a45b610d629b4a3fd0f7800",
            PKG + "/connect_arrays_a.sh": "cecc1abfc4655785f60399ce78607c0708e3ce420b48b160bf40cfc71ed06add",
            PKG + "/fetch_arrays_a.sh": "df44aff8d3d0196ec1b6f15cfd64bf2456b2f8a93942bc522d60d37c90cc0f16",
            PKG + "/tables/rosters/laterals-139.tsv": "33ecb0d889c53dda22386722d4bb1ea5cb635441b7bcf5897716abf4264ee3ec",
            _E + "/laterals139-rebind-20261215/tables/rebind139.json": "e5b6dce58ebd77d10e007de1b656ed054fae1ed41567a0fdc44633d68bf80488",
            _E + "/inputs-139-rebind-20261216/inputs-139-rebind.json": "13d9e60342559583683e141d5b49a0889965bd31a3f7c2d0fd1fa61d394f80ca",
            PKG + "/tables/attempts-laterals139/lat_BeamAngleX_0_b-_j-/argv.json": "3edb19ac4420abcdbf01d80c8042a13063085940104a28d48381328fcfbed3ff",
            PKG + "/tables/attempts-laterals139/lat_BeamAngleX_1_b-_j-/argv.json": "a4bc5c51f6c45bcad5dd5d503e26d722630ee1c8234645f97bfaab97d2545297",
            PKG + "/tables/attempts-laterals139/lat_BeamAngleY_0_b-_j-/argv.json": "08845d7649949347781176fde2bf3d7ca75aab23949ba575572043d986e7e740",
            PKG + "/tables/attempts-laterals139/lat_BeamAngleY_1_b-_j-/argv.json": "ddbd0925bfd20a16b3b35dd97ccd75202c070ad0f535ca3b7587b2ab0a5ce9bd",
            PKG + "/tables/attempts-laterals139/lat_MuonResolution_0_b-_j-/argv.json": "6b7404b14e88bd1403c1ae5ffc904303ff93128d8b24bf7795db6cd37dc7ff65",
            PKG + "/tables/attempts-laterals139/lat_MuonResolution_1_b-_j-/argv.json": "f351548ceda70205bccbb23435bd8d099db201a49883fa9bf23d7246d40915a4",
            PKG + "/tables/attempts-laterals139/lat_Muon_Energy_MINERvA_0_b-_j-/argv.json": "ce95ddc52f3a42cdd1ba74d041cb3c34d9bd35fc333839302fdda89fe733bdc9",
            PKG + "/tables/attempts-laterals139/lat_Muon_Energy_MINERvA_1_b-_j-/argv.json": "c216d4ca03f44e0cdfa2c85d5e425cf4ab547d5ecb6613a5150381f1f41bd3c1",
            PKG + "/tables/attempts-laterals139/lat_Muon_Energy_MINOS_0_b-_j-/argv.json": "03ff97c75966218a191e23085093529278c5186aa1cea6b7cdf8ed22582ec99a",
            PKG + "/tables/attempts-laterals139/lat_Muon_Energy_MINOS_1_b-_j-/argv.json": "636d5a89725d8791eb55b3cfa466558459aae0e6870c8cc49ac929acee901ce4",
        },
        "C": "45acc196f8d2a958920ac23849a8020292985428",
        "shas_c": {
            _E + "/inputs-139-rebind-20261216/inputs-139-rebind.json": "13d9e60342559583683e141d5b49a0889965bd31a3f7c2d0fd1fa61d394f80ca",
            _E + "/laterals139-rebind-20261215/tables/rebind139.json": "e5b6dce58ebd77d10e007de1b656ed054fae1ed41567a0fdc44633d68bf80488",
        },
        "extra_scan": (_E + "/inputs-139-rebind-20261216/inputs-139-rebind.json",
                       _E + "/laterals139-rebind-20261215/tables/rebind139.json"),
        "extra_own": ("/pscratch/sd/j/josephrb/ensemble-latredump-20261210b",
                      "/pscratch/sd/j/josephrb/ensemble-latredump-20261210b/main/BeamAngleX_0/ensemble_data.done"),
        "allow": (9, "6342b483e2b66513"),  # (count, fingerprint16) of the class's ALLOW_LIT hits; the director OKs it with the rev-4 sha
    },
    "periods139": {   # rev 4.2: #2283 (head 7e9c7821; periods139 out of PENDING_TABLES)
        "go": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57",   # connect_arrays_a.sh at #2283
        "families": {"debug": ("ensarradbg_p39",),
                     "submit": ("ensarra_first_p39", "ensarra_main_p39", "ensarra_rep_p39"),
                     "fetch": ()},
        "reserve": {"debug": "cpu=0 gpu=0.5 pscratch=17 cfs=0", "submit": "cpu=0 gpu=4.0 pscratch=17 cfs=0",
                    "fetch": "cpu=0 gpu=0 pscratch=0 cfs=0"},
        "pins": ("fence", "manifest"),       # the table carries no receipt pin
        "attempts": "attempts-periods139",   # REBIND139["periods139"]["attempts"] (pinned line below)
        "toks": ("eav139-b3-p3", "eav139-u1b", "ensemble-final-ponly-20261211", "ensemble-rebind139-"),
        # exact run_arrays_a.py lines at M (rstrip; each exactly once)
        "lines": (
            '            "periods139": {"n_members": 33, "writer": "s5p_numerics", "roster_class": "C_PL,5D", "definition": "139",',
            '                           "job_tag": "p39", "n_anchors": 1, "anchor_read_pins": False, "validations": ("periodP",),',
            '                           "per_member_tables": True}}',
            'PENDING_TABLES = ("setA139",)',
            '                 "periods139": ("5b_PA_b-_j-", "5b_PB_b2001_j-", "5b_PC_b3010_j-")}',
            '    "periods139": {"producer": "2c96065956d59b29a1ec0e7c611d52536f92a785",',
            '                   "attempts": f"{PKG}/tables/attempts-periods139",',
            '_PS = "/pscratch/sd/j/josephrb/"',
            '                   "pw": _PS + "ensemble-final-ponly-20261211",',
            '                   "done": _PS + "ensemble-final-ponly-20261211/main/mP/ensemble_data.done",',
        ),
        "shas": {
            PKG + "/login_arrays_a.sh": "d1570705d20e259ee0622c26b7367f232422261b39ddec159097d174c93a953a",
            PKG + "/connect_arrays_a.sh": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57",
            PKG + "/fetch_arrays_a.sh": "df44aff8d3d0196ec1b6f15cfd64bf2456b2f8a93942bc522d60d37c90cc0f16",
            PKG + "/tables/arrays-a-periods139.json": "d11ecd0035251c0322fefffd2bfc1847544fb8d000f28de43a3469101cc17a74",
            PKG + "/tables/rosters/periods-139.tsv": "77e037c90fac3016316409b3c7ccda0d816dc49be36d01f46f4e97ca4f80344c",
            PKG + "/tables/rosters/periods-anchor-139.tsv": "9b7f4e9e16f16d0347b72bb1535056b085124e51d5671c03e60fa6eb3f1d6b87",
            _E + "/laterals139-rebind-20261215/tables/rebind139.json": "e5b6dce58ebd77d10e007de1b656ed054fae1ed41567a0fdc44633d68bf80488",
            _E + "/inputs-139-rebind-20261216/inputs-139-rebind.json": "13d9e60342559583683e141d5b49a0889965bd31a3f7c2d0fd1fa61d394f80ca",
            PKG + "/tables/attempts-periods139/5b_PA_b-_j-/argv.json": "f0436213d45266790e415846b79b3a435cd453ed18815ffee49766793a18e875",
            PKG + "/tables/attempts-periods139/5b_PA_b1001_j-/argv.json": "180313c4cc6af2bbbf0b57edb7d8283c973d2d59e75ce5ba535a8314e058ce56",
            PKG + "/tables/attempts-periods139/5b_PA_b1002_j-/argv.json": "98ef3e61950ba0aeb75a8b593d71bd1121d4cde63507a29c59ef851bc2fed6bd",
            PKG + "/tables/attempts-periods139/5b_PA_b1003_j-/argv.json": "5a7c701902e364ea81b8b3b45cd29240d08c4009360787ba27ba184ead220575",
            PKG + "/tables/attempts-periods139/5b_PA_b1004_j-/argv.json": "a2e90a5a9ebcb59b3754f5da32dce8d21fbd0ed9f6710dfcaa359e7f02c3afea",
            PKG + "/tables/attempts-periods139/5b_PA_b1005_j-/argv.json": "34ad618eb5f9f48ebd7a17c543a0444139a89515a10eceacdd431d50c67db2fa",
            PKG + "/tables/attempts-periods139/5b_PA_b1006_j-/argv.json": "814aa0f02074727fcb9fbe7ea2525c57131b536644186404f64102d9757e7f91",
            PKG + "/tables/attempts-periods139/5b_PA_b1007_j-/argv.json": "bd0ec3cf8c2a8b5de703b83ce4519d8fd8d8365bb8135a73ffdff277ce3a4939",
            PKG + "/tables/attempts-periods139/5b_PA_b1008_j-/argv.json": "a9c8142430299faf34f369e50fda1e1435a383a71acf05378db2f55c6624e752",
            PKG + "/tables/attempts-periods139/5b_PA_b1009_j-/argv.json": "a170a8a70fb7ff9159601b5927b466eb195453d7c06bc5bb9574aec8344d68d3",
            PKG + "/tables/attempts-periods139/5b_PA_b1010_j-/argv.json": "e28db6d659338042b197fc637f83fd1e67250d91e18940d76d6b5921976b38ff",
            PKG + "/tables/attempts-periods139/5b_PB_b-_j-/argv.json": "c3c414450e4a861eac67abe2c54ae3d4a727c58a117a2a381b422d78a748e0b8",
            PKG + "/tables/attempts-periods139/5b_PB_b2001_j-/argv.json": "270f49bb8a3b827bf40cd46415ec4ee4d45aa760ff630fece3e677abbf93b833",
            PKG + "/tables/attempts-periods139/5b_PB_b2002_j-/argv.json": "2517594340ae561b566f12e78904c32b8b6bd3e021a237676bd37656c50f7af2",
            PKG + "/tables/attempts-periods139/5b_PB_b2003_j-/argv.json": "e4ad2a26c992730899e5c6374c4c856f5e1d81cd722c68c8f4178ca100c6c7a3",
            PKG + "/tables/attempts-periods139/5b_PB_b2004_j-/argv.json": "39c57513da1b04d42f78f1fc6e46b56a99aadabdd4357d102c93b59139b05a2e",
            PKG + "/tables/attempts-periods139/5b_PB_b2005_j-/argv.json": "ae3d8f492a6b11824cca340b9264d384da839cd01f8ef90649c9d387a6302be4",
            PKG + "/tables/attempts-periods139/5b_PB_b2006_j-/argv.json": "b6026eba0a8ae30115c96beaf5ad6e6d7782b292e64d6ff0d566f341da46b923",
            PKG + "/tables/attempts-periods139/5b_PB_b2007_j-/argv.json": "97fe7d4f5c67f26faf46cced5330c20de1bda4413a3b2437a8e46620161b183d",
            PKG + "/tables/attempts-periods139/5b_PB_b2008_j-/argv.json": "2a0fe5966bc51ba1baee2e4411d0bc29592d353f065dcbcee556e87d828e62a5",
            PKG + "/tables/attempts-periods139/5b_PB_b2009_j-/argv.json": "7f804a2633f843fbd83de066cb6c5ef327754561d6e39929a716924e1a5050f2",
            PKG + "/tables/attempts-periods139/5b_PB_b2010_j-/argv.json": "c0155edc4e5ee81e5bc110e4ce706ea371742b9d60340e570a96bf5141d6543d",
            PKG + "/tables/attempts-periods139/5b_PC_b-_j-/argv.json": "b944097e08019115a2f892f2603d9ced2a77e7b1ffce10487d9233a59591aba2",
            PKG + "/tables/attempts-periods139/5b_PC_b3001_j-/argv.json": "9e477a890162ea1b1d61bceff3ab44f3bacd7ccea3d4cc616581a2840c0407c8",
            PKG + "/tables/attempts-periods139/5b_PC_b3002_j-/argv.json": "fd6c7041b668bac83627e40a4cb7719ab4023abf2e0edef201edef218a423813",
            PKG + "/tables/attempts-periods139/5b_PC_b3003_j-/argv.json": "7bba2131667d12b783418bd419094807ed90569f3f8e2cb7a1ffdebf3c5f72a2",
            PKG + "/tables/attempts-periods139/5b_PC_b3004_j-/argv.json": "a15f85d488f2944fb799069855404dfe2b662070ac8819614e6c38d85076d8b3",
            PKG + "/tables/attempts-periods139/5b_PC_b3005_j-/argv.json": "ae1e824b541f633519910e455a2ea6a1a14357c39b6fd546554c20ff3b7845ca",
            PKG + "/tables/attempts-periods139/5b_PC_b3006_j-/argv.json": "49d8dfe8f17043778b318b8b85f14995fafdcc655d2fddb7089168c60d30d821",
            PKG + "/tables/attempts-periods139/5b_PC_b3007_j-/argv.json": "47e703bdd923a883ff298e7b15a9df7649ebc3bb3d173219948723f1bdec23d9",
            PKG + "/tables/attempts-periods139/5b_PC_b3008_j-/argv.json": "98de310d05e8f695a89ace298ce8e0d63cf03c307d39d2b077e07aa51c6893dd",
            PKG + "/tables/attempts-periods139/5b_PC_b3009_j-/argv.json": "8e2faab39696f8f6ef3b54b5f2265144c4c1dcfc15be82efef7292670eabc3b9",
            PKG + "/tables/attempts-periods139/5b_PC_b3010_j-/argv.json": "43077cf4ebe5d79b8c0bac6104a0c06803b2cad5c1e9d8671d5ce3bda2ab8dc2",
            PKG + "/tables/attempts-periods139/anchor-5b_ALL_b-_j-/argv.json": "24b289286ed9b707fdde55cd1b890d210418725eceb0c6fc974947c7d197d6ff",
        },
        "vfetch": (_E + "/final-members-20261210/p-only-run/fetch-20261217T235701Z/s.out",   # P's committed p-only fetch (the table's validations.periodP)
                   "150bdd41e7591a2f10b4d3120350afb6a8256756d309c6363628bb38ad295745"),
        "C": "9ae375e854892cbf43f8884b1835acd811a7e386",
        "shas_c": {
            _E + "/laterals139-rebind-20261215/tables/rebind139.json": "e5b6dce58ebd77d10e007de1b656ed054fae1ed41567a0fdc44633d68bf80488",
            _E + "/inputs-139-rebind-20261216/inputs-139-rebind.json": "13d9e60342559583683e141d5b49a0889965bd31a3f7c2d0fd1fa61d394f80ca",
        },
        "extra_scan": (_E + "/inputs-139-rebind-20261216/inputs-139-rebind.json",
                       _E + "/laterals139-rebind-20261215/tables/rebind139.json"),
        "extra_own": ("/pscratch/sd/j/josephrb/ensemble-final-ponly-20261211",
                      "/pscratch/sd/j/josephrb/ensemble-final-ponly-20261211/main/mP/ensemble_data.done"),
        "allow": ALLOW_P139,   # measured at H by the rev-4.2 trial; the director OKs it with the rev-4.2 sha
        "overlap": ("cresp135", "cresp139"),   # 3c: the anchor reads U-B (eav139-u1b) like cresp139
    },
}
WINDOW_CFG = {   # rev 4.2: per (class, window) overrides of CFG; laterals139 SUBMIT (rev 4.3.3: and DEBUG and FETCH) runs at the #2283 merge
    ("laterals139", "submit"): {
        "go": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57",   # connect_arrays_a.sh at #2283
        "shas": {PKG + "/login_arrays_a.sh": "d1570705d20e259ee0622c26b7367f232422261b39ddec159097d174c93a953a",
                 PKG + "/connect_arrays_a.sh": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57"},
        "lines": {'PENDING_TABLES = ("setA139", "periods139")': 'PENDING_TABLES = ("setA139",)'},   # #2283 drops periods139 from PENDING_TABLES
    },
    ("laterals139", "debug"): {   # rev 4.3.3 (DIR-GO-ARRAYSA139-DEBUG-20261218): the laterals139 DEBUG re-smoke runs at #2283 too,
        # the submit override byte for byte (a debug receipt at b3b26efb is not a PASS at M 68273e62: the 09:36Z preflight STOP)
        "go": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57",   # connect_arrays_a.sh at #2283
        "shas": {PKG + "/login_arrays_a.sh": "d1570705d20e259ee0622c26b7367f232422261b39ddec159097d174c93a953a",
                 PKG + "/connect_arrays_a.sh": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57"},
        "lines": {'PENDING_TABLES = ("setA139", "periods139")': 'PENDING_TABLES = ("setA139",)'},   # #2283 drops periods139 from PENDING_TABLES
    },
    ("laterals139", "fetch"): {   # rev 4.3.3: and its FETCH (the debug re-smoke's fetch runs at the same M), the same override,
        # the submit override byte for byte (a debug receipt at b3b26efb is not a PASS at M 68273e62: the 09:36Z preflight STOP)
        "go": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57",   # connect_arrays_a.sh at #2283
        "shas": {PKG + "/login_arrays_a.sh": "d1570705d20e259ee0622c26b7367f232422261b39ddec159097d174c93a953a",
                 PKG + "/connect_arrays_a.sh": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57"},
        "lines": {'PENDING_TABLES = ("setA139", "periods139")': 'PENDING_TABLES = ("setA139",)'},   # #2283 drops periods139 from PENDING_TABLES
    },
}
REBIND_SIBS = ("laterals139", "periods139")   # rev 4.2.1: the classes sharing the rebind139 read root


def table_rpaths(t):
    """rev 4.2.1: every absolute path a class table reads: member/anchor reads and read_pins keys, absolute producer_argv
    values, references, --input-root values of member/anchor/table-step cmds, the table's input_roots and staging_root,
    and validation done markers."""
    out = set(t.get("input_roots") or []) | ({t["staging_root"]} if t.get("staging_root") else set())
    ta = t.get("anchors")
    rows = list(t.get("members") or []) + (list(ta.get("members") or []) if isinstance(ta, dict) else []) + \
        list(t.get("tables") or [])
    for m in rows:
        if not isinstance(m, dict):
            continue
        out |= {x for x in (m.get("reads") or {})} | {x for x in (m.get("read_pins") or {})}
        out |= {x for x in (m.get("producer_argv") or []) if isinstance(x, str) and x.startswith("/")}
        if isinstance(m.get("reference"), str):
            out.add(m["reference"])
        cm = [x for x in (m.get("cmd") or []) if isinstance(x, str)]
        out |= {cm[i + 1] for i in range(len(cm) - 1) if cm[i] == "--input-root"}
    for v in (t.get("validations") or {}).values():
        if isinstance(v, dict) and isinstance(v.get("done"), str):
            out.add(v["done"])
    return {x for x in out if isinstance(x, str) and x.startswith("/")}


NAME_RE_EXACT = r"NAME_RE='^ensarra(dbg|_(first|main|rep))_(uni|see|u39|cre|set|c39|a39|l39|p39)$'"
RCMD_EXACT = {"debug": 'RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M debug $CLS" ;;',
              "submit": 'RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M submit $CLS $REC" ;;',
              "fetch": 'RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch $PWN" ;;'}
WINDOW_PASSES = {"debug": ("debug",), "submit": ("first", "main", "repeat"), "fetch": ()}
NAMES_EXACT = 'if [ "$MODE" = debug ]; then NAMES=("${J}dbg_$TAG"); else NAMES=("${J}_first_$TAG" "${J}_main_$TAG" "${J}_rep_$TAG"); fi'
USER_ROOTS = ("/pscratch/sd/j/josephrb", "/global/cfs/cdirs/m3246/josephrb", "/global/homes/j/josephrb",
              "/home/j/josephrb")
SHELLS = ("login_arrays_a.sh", "fetch_arrays_a.sh", "connect_arrays_a.sh", "sbatch_arrays_a.sh")
LIT = re.compile(r"(/(?:pscratch|global|dvs_ro|home/j)[A-Za-z0-9._+/-]*)")
FENCED = "/home/agent/.cov2d/fenced-jobs.tsv"
LEDGER = "/home/agent/.cov2d/window-ledger.tsv"
RERUN_M = "7301ac57cea3cf137440b334c83d7453fadbb839"
RERUN_PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209"
RERUN_FAMS = ("ensll5d_rerun_first", "ensll5d_rerun_main", "ensll5d_rerun_repeat")
# rev 4.1: maps for other live families (row ported verbatim from fence_f1copy_fleet rev 2.1, 49dbfb2f)
MAPS = [
    ("FINALP", r"enspilotf(sp|o)_(main|repeat)", "9c6d41d925a720be222ed22503e3ec1559b7f700",
     [PKG.rsplit("/", 1)[0] + "/final-members-20261210", PKG.rsplit("/", 1)[0] + "/pilot-c-20261209"]),
]
TESTPFX = ("test_", "mutants_", "plants_")   # mapped-package files the MAPS scan skips (never run in a job)
# DIR-RULING-ARRAYSA-ALLOWLIT-20261216 (rev 2): NERSC literals that hit vs the 36 are allowed when EVERY file naming
# them is one of these two BOUND blobs at exactly this sha (make_pilot_tables.ORIG_* = keys of its STAGED map, imported
# offline by make_arrays_a_tables.py only; ess_capture.SHARED = its main()'s inputs); G1-G5 (section 3b) bound their use
ALLOW_LIT = {
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/make_pilot_tables.py": "7c1b94e542d08f12be435906165a06c4a33cf0aa6fb2aa3542b1609d5ddb4967",
    "nd-unfolding/ess_e/ess_capture.py": "4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da",
}
NAMED = {}   # atime-named file -> the deep candidates it may name (a director ruling each)
NAMED_CLS = {   # rev 4.1: NAMED entries of one class only (another class's window would see them stale)
    # rev 4.3: DIR-RULING-SEEDS-NAMED-ATIME-1218 extends DIR-RULING-FINALP-ATIME-LL5D-20261216 to seeds, for exactly these
    # three closed LL5D pilot-part atime records (A: NPZ + roots; B: NPZ + BKG + roots), resolved from the table at run time
    "seeds": {
        _E + "/ll5d-pilot-part-20261210/read-codex-school2-12-atime/prompt.txt": "SEEDS_NAMED_A",
        _E + "/ll5d-pilot-part-20261210/read-codex-school2-13-atime-last/report.txt": "SEEDS_NAMED_A",
        _E + "/ll5d-pilot-part-run-20261211/fetch-atimeread-20261211T231519Z/s.out": "SEEDS_NAMED_B",
    },
    "laterals139": {
        # DIR-RULING-ARRAYSA-R4-NAMED-20261217 (reliance check clean): the ll5d-pilot-part atimeread s.out names the
        # latredump validation PW root (10 lines; the done marker 0x); the root is CFG extra_own[0], never a literal here
        "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-run-20261211/fetch-atimeread-20261211T231519Z/s.out": [CFG["laterals139"]["extra_own"][0]],
    },
}
RULED = {}   # atime-named file -> (the only candidate it may name, the ruling id)

findings = []


def bad(msg):
    findings.append(msg)
    print("GATE:", msg)


def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, check=True).stdout


def gtxt(*a):
    return git(*a).decode()


def read_local(p):
    with open(p, "rb") as fh:
        return fh.read()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def under(a, b):
    return a != b and a.startswith(b.rstrip("/") + "/")


def rel(prot, cands):
    out = []
    for c in cands:
        for q in prot:
            if c == q:
                out.append(("EQUAL", c, q))
            elif under(c, q):
                out.append(("UNDER", c, q))
            elif under(q, c):
                out.append(("ABOVE", c, q))
    return out


# --- plant hooks


def not_root_above(rows):
    """ABOVE rows whose candidate is a user root or above one are expected (O_PATH ancestors)."""
    return [r for r in rows if not (r[0] == "ABOVE" and any(r[1] == u or under(u, r[1]) for u in USER_ROOTS))]


EVW = "nd-unfolding/evw5d/evw5d.py"
ESS = "nd-unfolding/ess_e/ess_capture.py"
MPT_BASE = "make_pilot_tables"
MODALIAS = {"evw", "evw5d", "ess", "ess_capture"}
BAD_ATTRS = {"run", "main", "stage"}
LOADERS = {"import_module", "__import__", "spec_from_loader", "spec_from_file_location", "find_spec", "SourceFileLoader",
           "load_source"}


def _strs(tree):
    """Every string constant in the tree (f-string parts included) but docstrings (comments are not in the AST)."""
    doc = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body and \
                isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            doc.add(id(n.body[0].value))
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc]


def e_set(M, PKG, gtxt, bound, bad):
    """E: the AST import closure of run_arrays_a.py, plus every repo .py an E file names by its full repo path in a
    string constant (a launch literal; docstrings and comments excluded), plus their closures, plus evw5d -> ess_capture
    (evw5d._load_ess). Imports resolve by basename, a BOUND path first; several non-BOUND candidates -> all of them
    join E (over-inclusion only widens the scan)."""
    allpy = [p for p in gtxt("ls-tree", "-r", "--name-only", M).split() if p.endswith(".py")]
    bybase = {}
    for p in allpy:
        bybase.setdefault(p.rsplit("/", 1)[-1][:-3], []).append(p)
    srcs, trees, launch, amb, q = {}, {}, {}, set(), [PKG + "/run_arrays_a.py"]
    while q:
        p = q.pop()
        if p in srcs:
            continue
        srcs[p] = gtxt("show", "%s:%s" % (M, p))
        try:
            trees[p] = ast.parse(srcs[p])
        except SyntaxError as e:
            bad("3b. an E file does not parse: %s (%s)" % (p, e.msg))
            continue
        names = set()
        for n in ast.walk(trees[p]):
            if isinstance(n, ast.Import):
                names |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                names.add(n.module.split(".")[0])
        for x in sorted(names):
            c = bybase.get(x, [])
            cb = [y for y in c if y in bound] or c
            if len(cb) == 1:
                q.append(cb[0])
            elif len(cb) > 1:
                amb.add(x)
                q.extend(cb)
        lits = [v for v in _strs(trees[p]) if ".py" in v]
        for y in allpy:
            if y != p and any(y in v for v in lits):
                launch.setdefault(y, set()).add(p.rsplit("/", 1)[-1])
                q.append(y)
        if p == EVW:
            q.append(ESS)
    print("3b. E: imports resolving to several non-BOUND repo files (all joined E): %s" % sorted(amb))
    return srcs, trees, launch


def _alias_expr(n, aliases):
    return (isinstance(n, ast.Name) and n.id in aliases) or (isinstance(n, ast.Attribute) and n.attr in MODALIAS)


def _shared_nodes(n):
    return [x for x in ast.walk(n) if (isinstance(x, ast.Name) and x.id == "SHARED")
            or (isinstance(x, ast.Attribute) and x.attr == "SHARED")]


def _top_funcs(tree):
    """{id(node): top-level function name} for every node under a top-level def."""
    own = {}
    for f in tree.body:
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for x in ast.walk(f):
                own[id(x)] = f.name
    return own


def e_gates(M, gtxt, srcs, trees, launch, bound, sha, bad):
    short = lambda p: p.rsplit("/", 1)[-1]
    # G1: make_pilot_tables is not in E (no E file imports it, no launch literal names it)
    g1 = sorted(p for p in srcs if short(p) == MPT_BASE + ".py")
    print("3b. E: %d files (%d by launch literal: %s)" % (len(srcs), len(launch), sorted(short(x) for x in launch)))
    if g1:
        bad("3b. G1: make_pilot_tables.py is in E (imported or launched): %s" % [launch.get(x) for x in g1])
    # G2: the only E file that imports or loads ess_capture is evw5d.py at its BOUND sha
    loaders = set()
    for p, t in trees.items():
        if p == ESS:
            continue
        for n in ast.walk(t):
            hit = (isinstance(n, ast.Import) and any(a.name.split(".")[0] == "ess_capture" for a in n.names)) or \
                  (isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] == "ess_capture")
            if isinstance(n, ast.Call):
                fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                if fn in LOADERS and any(isinstance(c, ast.Constant) and isinstance(c.value, str) and "ess_capture" in c.value
                                         for a in n.args for c in ast.walk(a)):
                    hit = True
            if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Attribute) and n.value.attr == "modules" and \
                    isinstance(n.ctx, ast.Store) and any(isinstance(c, ast.Constant) and c.value == "ess_capture" for c in ast.walk(n.slice)):
                hit = True
            if hit:
                loaders.add(p)
    evw_ok = bound.get(EVW) == sha(gtxt("show", "%s:%s" % (M, EVW)).encode()) if EVW in srcs else False
    print("3b. G2: E files importing/loading ess_capture: %s; evw5d.py at its BOUND sha: %s" % (sorted(short(x) for x in loaders), evw_ok))
    if loaders - {EVW} or (EVW in loaders and not evw_ok):
        bad("3b. G2: ess_capture imported/loaded by %s (only evw5d.py at its BOUND sha may)" % sorted(short(x) for x in loaders))
    # G3: SHARED nodes only in ess_capture.py and evw5d.py (there only in accepted/run/main); no E file calls run/main/stage
    # on the evw5d or ess_capture module, directly, via getattr/vars/__dict__, or by from-import; neither is launched
    g3 = []
    for p, t in trees.items():
        if p == ESS:
            continue
        own = _top_funcs(t) if p == EVW else {}
        exempt = lambda n: p == EVW and own.get(id(n)) in ("run", "main")
        aliases = set(MODALIAS)
        for n in ast.walk(t):
            if isinstance(n, ast.Import):
                aliases |= {a.asname or a.name for a in n.names if a.name.split(".")[0] in ("evw5d", "ess_capture")}
            if isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] in ("evw5d", "ess_capture"):
                for a in n.names:
                    if a.name in BAD_ATTRS | {"SHARED", "*"}:
                        g3.append("%s: from %s import %s" % (short(p), n.module, a.name))
                    elif a.name == "ess":
                        aliases.add(a.asname or a.name)
        for x in _shared_nodes(t):
            if p != EVW or own.get(id(x)) not in ("accepted", "run", "main"):
                g3.append("%s:%d SHARED" % (short(p), x.lineno))
        for n in ast.walk(t):
            if exempt(n):
                continue
            if isinstance(n, ast.Call):
                f = n.func
                if isinstance(f, ast.Attribute) and f.attr in BAD_ATTRS and _alias_expr(f.value, aliases):
                    g3.append("%s:%d call .%s" % (short(p), n.lineno, f.attr))
                if isinstance(f, ast.Name) and f.id in ("getattr", "vars", "hasattr", "setattr") and n.args and _alias_expr(n.args[0], aliases):
                    a1 = n.args[1] if len(n.args) > 1 else None
                    if f.id == "vars" or not (isinstance(a1, ast.Constant) and isinstance(a1.value, str)) or a1.value in BAD_ATTRS | {"SHARED"}:
                        g3.append("%s:%d %s(%s)" % (short(p), n.lineno, f.id, ast.unparse(a1) if a1 is not None else ""))
            if isinstance(n, ast.Attribute) and n.attr == "__dict__" and _alias_expr(n.value, aliases):
                g3.append("%s:%d .__dict__" % (short(p), n.lineno))
    for y in (EVW, ESS):
        by = sorted(launch.get(y, set()) - ({short(EVW)} if y == ESS else set()))
        if by:
            g3.append("%s named by full path (a launch literal) in %s" % (short(y), by))
    print("3b. G3: SHARED/run/main/stage uses outside evw5d accepted/run/main: %d" % len(g3))
    if g3:
        bad("3b. G3: %d use(s): %s" % (len(g3), g3[:4]))
    # G4: ess_capture's module level: docstring, imports, assignments, def/class, if __name__ == "__main__"; SHARED
    # stored once at module level and Load-used only inside main()
    g4 = []
    if ESS not in trees:
        g4.append("ess_capture.py not in E (evw5d not in E?)")
    else:
        t = trees[ESS]
        for k, n in enumerate(t.body):
            if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(n, (ast.Assign, ast.AnnAssign)):
                if any(isinstance(x, ast.Call) for x in ast.walk(n)) and _shared_nodes(n.value if n.value is not None else n):
                    g4.append("line %d: a module-level call on SHARED" % n.lineno)
                continue
            if k == 0 and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                continue
            if isinstance(n, ast.If) and ast.unparse(n.test) in ("__name__ == '__main__'", '__name__ == "__main__"'):
                continue
            g4.append("line %d: module-level %s" % (n.lineno, type(n).__name__))
        own = _top_funcs(t)
        stores = [x for x in ast.walk(t) if isinstance(x, ast.Name) and x.id == "SHARED" and isinstance(x.ctx, ast.Store)]
        if len(stores) != 1 or own.get(id(stores[0])):
            g4.append("SHARED is stored %d time(s), not once at module level" % len(stores))
        for x in ast.walk(t):
            if isinstance(x, ast.Name) and x.id == "SHARED" and isinstance(x.ctx, ast.Load) and own.get(id(x)) != "main":
                g4.append("line %d: SHARED used outside main()" % x.lineno)
    print("3b. G4: ess_capture module-level/SHARED findings: %d" % len(g4))
    if g4:
        bad("3b. G4: %d: %s" % (len(g4), g4[:4]))
    # G5: inside evw5d.accepted(), no call takes a SHARED-derived argument but all()/any() (the digest compare)
    g5 = []
    acc = [f for f in trees.get(EVW, ast.Module(body=[])).body if isinstance(f, ast.FunctionDef) and f.name == "accepted"]
    if EVW in trees and len(acc) != 1:
        g5.append("evw5d.accepted() is not one top-level def (%d)" % len(acc))
    for f in acc:
        for n in ast.walk(f):
            if isinstance(n, ast.Call) and any(_shared_nodes(a) for a in list(n.args) + [k.value for k in n.keywords]):
                if not (isinstance(n.func, ast.Name) and n.func.id in ("all", "any")):
                    g5.append("line %d: %s(...) takes SHARED" % (n.lineno, ast.unparse(n.func)))
    print("3b. G5: calls in evw5d.accepted() taking SHARED other than all/any: %d" % len(g5))
    if g5:
        bad("3b. G5: %d: %s" % (len(g5), g5[:4]))


def main(argv):
    global CLS, WINDOW
    if not argv or not re.fullmatch(r"[0-9a-f]{40}", argv[0]):
        sys.stderr.write(__doc__)
        return 2
    opts, seen = list(argv[1:]), set()
    while opts:
        if len(opts) >= 2 and opts[0] == "--class" and opts[1] in CFG and "c" not in seen:
            CLS, opts = opts[1], opts[2:]
            seen.add("c")
        elif len(opts) >= 2 and opts[0] == "--window" and opts[1] in RCMD_EXACT and "w" not in seen:
            WINDOW, opts = opts[1], opts[2:]
            seen.add("w")
        else:
            sys.stderr.write(__doc__)
            return 2
    cfg = CFG[CLS]
    ov = WINDOW_CFG.get((CLS, WINDOW))
    if ov:   # rev 4.2: every overridden blob pin and line must exist in the class's CFG (fail closed)
        if not set(ov["shas"]) <= set(cfg["shas"]) or any(cfg["lines"].count(a) != 1 for a in ov["lines"]):
            raise KeyError("WINDOW_CFG %s/%s names a pin or line the class's CFG lacks" % (CLS, WINDOW))
        cfg = dict(cfg, go=ov["go"], shas={**cfg["shas"], **ov["shas"]},
                   lines=tuple(ov["lines"].get(x, x) for x in cfg["lines"]))
    if WINDOW not in cfg["families"]:
        sys.stderr.write("class %s has no %s window in this fence\n" % (CLS, WINDOW))
        return 2
    GO_SHA = cfg["go"]
    FAMILIES = tuple(cfg["families"][WINDOW])
    M = gtxt("rev-parse", "--verify", argv[0] + "^{commit}").strip()
    raw = read_local(PROT_FILE)
    prot = [l.strip() for l in raw.decode().splitlines() if l.strip()]
    if not sha(raw).startswith(PROT_SHA) or len(prot) != 36 or len(set(prot)) != 36:
        bad("prot.txt is not the 36 at %s… (%s, %d lines)" % (PROT_SHA, sha(raw)[:16], len(prot)))
        return finish()
    # the union of cov2d_protected_paths at M (computed first: safe() masks any hit, rev 2)
    files = gtxt("grep", "-l", "cov2d_protected_paths", M, "--", "*.json").split()
    union, unparsed = set(), []

    def uw(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "cov2d_protected_paths" and isinstance(v, list):
                    union.update(x for x in v if isinstance(x, str) and x.startswith("/"))
                uw(v)
        elif isinstance(o, list):
            for v in o:
                uw(v)
    for fn in files:
        try:
            uw(json.loads(gtxt("show", fn)))
        except ValueError:
            unparsed.append(fn)
    allp = sorted(set(prot) | union)

    def safe(x):
        return "<PROTECTED-HIT>" if not_root_above(rel(allp, [x])) else x

    def kinds(rows):
        k = {}
        for r in rows:
            k[r[0]] = k.get(r[0], 0) + 1
        return k
    show = lambda f: gtxt("show", "%s:%s/%s" % (M, PKG, f))
    showb = lambda f: git("show", "%s:%s/%s" % (M, PKG, f))
    print("M", M, "| class", CLS, "| window", WINDOW, "| FAMILIES", ",".join(FAMILIES) or "-", "| prot.txt", PROT_SHA, "(36)")
    if cfg.get("reserve"):
        print("   the window's reserve (for the guard call, INFO):", cfg["reserve"][WINDOW])
    if ov:
        print("   WINDOW_CFG override (rev 4.2): go %s, %d blob pin(s), %d line(s)" % (ov["go"][:8], len(ov["shas"]), len(ov["lines"])))

    # ---------------- 0. pins at M
    if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", M, "origin/main"]).returncode != 0:
        bad("0. M is not on origin/main")
    con = showb("connect_arrays_a.sh")
    if sha(con) != GO_SHA:
        bad("0. connect_arrays_a.sh at M is %s, not the GO's %s" % (sha(con), GO_SHA))
    cs = con.decode()
    for var, f in (("SL_SHA", "login_arrays_a.sh"), ("SF_SHA", "fetch_arrays_a.sh")):
        pin = re.findall(r"^%s=([0-9a-f]{64})$" % var, cs, re.M)
        if pin != [sha(showb(f))]:
            bad("0. the launcher's %s %s is not %s at M (%s)" % (var, pin, f, sha(showb(f))))
    if cs.count(RCMD_EXACT[WINDOW]) != 1:
        bad("0. the launcher's %s RCMD is not exactly %s" % (WINDOW, RCMD_EXACT[WINDOW]))
    cre = re.findall(r'\[\[ "\$CLS" =~ \^\(([A-Za-z0-9|]+)\)\$ \]\]', cs)
    if not cre or len(set(cre)) != 1 or CLS not in cre[0].split("|"):
        bad("0. the launcher's class regex copies are not all identical and admitting %s: %s" % (CLS, cre))
    print("0. launcher %s = GO; SL/SF pins = login/fetch at M; %s RCMD exact; class regex %s" % (sha(con)[:8], WINDOW, cre))

    # ---------------- 0b. the class's exact run_arrays_a.py lines and blob shas (rev 4)
    rs0 = [l.rstrip() for l in show("run_arrays_a.py").splitlines()]
    nl = 0
    for ln in cfg["lines"]:
        k = rs0.count(ln)
        if k != 1:
            bad("0b. run_arrays_a.py line not exactly once at M (%d): %s" % (k, ln.strip()[:90]))
        nl += k == 1
    if cfg["lines"]:
        psv = re.findall(r'^_PS = "(/[^"]+/)"$', "\n".join(rs0), re.M)
        pwd = [re.findall(r'^ +"%s": _PS \+ "([^"]+)",$' % k, "\n".join(l for l in cfg["lines"]), re.M) for k in ("pw", "done")]
        want_own = tuple(psv[0] + x[0] for x in pwd) if len(psv) == 1 and all(len(x) == 1 for x in pwd) else None
        if want_own != tuple(cfg["extra_own"]):
            bad("0b. extra_own is not _PS + the pinned pw/done lines")
    hs = 0
    if cfg.get("vfetch"):   # rev 4.2: the validation fetch is a blob pin at M too
        cfg = dict(cfg, shas={**cfg["shas"], cfg["vfetch"][0]: cfg["vfetch"][1]})
    for pth, h in sorted(cfg["shas"].items()):
        try:
            got = sha(git("show", "%s:%s" % (M, pth)))
        except subprocess.CalledProcessError:
            got = None
        if got != h:
            bad("0b. %s at M is %s, not its pin %s" % (pth.rsplit("/", 2)[-2] + "/" + pth.rsplit("/", 1)[-1], got and got[:16], h[:16]))
        else:
            hs += 1
    hc = 0
    if cfg["C"]:
        if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", cfg["C"], M]).returncode != 0:
            bad("0b. the class's table commit C %s is not an ancestor of M" % cfg["C"][:8])
        for pth, h in sorted(cfg["shas_c"].items()):
            try:
                got = sha(git("show", "%s:%s" % (cfg["C"], pth)))
            except subprocess.CalledProcessError:
                got = None
            if got != h:
                bad("0b. %s at C is %s, not its pin %s" % (pth.rsplit("/", 1)[-1], got and got[:16], h[:16]))
            else:
                hc += 1
    print("0b. class lines exact: %d/%d; blob pins at M: %d/%d; at C %s: %d/%d" % (
        nl, len(cfg["lines"]), hs, len(cfg["shas"]), (cfg["C"] or "-")[:8], hc, len(cfg["shas_c"])))

    login = show("login_arrays_a.sh")
    tname = "arrays-a-%s.json" % CLS
    tbytes = showb("tables/" + tname)
    wt = tempfile.mkdtemp(prefix="faawt-", dir=os.path.dirname(os.path.abspath(__file__)))
    wtp = os.path.join(wt, "wt")
    try:
        subprocess.run(["git", "-C", REPO, "worktree", "add", "--detach", wtp, M], capture_output=True, check=True)
        r = subprocess.run([PY, "-I", "-B", os.path.join(wtp, PKG, "fill_arrays_a_pins.py"), "--check"],
                           cwd=wtp, capture_output=True, text=True)
        print("0. fill_arrays_a_pins.py --check at M: rc %d | %s" % (r.returncode, (r.stdout + r.stderr).strip()[-160:]))
        if r.returncode != 0:
            bad("0. fill_arrays_a_pins.py --check fails at M")

        # ---------------- 1. the class table
        t = json.loads(tbytes)
        sums = {l.split()[1]: l.split()[0] for l in show("tables/SHA256SUMS").splitlines() if l.strip()}
        if sums.get(tname) != sha(tbytes):
            bad("1. %s at M is %s, not its SHA256SUMS line %s" % (tname, sha(tbytes)[:16], sums.get(tname)))
        blk = re.search(r"^# --- BOUND.*?\n(.*?)^# --- end BOUND", login, re.S | re.M)
        brows = re.findall(r"^([0-9a-f]{64})  (\S+)$", blk.group(1), re.M) if blk else []
        if [h for h, p in brows if p == "%s/tables/%s" % (PKG, tname)] != [sha(tbytes)]:
            bad("1. the login's BOUND row for %s is not its sha at M" % tname)
        pl = re.findall(r'^if \[ "\$CLS" = %s \]; then PRODUCER=([0-9a-f]{40}); fi' % CLS, login, re.M)
        if pl != [t.get("producer_commit")]:
            bad("1. the login's PRODUCER for %s %s is not the table's producer_commit %s" % (CLS, pl, t.get("producer_commit")))
        if t.get("class") != CLS:
            bad("1. the table's class is %s" % t.get("class"))
        if cfg.get("vfetch"):   # rev 4.2: the table records exactly the pinned validation fetch
            tv = [(v.get("fetch"), v.get("fetch_sha256")) for v in (t.get("validations") or {}).values() if isinstance(v, dict)]
            print("1. validation fetch pinned %s… ; the table's: %d record(s), equal %s" % (
                cfg["vfetch"][1][:8], len(tv), tv == [tuple(cfg["vfetch"])]))
            if tv != [tuple(cfg["vfetch"])]:
                bad("1. the table's validation fetch is not the pinned %s" % cfg["vfetch"][1][:16])
        out = os.path.join(wt, "regen")
        r = subprocess.run([PY, "-I", "-B", os.path.join(wtp, PKG, "make_arrays_a_tables.py"), "--class", CLS,
                            "--repo", wtp, "--commit", str(t.get("commit")), "--producer", str(t.get("producer_commit")),
                            "--out", out] + (["--validation-fetch", "%s:%s" % tuple(cfg["vfetch"])] if cfg.get("vfetch") else []),
                           cwd=wtp, capture_output=True, text=True)
        g = os.path.join(out, tname)
        gb = open(g, "rb").read() if r.returncode == 0 and os.path.isfile(g) else None
        print("1. table regen --class %s --commit %s --producer %s: rc %d, %s" % (
            CLS, str(t.get("commit"))[:8], str(t.get("producer_commit"))[:8], r.returncode,
            "byte-equal" if gb == tbytes else "DIFFERS/absent | %s" % (r.stdout + r.stderr).strip()[-200:]))
        if gb != tbytes:
            bad("1. the regenerated %s is not the committed bytes" % tname)
    finally:
        subprocess.run(["git", "-C", REPO, "worktree", "remove", "--force", wtp], capture_output=True)
        shutil.rmtree(wt, ignore_errors=True)
        subprocess.run(["git", "-C", REPO, "worktree", "prune"], capture_output=True)

    tpaths, tstr = set(), []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(k, str):
                    tstr.append(k)
                    if k.startswith("/"):
                        tpaths.add(k)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            tstr.append(o)
            if o.startswith("/") and "\n" not in o:
                tpaths.add(o)
            for m in LIT.findall(o):
                tpaths.add(m.rstrip("/."))
    walk(t)
    tpaths = {p for p in tpaths if LIT.fullmatch(p)}
    print("1. absolute NERSC paths in the table: %d" % len(tpaths))
    for p in sorted(tpaths):
        print("   ", safe(p))
    th = not_root_above(rel(prot, sorted(tpaths)))
    if th:
        bad("1. table path hits vs the 36: %d %s" % (len(th), kinds(th)))
    tape = sorted({s for s in tstr if re.search(r"(^|/)\.tape(/|$)", s)})
    if tape:
        bad("1. the table names a .tape component (blinding): %s" % tape[:3])
    reads = sorted({p for m in t.get("members", []) for p in (m.get("reads") or {})})
    if CLS == "seeds":   # rev 4.3: seeds members name their reads as reads_receipted (lstat size + mtime_ns) and read_pins
        reads = sorted(set(reads) | {p for m in t.get("members", []) for k in ("reads_receipted", "read_pins")
                                     for p in (m.get(k) or {}) if isinstance(p, str)})
    roots = sorted(set(t.get("input_roots") or []) | ({t["staging_root"]} if t.get("staging_root") else set()))
    print("1. member reads %d; input/staging roots %s" % (len(reads), [safe(x) for x in roots]))
    # rev 4.2: the table's anchors (run_arrays_a.CLASSES[CLS] n_anchors) read and root like members
    ent1 = re.findall(r'"%s": \{([^{}]*)\}' % CLS, show("run_arrays_a.py"))
    nan = re.findall(r'"n_anchors": ([0-9]+)', ent1[0]) if len(ent1) == 1 else []
    nanch = int(nan[0]) if len(nan) == 1 else 0
    ta = t.get("anchors")
    am = ta.get("members") if isinstance(ta, dict) else ([] if ta is None else None)
    if not isinstance(am, list) or not all(isinstance(a, dict) for a in am) or len(am) != nanch:
        bad("1. the table's anchors are not run_arrays_a's n_anchors=%d member dict(s): %s" % (
            nanch, len(am) if isinstance(am, list) else type(am).__name__))
        am = [a for a in am if isinstance(a, dict)] if isinstance(am, list) else []
    areads, aroots = set(), set()
    for a in am:
        pa = [x for x in (a.get("producer_argv") or []) if isinstance(x, str)]
        cm = [x for x in (a.get("cmd") or []) if isinstance(x, str)]
        ar = {x for x in pa if x.startswith("/")} | {x for x in (a.get("reads") or {})} | \
            {x for x in (a.get("read_pins") or {})} | ({a["reference"]} if isinstance(a.get("reference"), str) else set())
        ro = {cm[i + 1] for i in range(len(cm) - 1) if cm[i] == "--input-root"}
        if not ar or not ro:
            bad("1. anchor %s yields no read or no input root" % a.get("name"))
        areads |= ar
        aroots |= ro
    if am or nanch:
        print("1. anchors %d (n_anchors %d): reads %d %s; input roots %d %s" % (
            len(am), nanch, len(areads), [safe(x) for x in sorted(areads)], len(aroots), [safe(x) for x in sorted(aroots)]))
    reads, roots = sorted(set(reads) | areads), sorted(set(roots) | aroots)

    # ---------------- 2. shell literals and built roots
    env = {}
    for f in SHELLS:
        for k, v in re.findall(r"^(P|PY|PYL)=(\S+)", show(f), re.M):
            env.setdefault(k, {})[f] = v
    for k in sorted(env):
        print("2. %-4s %s" % (k, "; ".join("%s=%s" % (f, safe(v)) for f, v in sorted(env[k].items()))))
    p = env.get("P", {}).get("login_arrays_a.sh", "")
    if p != "/pscratch/sd/j/josephrb":
        bad("2. login_arrays_a.sh P= is not /pscratch/sd/j/josephrb (%s)" % safe(p))
    pwline = 'if [ "$MODE" = debug ]; then PW=$P/ensemble-debug-arraysa-$CLS-$TS; else PW=$P/ensemble-arraysa-$CLS-$TS; fi'
    if login.count(pwline) != 1:
        bad("2. the login does not build PW exactly once as %s" % pwline)
    built = [p + "/ensemble-debug-arraysa-%s-UTC" % CLS, p + "/ensemble-arraysa-%s-UTC" % CLS] + \
        [v for k in ("PY", "PYL") for v in env.get(k, {}).values() if v.startswith("/")]
    print("   built:", [safe(x) for x in built])
    bh = not_root_above(rel(prot, built))
    if bh:
        bad("2. built path hits vs the 36: %d %s" % (len(bh), kinds(bh)))

    # ---------------- 3. code literals and ancestors
    names = gtxt("ls-tree", "-r", "--name-only", M, PKG + "/").split()
    ent = re.findall(r'"%s": \{([^{}]*)\}' % CLS, show("run_arrays_a.py"))
    if cfg["attempts"] is None:
        att = re.findall(r'"attempts": "([A-Za-z0-9-]+)"', ent[0]) if len(ent) == 1 else []
        if CLS == "seeds" and len(ent) == 1 and '"attempts"' not in ent[0]:   # rev 4.3: run_arrays_a's spec.get('attempts', 'attempts')
            att = ["attempts"]
    else:   # rev 4: a REBIND139 class's attempts dir (its line is pinned in 0b); CLASSES must not name another
        att = [cfg["attempts"]] if len(ent) == 1 and '"attempts"' not in ent[0] else []
    adir = "%s/tables/%s/" % (PKG, att[0]) if len(att) == 1 else None
    adir_names = None   # rev 4.3: seeds narrows the shared attempts dir to its own member dirs
    if adir is None or not any(n.startswith(adir) for n in names):
        bad("3. the class's attempts dir (run_arrays_a.CLASSES[%s][\"attempts\"] %s) is not one dir at M" % (CLS, att))
    elif CLS == "seeds":   # rev 4.3: the shared dir; seeds' scope is exactly <member>/argv.json for each table member
        mn = sorted({m.get("name") for m in t.get("members", []) if isinstance(m, dict)})
        af = sorted(n for n in names if n.startswith(adir) and n[len(adir):].split("/")[0] in mn)
        print("3. attempts dir attempts (shared; the driver's default): %d files under the %d seeds member dirs" % (len(af), len(mn)))
        if af != sorted("%s%s/argv.json" % (adir, x) for x in mn):
            bad("3. the seeds member dirs under tables/attempts/ are not exactly one argv.json per member (%d files, %d members)" % (len(af), len(mn)))
        adir_names = set(af)
    elif cfg["attempts"] is not None:
        af, ap = sorted(n for n in names if n.startswith(adir)), sorted(k for k in cfg["shas"] if k.startswith(adir))
        print("3. attempts dir %s: %d files at M, %d pinned in 0b" % (att[0], len(af), len(ap)))
        if af != ap or not ap:
            bad("3. the attempts dir's files at M are not exactly the pinned ones (%d at M, %d pinned)" % (len(af), len(ap)))
    tdir = PKG + "/tables/"
    code = [n for n in names if n.endswith((".py", ".sh", ".json")) and "/test_" not in n and "/mutants_" not in n
            and "/read-" not in n and "/receipts" not in n
            and (not n.startswith(tdir) or n == tdir + tname
                 or (adir and n.startswith(adir) and (adir_names is None or n in adir_names)))]
    print("3. scope: package code outside tables/ + tables/%s + %s: %d files (of %d package .py/.sh/.json under tables/: %d out of scope)"
          % (tname, adir and adir[len(PKG) + 1:], len(code), sum(1 for n in names if n.startswith(tdir)),
             sum(1 for n in names if n.startswith(tdir) and n.endswith((".py", ".sh", ".json")) and n not in code)))
    outside = sorted({b for _, b in brows if not b.startswith(PKG + "/") and b.endswith((".py", ".sh"))})
    if len(brows) < 20:
        bad("3. BOUND block has %d rows (< 20)" % len(brows))
    print("3. BOUND rows %d; outside the package (.py/.sh): %d" % (len(brows), len(outside)))
    extra = list(cfg["extra_scan"])
    if extra:
        print("3. extra committed inputs scanned for literals (rev 4): %s" % [x.rsplit("/", 1)[-1] for x in extra])
    lits = {}
    for n in code + outside + extra:
        src = gtxt("show", "%s:%s" % (M, n))
        for m in LIT.findall(src):
            lits.setdefault(m.rstrip("/."), set()).add(n)
    bmap = {b: h for h, b in brows}
    okal = set()
    for a, h in ALLOW_LIT.items():
        if bmap.get(a) != h or sha(git("show", "%s:%s" % (M, a))) != h:
            bad("3. ALLOW_LIT blob %s is not at its ruled sha (BOUND row / M)" % a.rsplit("/", 1)[-1])
        else:
            okal.add(a)
    allowed = {c for c, fs in lits.items() if fs <= okal}
    ah = not_root_above(rel(prot, sorted(allowed)))
    print("3. literals named only by the two ALLOW_LIT blobs: %d; of them hit vs the 36 (allowed, "
          "DIR-RULING-ARRAYSA-ALLOWLIT-20261216): %d %s" % (len(allowed), len(ah), kinds(ah)))
    # rev 4: the class's ALLOW_LIT hits, listed per blob (count-only) and fingerprinted; a class whose CFG pins a
    # fingerprint gates on any change (R1 does not extend to a new class: the director OKs the pin with the rev-4 sha)
    perblob = {}
    for r in ah:
        for b in lits.get(r[1], ()):
            perblob.setdefault(b.rsplit("/", 1)[-1], {}).setdefault(r[0], 0)
            perblob[b.rsplit("/", 1)[-1]][r[0]] += 1
    afp = sha("\n".join(sorted("%s\t%s" % (r[0], r[1]) for r in ah)).encode())[:16]
    print("3. ALLOW_LIT hits for class %s: %d %s; per blob %s; fingerprint %s" % (CLS, len(ah), kinds(ah), perblob, afp))
    if cfg["allow"] is not None and tuple(cfg["allow"]) != (len(ah), afp):
        bad("3. ALLOW_LIT hits for %s are (%d, %s), not the pinned %s" % (CLS, len(ah), afp, tuple(cfg["allow"])))
    lits = {c: {f.rsplit("/", 1)[-1] for f in fs} for c, fs in lits.items() if c not in allowed}
    lh = not_root_above(rel(prot, sorted(lits)))
    print("3. NERSC path literals in %d code files: %d; hits vs the 36: %d" % (len(code) + len(outside) + len(extra), len(lits), len(lh)))
    if lh:
        hf = sorted({b for _, c, _ in lh for b in lits.get(c, ())})
        bad("3. code literal hits vs the 36: %d %s in %d file(s): %s" % (len(lh), kinds(lh), len(hf), hf[:6]))
    cands = sorted(tpaths | set(built) | set(lits) | set(reads) | set(roots) | set(cfg["extra_own"]))
    anc = sorted({"/" + "/".join(x.strip("/").split("/")[:i]) for x in cands for i in range(1, len(x.strip("/").split("/")))})
    da = [r for r in not_root_above(rel(prot, anc)) if r[0] == "ABOVE"]
    print("   ancestors: %d; ABOVE a protected path below a user root: %d" % (len(anc), len(da)))
    if da:
        bad("3. ancestor hits (ABOVE a protected path below a user root): %d" % len(da))

    # ---------------- 3c. overlap with cresp135's table (rev 4; any relation gates)
    for oc in (cfg.get("overlap", ("cresp135",)) if CLS != "cresp135" else ()):   # rev 4.2: per-class tuple
        ct = json.loads(showb("tables/arrays-a-%s.json" % oc))
        cset = sorted({p for m in ct.get("members", []) for p in (m.get("reads") or {})} | set(ct.get("input_roots") or [])
                      | ({ct["staging_root"]} if ct.get("staging_root") else set()))
        if ct.get("anchors") is not None:
            bad("3c. %s's table has anchors (rev 4.2 reads none from another class's table)" % oc)
        mine = sorted(set(reads) | set(roots) | set(cfg["extra_own"]) |
                      {p + "/ensemble-debug-arraysa-%s-UTC" % CLS, p + "/ensemble-arraysa-%s-UTC" % CLS})
        ovl = rel(cset, mine)
        print("3c. vs %s's table (%d reads/roots): %d class paths, relations %d %s" % (oc, len(cset), len(mine), len(ovl), kinds(ovl)))
        if not cset or ovl:
            bad("3c. the class's paths overlap %s's table (or it is empty): %d %s" % (oc, len(ovl), kinds(ovl)))

    # ---------------- 3c (rev 4.2.1): no PW of any known class relates to a rebind sibling's read paths
    pend = re.findall(r"^PENDING_TABLES = (\(.*\))$", show("run_arrays_a.py"), re.M)
    try:
        pending = set(ast.literal_eval(pend[0])) if len(pend) == 1 else None
    except (ValueError, SyntaxError):
        pending = None
    if pending is None:
        bad("3c. run_arrays_a.py at M has not exactly one parseable PENDING_TABLES line")
    rpaths, rinfo = set(), []
    for sc in REBIND_SIBS:
        try:
            st = json.loads(showb("tables/arrays-a-%s.json" % sc))
        except subprocess.CalledProcessError:
            st = None
        if st is None:
            if pending is not None and sc in pending:
                rinfo.append("%s absent at M (PENDING)" % sc)
            else:
                rinfo.append("%s ABSENT at M" % sc)
                bad("3c. %s's table is absent at M and not PENDING" % sc)
            continue
        sp = table_rpaths(st) | set(CFG[sc]["extra_own"] if sc in CFG else ())
        rpaths |= sp
        rinfo.append("%s %d" % (sc, len(sp)))
    pref = sorted({p + "/ensemble-debug-arraysa-%s-" % k for k in CFG} | {p + "/ensemble-arraysa-%s-" % k for k in CFG})
    pwr = [(x, r) for x in pref for r in sorted(rpaths) if r.startswith(x) or x.startswith(r.rstrip("/") + "/")]
    print("3c. PW prefixes of %d classes (%d) vs the rebind siblings' read/root/anchor/validation paths (%s; %d): relations %d"
          % (len(CFG), len(pref), "; ".join(rinfo), len(rpaths), len(pwr)))
    if pwr:
        bad("3c. a PW prefix relates to a rebind sibling's read path (a write under a shared read root): %d (prefixes %s)"
            % (len(pwr), sorted({x.rsplit("/", 1)[-1] for x, _ in pwr})))

    # ---------------- 3b. the execution set E and gates G1-G5 (DIR-RULING-ARRAYSA-ALLOWLIT-20261216 rev 2)
    esrc, etree, elaunch = e_set(M, PKG, gtxt, bmap, bad)
    e_gates(M, gtxt, esrc, etree, elaunch, bmap, lambda b: sha(b), bad)

    # ---------------- 4. union
    if not files:
        bad("4. no file at M holds cov2d_protected_paths")
    if unparsed:
        bad("4. unparsed protected-path json at M: %s" % unparsed)
    uh = not_root_above(rel(sorted(union), cands))
    print("4. union at M: %d paths in %d files; candidate hits: %d" % (len(union), len(files), len(uh)))
    if uh:
        bad("4. candidate hits vs the union: %d %s" % (len(uh), kinds(uh)))

    # ---------------- 5. the table's pins
    have = tuple(k for k in ("fence", "manifest", "receipt") if t.get(k) is not None)
    if have != tuple(cfg["pins"]):
        bad("5. the table's pin keys are %s, not the class's %s" % (have, tuple(cfg["pins"])))
    for key in cfg["pins"]:
        pin = t.get(key) or {}
        if not isinstance(pin, dict):   # rev 4.3: a bare-string pin is a gate unless the class CFG pins that exact string's sha
            rs = cfg.get("receipt_str") if key == "receipt" else None
            if isinstance(pin, str) and rs and pin == rs[0]:
                try:
                    h = sha(git("show", "%s:%s" % (M, pin)))
                except subprocess.CalledProcessError:
                    h = None
                print("5. table %s (bare string) %s: %s" % (key, pin, "match the class pin" if h == rs[1] else "MISMATCH %s" % h))
                if h != rs[1]:
                    bad("5. the table's bare-string %s does not re-hash at M to the class pin %s" % (key, rs[1][:16]))
            else:
                bad("5. the table's %s pin is a %s, not a {path, sha256} pin (nor the class's pinned string)" % (key, type(pin).__name__))
            continue
        try:
            h = sha(git("show", "%s:%s" % (M, pin.get("path"))))
        except subprocess.CalledProcessError:
            h = None
        print("5. table %s pin %s: %s" % (key, pin.get("path"), "match" if h and h == pin.get("sha256") else "MISMATCH %s" % h))
        if not h or h != pin.get("sha256"):
            bad("5. the table's %s pin does not re-hash at M" % key)

    # ---------------- 5f. (rev 4.3) the fix pin: the validated fix bytes are the bytes at M
    fx = t.get("fix")
    if cfg.get("fix") or fx is not None:
        ok = isinstance(fx, dict) and set(fx) == {"files", "head", "path", "pr", "sha256"} and isinstance(fx.get("files"), dict) \
            and re.fullmatch(r"[0-9a-f]{40}", str(fx.get("head"))) and re.fullmatch(r"[0-9a-f]{64}", str(fx.get("sha256")))
        if not ok:
            bad("5f. the table's fix pin is not exactly {files, head, path, pr, sha256}")
        else:
            try:
                fb = git("show", "%s:%s" % (M, fx["path"]))
            except subprocess.CalledProcessError:
                fb = None
            if fb is None or sha(fb) != fx["sha256"]:
                bad("5f. the fix record %s at M is %s, not the table's %s" % (fx["path"].rsplit("/", 1)[-1], fb and sha(fb)[:16], fx["sha256"][:16]))
            else:
                try:
                    rec = json.loads(fb)
                except ValueError:
                    rec = None
                if not isinstance(rec, dict) or set(rec) != {"schema", "pr", "head", "files"} \
                        or rec.get("schema") != "ensemble-fix-files/1" \
                        or (rec.get("files"), rec.get("head"), rec.get("pr")) != (fx["files"], fx["head"], fx["pr"]):
                    bad("5f. the fix record at M is not the exact ensemble-fix-files/1 record of the table's fix pin")
            anc = subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", fx["head"], M]).returncode == 0
            if not anc:
                bad("5f. the fix head %s is not an ancestor of M" % fx["head"][:8])
            want_ff = sorted(cfg.get("fix_files") or ())
            if not want_ff or sorted(fx["files"]) != want_ff:   # rev 4.3.1: no vacuous pass on an empty or other file set
                bad("5f. the fix pin's file set %s is not the class's declared %s" % (sorted(fx["files"]), want_ff))
            fok = 0
            for nm, h in sorted(fx["files"].items()):
                cand = [n for n in gtxt("ls-tree", "-r", "--name-only", M, "nd-unfolding/").split() if n == "nd-unfolding/" + nm]
                try:
                    got = sha(git("show", "%s:%s" % (M, cand[0]))) if len(cand) == 1 else None
                except subprocess.CalledProcessError:
                    got = None
                if got != h:
                    bad("5f. fix file nd-unfolding/%s at M is %s, not the fix pin's %s" % (nm, got and got[:16], h[:16]))
                else:
                    fok += 1
            print("5f. fix pin: record %s… re-hash %s; head %s ancestor of M %s; fix files at M equal the pin %d/%d" % (
                fx["sha256"][:8], fb is not None and sha(fb) == fx["sha256"], fx["head"][:8], anc, fok, len(fx["files"])))

    # ---------------- 6. modes
    modes = {}
    for l in gtxt("ls-tree", "-r", M, PKG + "/").splitlines():
        modes.setdefault(l.split()[0], []).append(l.split("\t", 1)[1])
    print("6. package blob modes:", {k: len(v) for k, v in modes.items()})
    x755 = sorted(PKG + "/" + f for f in SHELLS)   # DIR R2 2026-12-16: exactly the 4 package shells may be 100755
    for k, v in modes.items():
        if k == "100755" and sorted(v) == x755:
            print("6. mode 100755: exactly the 4 package shells (ruled)")
        elif k == "100755" and set(v) <= set(x755):
            print("6. mode 100755: %d of the 4 package shells (ruled)" % len(v))
        elif k != "100644":
            bad("6. mode %s: %s" % (k, [x[len(PKG) + 1:] for x in v if x not in x755][:3]))

    # ---------------- 7. atime-named files naming a deep candidate
    at = [(l.split()[2], l.split("\t", 1)[1]) for l in gtxt("ls-tree", "-r", M).splitlines()
          if "atime" in l.split("\t", 1)[1].lower()]
    deep = [x for x in cands if not any(x == u or under(u, x) for u in USER_ROOTS)]
    # DIR R3 2026-12-16: gate only on the class's own reads, input roots, staging root and PW prefixes; the rest of
    # the deep candidates are INFO counts
    own = sorted(set(reads) | set(roots) | set(cfg["extra_own"]) |
                 {p + "/ensemble-debug-arraysa-%s-" % CLS, p + "/ensemble-arraysa-%s-" % CLS})
    if len(own) < 3 or not reads or not roots:
        bad("7. the class's own candidate set is too small (%d; reads %d, roots %d)" % (len(own), len(reads), len(roots)))
    hits, info = {}, {}
    for bsha, path in at:
        txt = gtxt("cat-file", "blob", bsha)
        for x in own:
            if x in txt:
                hits.setdefault(path, []).append(x)
        for x in deep:
            if x not in own and x in txt:
                info.setdefault(path, []).append(x)
    print("7. atime-named files at M: %d | naming a class candidate (gate, own set %d): %d | naming only a broad "
          "deep candidate (INFO): %d" % (len(at), len(own), len(hits), len(set(info) - set(hits))))
    named = dict(NAMED)
    named.update(NAMED_CLS.get(CLS, {}))
    for k_, v_ in list(named.items()):   # rev 4.3: seeds' entries name the table's own paths, resolved here (no literal in this file)
        if v_ == "SEEDS_NAMED_A":
            named[k_] = [x for x in reads if x.endswith("/of_inputs_5d.npz")] + list(roots)
        elif v_ == "SEEDS_NAMED_B":
            named[k_] = list(reads) + list(roots)
        elif isinstance(v_, str):
            bad("7. NAMED entry %s has an unknown placeholder" % k_)
            named[k_] = []
    for path, v in sorted(hits.items()):
        if path in RULED:
            if v == [RULED[path][0]]:
                print("   RULED %s : %s (%s)" % (path, [safe(x) for x in v], RULED[path][1]))
            else:
                bad("7. RULED file %s names more than its ruling: %s" % (path, [safe(x) for x in v[:4]]))
        elif path in named:
            if not set(v) <= set(named[path]):
                bad("7. NAMED file %s names beyond its list: %s" % (path, [safe(x) for x in v[:4]]))
            else:
                print("   NAMED %s : %d candidate(s), within its ruled list of %d" % (path, len(v), len(named[path])))
        else:
            bad("7. atime-named file %s names %s" % (path, [safe(x) for x in v[:4]]))
    for path in list(named) + list(RULED):
        if path not in hits:
            bad("7. a NAMED/RULED atime-named file names no candidate (stale): %s" % path)

    # ---------------- 8. job names
    if login.count(NAME_RE_EXACT) != 1:
        bad("8. the login's NAME_RE is not exactly %s" % NAME_RE_EXACT)
    rs = show("run_arrays_a.py")
    ent = re.findall(r'"%s": \{([^{}]*)\}' % CLS, rs)
    if len(ent) != 1:
        bad("8. run_arrays_a.CLASSES has %d entries for %s" % (len(ent), CLS))
        ent = [""]
    jt = re.findall(r'"job_tag": "([a-z0-9]+)"', ent[0])
    tag = jt[0] if len(jt) == 1 else CLS[:3]
    if 'tag = CLASSES[cls].get("job_tag", cls[:3])' not in rs:
        bad("8. run_arrays_a.job_names' tag rule is not CLASSES[cls].get(\"job_tag\", cls[:3])")
    if 'return {"debug": f"ensarradbg_{tag}"' not in rs:
        bad("8. run_arrays_a.job_names does not name the debug pass ensarradbg_{tag}")
    if '    return {"debug": f"ensarradbg_{tag}", "first": f"ensarra_first_{tag}", "main": f"ensarra_main_{tag}",\n' \
            '            "repeat": f"ensarra_rep_{tag}"}\n' not in rs:
        bad("8. run_arrays_a.job_names' four names are not exactly ensarradbg/ensarra_first/_main/_rep_{tag}")
    jn = {"debug": "ensarradbg_" + tag, "first": "ensarra_first_" + tag, "main": "ensarra_main_" + tag,
          "repeat": "ensarra_rep_" + tag}
    want = tuple(jn[k] for k in WINDOW_PASSES[WINDOW])
    for f in FAMILIES:
        if not re.fullmatch(r"ensarra(dbg|_(first|main|rep))_(uni|see|u39|cre|set|c39|a39|l39|p39)", f):
            bad("8. FAMILY %s is not inside NAME_RE" % f)
    if FAMILIES != want:
        bad("8. FAMILIES %s are not the %s window's job_names %s" % (",".join(FAMILIES) or "-", WINDOW, ",".join(want) or "-"))
    # rev 4: the login builds the same names (J, its TAG case for a job_tag class, the NAMES line)
    if len(re.findall(r"^J=ensarra$", login, re.M)) != 1:
        bad("8. the login's J= is not exactly ensarra")
    if login.count(NAMES_EXACT) != 1:
        bad("8. the login's NAMES line is not exactly %s" % NAMES_EXACT)
    if len(jt) == 1 and login.count(" %s) TAG=%s ;;" % (CLS, tag)) != 1:
        bad("8. the login's TAG case for %s is not %s" % (CLS, tag))
    print("8. NAME_RE exact; class %s tag %s -> %s window FAMILIES %s = job_names; login J/TAG/NAMES agree" % (
        CLS, tag, WINDOW, ",".join(want) or "-"))

    # ---------------- 9. live jobs
    term = set()
    for l in read_local(LEDGER).decode().splitlines():
        f = l.rstrip("\n").split("\t")
        if len(f) >= 2 and f[1] == "TERMINAL":
            m = re.fullmatch(r"([0-9]+):\S+", f[3]) if len(f) == 4 and f[2] == "-" else None
            if not m:
                bad("9. ledger TERMINAL row is not utc<TAB>TERMINAL<TAB>-<TAB>ID:NAME: %r" % l)
                continue
            term.add(m.group(1))
    live = []
    for l in read_local(FENCED).decode().splitlines():
        f = l.rstrip("\n").split("\t")
        if len(f) >= 2 and re.fullmatch(r"[0-9]+", f[0]) and f[0] not in term:
            live.append((f[0], f[1]))
    print("9. live jobs (fenced-jobs.tsv minus TERMINAL ledger rows):", live)
    rerun = None
    if any(n in RERUN_FAMS for _, n in live):
        if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", RERUN_M, "origin/main"]).returncode != 0:
            bad("9. RERUN map: %s is not on origin/main" % RERUN_M[:8])
        else:
            pf = gtxt("ls-tree", "-r", "--name-only", RERUN_M, RERUN_PKG + "/").split()
            toks = reads + roots + list(cfg["extra_own"]) + list(cfg["toks"])
            hit = sorted({(n.rsplit("/", 1)[-1], x) for n in pf for x in toks
                          if x in gtxt("show", "%s:%s" % (RERUN_M, n))})
            if hit:
                bad("9. RERUN map: the ll5d-launch package at %s names a %s read/root: %s" % (RERUN_M[:8], CLS, hit[:4]))
            else:
                rerun = RERUN_M
                print("9. RERUN map ACTIVE at %s: %d package files name no %s read or root" % (RERUN_M[:8], len(pf), CLS))
    # rev 4.1: the other maps (ported from fence_f1copy_fleet rev 2.1's MAPS: the package dirs at the map's commit, on
    # origin/main, test_/mutants_/plants_ files and read-*/ dirs skipped, name none of the class's reads/roots/tokens)
    otok = reads + roots + list(cfg["extra_own"]) + list(cfg["toks"])
    oact = {}
    for name, rx, commit, dirs in MAPS:
        if not any(re.fullmatch(rx, fam) for _, fam in live):
            continue
        if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", commit, "origin/main"]).returncode != 0:
            bad("9. %s map: %s is not on origin/main" % (name, commit[:8]))
            continue
        pall = [x for d in dirs for x in gtxt("ls-tree", "-r", "--name-only", commit, d + "/").splitlines()
                if not re.search(r"/read-[^/]*/", x)]
        pf_ = [x for x in pall if not x.rsplit("/", 1)[-1].startswith(TESTPFX)]
        ohit = sorted({x.rsplit("/", 1)[-1] for x in pf_ for q in otok if q in gtxt("show", "%s:%s" % (commit, x))})
        if not pf_ or ohit:
            bad("9. %s map: the package at %s names a %s read/root/token in %d file(s) or is empty (%d files): %s"
                % (name, commit[:8], CLS, len(ohit), len(pf_), ohit[:4]))
        else:
            oact[name] = (rx, commit)
            print("9. %s map ACTIVE at %s: %d package files (%d test/mutant/plant files skipped) name no %s read/root/token"
                  % (name, commit[:8], len(pf_), len(pall) - len(pf_), CLS))
    for jid, fam in live:
        omp = [n for n, (rx, c) in oact.items() if re.fullmatch(rx, fam)]
        if fam in RERUN_FAMS and rerun:
            print("9. live %s %s: RERUN mapped at %s" % (jid, fam, rerun[:8]))
        elif omp:
            print("9. live %s %s: %s mapped at %s" % (jid, fam, omp[0], oact[omp[0]][1][:8]))
        else:
            bad("9. live job %s (%s) has no map" % (jid, fam))
    return finish()


def finish():
    if findings:
        print("RESULT: STOP (%d gates)" % len(findings))
        return 1
    print("RESULT: CLEAR")
    return 0


try:   # top level, not under __main__: the plant harness execs this source
    _rc = main(sys.argv[1:])
except (subprocess.CalledProcessError, OSError, ValueError, KeyError) as e:
    sys.stderr.write("READ ERROR: %r\n" % (e,))
    print("RESULT: STOP (read error)")
    _rc = 2
sys.exit(_rc)
