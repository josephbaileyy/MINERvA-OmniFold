"""Fail when a receipt names a deliverable artifact that git is not carrying.

WHY THIS EXISTS. `.gitignore:29` excludes `*.npz` (and `:30` `*.h5`, `:2` `*.root`). A lane
produces a binary deliverable, commits its receipt, and git silently drops the object -- leaving a
tracked receipt that describes a file nobody else can obtain. **Three occurrences in two days,
every one caught by a person checking and never by anything failing.** That is the signature of a
missing check rather than of careless lanes.

WHY NOT JUST UN-IGNORE `*.npz`. That trades this trap for the opposite one: a multi-GB array
committed by accident, which is far more expensive and far harder to undo. Per `CLAUDE.md` --
*"prefer the executable form of any rule you are tempted to write down"* -- the fix is a check,
not a `.gitignore` edit and not a convention document. `.gitignore` is deliberately untouched.

THE RULE, and it is narrow on purpose:

    A receipt under docs/orchestration/state/ names a path under docs/orchestration/state/
    that git does not track  ->  FAIL.

Scoped to the DELIVERABLE AREA because that is where the trap lives. Measured on this tree: of
351 artifact-like paths named across those receipts, **349 point at cluster or scratch products
that are not supposed to be in git**, and 2 point into the deliverable area. Widening the rule to
all named paths would fire on all 349 and be turned off within a day; narrowing it to the
deliverable area gives zero false positives here and still catches every historical case.

Absolute paths under the cluster checkout are rewritten to repo-relative first, so a receipt that
records `/pscratch/.../MINERvA-OmniFold/docs/orchestration/state/x.npz` is caught too.

BARE FILENAMES AND LOG EVIDENCE (KNOWN_ISSUES 48, 2026-09-23). `.out`, `.err` and `.log` count as
artifact extensions too. A citation with no directory (for example "centring_n50.out") is RESOLVED
rather than dropped. It is tried in this order:
  1. the receipt's own directory, and its companion directory `<receipt stem>/`;
  2. the receipt's DECLARED run directories (string fields such as `run_root`, `member_root`,
     `family_root`, `out_dir`, `*_dir`, `dir`);
  3. the same basename cited WITH a directory elsewhere in the same receipt.
Each citation ends in exactly one state:
  TRACKED       resolved to a tracked file (green);
  BY-PATH       the same receipt also cites the file WITH a directory, and that citation resolves
                (`resolving_path_citation`): a tracked file, or an absolute path outside the
                deliverable area (a cluster product, out of scope for the reason above). This is tested
                BEFORE MISSING (2026-11-02): a run record that names its staged input both ways, e.g.
                "of_inputs_5d.npz" beside "/pscratch/.../of_inputs_5d.npz", is not the trap, and
                testing MISSING first refused E2's vertex configs and X's V0 and BOOT records;
  MISSING       a candidate directory in the deliverable area is tracked (it holds tracked files)
                but does not carry the file, and no resolving path citation names it. This is the
                `.gitignore` trap, exit 1;
  OFF-AREA      resolved to a declared run directory outside the deliverable area (a cluster
                product, out of scope for the reason above). Counted, not checked;
  BY-PATH       (also, after OFF-AREA) the same file is cited with a directory anywhere in the
                receipt, and that path is what gets checked;
  UNRESOLVED    none of the above. This is a separate non-green state and is never counted as green.
  EXEMPT        a pinned (receipt, receipt sha256, token) triple in `EXEMPT_BARE` that names no file
                (the director's ruling, 2026-11-13). It is counted and printed, never reported as any
                other state. (`collect()` classifies every citation once, pins or not, so that a pin set
                can be applied afterwards by `apply()`; an exempt citation's classification is discarded.)

Exit 0 clean, 1 on MISSING, 2 if it could not run, 3 if the UNRESOLVED set differs from the pinned
inventory (`UNRESOLVED_COUNT`/`UNRESOLVED_SHA256`), or, with `--strict`, if ANY citation is
UNRESOLVED. The pinned inventory exists so that citations committed before 2026-09-23 do not block
every commit. They are still printed as UNRESOLVED on every run, and a NEW one fails.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

#: Absolute-path prefixes that name A CHECKOUT OF THIS REPO and must be stripped before the
#: deliverable-area test. This used to be a one-element tuple hardcoding the checkout that was
#: canonical until 2026-08-25. That went FAIL-OPEN the moment the canonical checkout moved
#: (DECISION-20260825-joseph-gate2-fail-and-four-rulings.md ruling 4, forward-only redesignation):
#: a receipt written from the new checkout named an absolute path that matched no prefix, was left
#: absolute, failed `rel.startswith(AREA)`, and was SILENTLY NOT CHECKED. A hardcoded list of
#: checkout locations rots every time a checkout moves, and it rots in the direction that stops
#: checking, so the list is now derived rather than written down.
HISTORICAL_REPO_PREFIXES = (
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/",   # canonical until 2026-08-25; still named by
                                                   # receipts already committed, so it must keep
                                                   # normalising or this repair is a regression
)
AREA = "docs/orchestration/state/"
#: Last-resort marker. Any ABSOLUTE path containing this normalises on it, so a checkout nobody
#: listed -- a worktree, a fresh clone, the next redesignation -- is still checked. Failing this
#: way is fail-CLOSED: the worst case is checking a path we did not have to, which is visible,
#: rather than skipping one we did, which is not.
_AREA_MARKER = "/" + AREA
EXT = (".npz", ".npy", ".h5", ".hdf5", ".root", ".pkl", ".parquet", ".out", ".err", ".log")
#: A token must start at a path boundary, and never right after `%`. Slurm filename patterns such as
#: `%x_%j.out` or `boot5dG_%a_%A.out` name no file, but the old pattern matched their tail (`j.out`, `A.out`)
#: as a bare citation. Measured 2026-10-11 (XR/SB1 evidence integration) over all 481 receipts scanned on
#: the integration tree (451 + 27 renamed + 3 recovered): exactly three change, all Slurm patterns, and nothing else
#: moves. `RECEIPT-20260830-k0-7ac0edec-legs-1-5-submission.json` loses its OFF-AREA `A.out`. The SB1
#: `operator-record/attempt-jobs.json` and the recovered XR `PF/a1/preflight-receipt.json` lose false
#: MISSING `j.out`/`j.err`. TRACKED, BY-PATH and the pinned UNRESOLVED set are unchanged.
#: ...and it must END there: an artifact extension followed by a further extension (`htar-f0b.log.txt`,
#: `nuwro.root.par`, `X.npz.done`, `interim.npz.manifest.json`) names a DIFFERENT file, and the old trailing `\b`
#: alone (a word boundary falls before the `.`) read its prefix as an untracked artifact (the director, 2026-12-08,
#: #1845: the staging tables' tracked `htar-*.log.txt` sources FAILed as missing `htar-*.log`). Measured over all 2,619
#: receipts on main 36af8aa3: seven receipts change, every lost token is such a sidecar's prefix, none is gained.
PATHLIKE = re.compile(r"(?<![%\w./\-])[\w./\-]+(?:" + "|".join(re.escape(e) for e in EXT) + r")\b(?!\.\w)")


def _run(args, cwd=None):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def repo_root():
    out = _run(["git", "rev-parse", "--show-toplevel"]).strip()
    return out or os.getcwd()


_PREFIX_CACHE = {}


def repo_prefixes(root=None):
    """Every absolute prefix that means "a checkout of this repo", longest first.

    Derived from the CURRENT checkout plus the historical ones, rather than written down, because
    the written-down version is what went fail-open. Longest-first so a nested path cannot be
    stripped by a shorter prefix that happens to also match.
    """
    root = root or repo_root()
    if root not in _PREFIX_CACHE:
        prefixes = {os.path.join(root, "")}
        prefixes.update(HISTORICAL_REPO_PREFIXES)
        _PREFIX_CACHE[root] = tuple(sorted(prefixes, key=len, reverse=True))
    return _PREFIX_CACHE[root]


def normalise(p, root=None):
    """Absolute paths inside ANY checkout of this repo -> repo-relative. Others unchanged."""
    for pref in repo_prefixes(root):
        if p.startswith(pref):
            return p[len(pref):]
    if p.startswith("/"):
        i = p.rfind(_AREA_MARKER)
        if i != -1:
            return p[i + 1:]
    return p


def named_artifacts(text, root=None):
    """Deliverable-area artifact paths named anywhere in a receipt's text."""
    out = set()
    for m in PATHLIKE.findall(text):
        rel = normalise(m, root)
        if not rel.startswith("/") and rel.startswith(AREA):
            out.add(rel)
    return out


#: String fields whose value is a RUN DIRECTORY that a bare filename may live in. Listed explicitly:
#: code roots and data roots are checkouts, not the directory a log was written to.
DECLARED_DIR_KEY = re.compile(
    r"(?i)^(?:dir|[a-z0-9_]*_dir|run_root|member_root|member_output_root|family_root|"
    r"output_root|logs?_root|evidence_root)$")

#: The UNRESOLVED citations already committed when bare-filename resolution landed (2026-09-23),
#: stored as a count and a sha256 over the sorted "receipt<TAB>citation<NL>" rows. The default mode
#: fails (exit 3) when the set CHANGES, whether a citation is added or removed. Re-derive the values
#: with `--list-unresolved`, and change them only in the same commit as the receipt change that
#: caused the difference.
#: Measured 2026-09-23 on the tree based on f8d6f276: 169 receipts, bare citations TRACKED 9 /
#: MISSING 0 / OFF-AREA 29 / BY-PATH 7 / UNRESOLVED 64.
#: 64 -> 66 on 2026-09-23 with the Gate-4 launch-code re-issue (KNOWN_ISSUES rows 28/38/33, Joseph's
#: 2026-09-23 ruling). The successor p3f-pet-gate4-launch-code-gate-20260923.json carries forward
#: 20260813's narrative fields verbatim, so it repeats 20260813's two bare citations. ADDED exactly:
#:   state/p3f-pet-gate4-launch-code-gate-20260923.json  pet_fullevent_floor_weights.npz
#:   state/p3f-pet-gate4-launch-code-gate-20260923.json  pet_fullevent_nominal_weights.npz
#: Nothing was removed: the retired 20260813 keeps its citations.
#: 2026-12-08 (PATHLIKE's trailing `(?!\.\w)`, the director's request on #1845): REMOVED exactly
#:   state/gate5-reconciler-r2-repair-20260813.json  GATE5_REPLICA_WEIGHTS.npz
#: That receipt names only `GATE5_REPLICA_WEIGHTS.npz.done`, a different file, which the old `\b` read as the npz.
#: Nothing was added.
UNRESOLVED_COUNT = 65
UNRESOLVED_SHA256 = "ad78af4f0ce0f7131a098b585a5c9d745768f4f24d41fd8708caafe79f295534"

#: Pinned exemptions: (receipt path, sha256 of the receipt's text, bare token) triples that name NO file.
#: A triple exempts that one token in that one receipt at exactly those bytes. The same token in any
#: other receipt, or in this receipt at any other sha256, is classified as usual. Add a triple only on
#: the director's ruling, in the same commit as the receipt.
#: 2026-11-13, the director's ruling on #1139: COV2D-G2R's envtest record (job 61220039), written by
#: `g2r_jobs.envtest` and read at this path by `g2r_jobs.order`. Its `set_aside` list names the
#: `runConfig` key `out`, which J1 §4 sets aside, as "runConfig.out". That is a set_aside key name, not a
#: file citation, and the record is the job's own output, so it cannot be reworded.
#: 2026-11-13, the director's ruling on the G2R prepare receipt: COV2D-G2R's prepare record (job 61223390),
#: read at this path by `g2r_jobs.order`. Its 12 tokens are P5 per-playlist input file names written by
#: g2r_prepare.py run() into blocks/map.blocks; not file citations; director ruling 2026-11-13.
G2R_PREPARE_PLAYLISTS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
#: 2026-12-21, the director's ruling KI113-GUARDS-1221 (guard 2), KI-113 item (4): item4_cz.py's out JSON
#: setA-completeness-20261212/rebuild/out-20261221/item4_cz.json (ibu-chi's driver, run by note-exec; the job's own output,
#: so not reworded) keys its replica_sha256 map by the 100 bare names res_boot_1..100.npz. Those are fs4's fetched inputs,
#: deliberately untracked, on local disk. Each digest is in that same receipt and in fs4's recv.json
#: (receipts/fetch2-20261221T072707Z, sha 4bc7c673). Exactly 100 triples, pinned at the receipt's bytes only: any change
#: to the receipt drops them.
KI113_ITEM4_RB_TOKENS = tuple(f"res_boot_{k}.npz" for k in range(1, 101))
#: 2026-11-26, the director's ruling on the EVW2D run receipts: EVW2D's run.json (job 62022231), the job's own
#: output, names its product "weights.npz". That 1.18 GB product is deliberately untracked: it lives on scratch and
#: goes to the deposit, and its digest bf452352... is pinned in the committed SHA256SUMS (e60867ef).
#: 2026-11-28, director's ruling 2026-11-28, CENTER2D T/D receipt: the bound driver's C-X0 note in run/center2d.json
#: names a fetched input, "cov2d_Q_205.npz", that is deliberately untracked (the director's retention rule for the 16
#: fetched files); its digest 7153b194... is pinned in the receipt's committed fetch/SHA256SUMS.
#: 2026-12-08, the director's ruling on the PATHLIKE fix (#1845's gate defect), APPROVED: EVW2D's mutation
#: campaign 10 receipt quotes a unittest failure line, "Lists differ: ['a.root', 'a.root.partial.nid001234...']", so it
#: names "a.root", a test-fixture file in a deleted temp dir, not a deliverable. It was green only because the old `\b`
#: read the sidecar path ".../stage/a.root.partial.<host>..." as a path citation of a.root (BY-PATH).
#: Approved on the reason that "a.root" is a synthetic fixture name inside the mutation record, not a real artifact
#: path: its three occurrences are pytest failure messages about a temporary stage/ dir, and no tracked file is a.root.
#: 2026-12-08, the director's ruling (b) on the ENSEMBLE pilot package (received 14:17Z): limitation-resolver's rows
#: for members 5-7, committed verbatim as the converter's input (pilot-20261208/lr/lr-members.json), name five tokens
#: bare. Each is a cluster product under the pilot's $PW (/pscratch/sd/j/josephrb/ensemble-pilot-20261208), not a
#: deliverable: the three wrappers' products (cal_GENIE_2_12_10_CV_s1220000.npz, nominal_a0_s800000.npz,
#: L-5D-PV_e_closure_nuwro.npz), the sibling product named in member 7's note (L-5D-PV_e_nuwro.npz), and the tail of
#: the side-file glob "ensemble-union/*.union.npz" (.union.npz). The repeat compares them (c-repeat.json); LR's
#: patterns are not rewritten (the ruling). The converter's output (pilot-20261208/tables/lr-members.json, made by
#: make_lr_tables.py at 25b09f27) carries the same five tokens; its triples are pinned at its final bytes, 82867f79
#: (the director's second ruling of 2026-12-08, with the binding 191 -> 192).
ENSEMBLE_PILOT_LR_TOKENS = ("cal_GENIE_2_12_10_CV_s1220000.npz", "nominal_a0_s800000.npz",
                            "L-5D-PV_e_closure_nuwro.npz", "L-5D-PV_e_nuwro.npz", ".union.npz")
#: 2026-12-09, the director's ruling on the final same-code pilot's member table, APPROVED:
#: make_final_tables.py's repilot-lr-20261209/tables/final-members.json copies the pilot's attempts 5-7 (and m7b, m7g
#: from m7), so it carries two of the same bare tokens the hook classifies as missing: the side-file glob's tail
#: ".union.npz" (C-REPEAT's bitwise pattern, not rewritten) and member 7's note's sibling "L-5D-PV_e_nuwro.npz". Both
#: are cluster products under a pilot $PW, not deliverables. Pinned at the table's bytes only.
ENSEMBLE_FINAL_LR_TOKENS = ("L-5D-PV_e_nuwro.npz", ".union.npz")
#: 2026-12-09, the pilot-c --gres=none fix (ibu-chi; submitted for the director's approval with its shas, on the reason
#: of the final-members ruling above): make_pilot_c.py's pilot-c-20261209/tables/smoke-lr-members.json is the pilot's
#: tables/lr-members.json with m7 moved to wave 1, so it carries the same two bare tokens (".union.npz", C-REPEAT's
#: bitwise pattern; "L-5D-PV_e_nuwro.npz", member 7's note's sibling). Cluster products under a pilot $PW, not
#: deliverables. Pinned at the table's bytes only.
#: 2026-12-10, the FINAL-MEMBERS job (limitation-resolver; submitted for the director's approval with its sha, on the
#: reason of the final-members ruling above): make_final_c.py's final-members-20261210/tables/smoke-final.json is
#: final-members.json's m5, m6 and m7g with m7g moved to wave 2, so it carries the side-file glob's tail ".union.npz"
#: (C-REPEAT's bitwise pattern, not rewritten). A cluster product under a pilot $PW, not a deliverable. Pinned at the
#: table's bytes only.
ENSEMBLE_FINAL_SMOKE_TOKENS = (".union.npz",)
#: 2026-12-11, the MODEL SPREAD (B) package (limitation-resolver; director-bailey approved the two triples 2026-12-11 with
#: their shas, on the reason of the final-members ruling above): make_ms.py's model-spread-b-20261211/tables/
#: model-spread.json and smoke-ms.json derive their rows from final-members.json's m7b and m7g, so each carries the
#: side-file glob's tail ".union.npz" (C-REPEAT's bitwise pattern, not rewritten). A cluster product under the job's
#: $PW, not a deliverable. Pinned at each table's bytes only.
ENSEMBLE_MS_TOKENS = (".union.npz",)
#: 2026-12-20, MS139 PR 2 (limitation-resolver; DIR-OK-MS139-PR2-GATES-1220): make_ms139.py's
#: model-spread-139-20261218/tables/model-spread-139.json and smoke-ms139.json derive their rows from the 135 class
#: table above through make_ms.py, unchanged, so each carries the same side-file glob tail ".union.npz". A cluster
#: product under the job's $PW, not a deliverable. Pinned at each table's bytes only.
ENSEMBLE_MS139_TOKENS = (".union.npz",)
#: 2026-12-20, the F0 writers' RE-VALIDATION (ibu-chi; DIR-RULING-F0-SAMECODE-REF-1220 (i); submitted for the director's
#: approval with its sha, on the reason of the final-members ruling above): make_final_c.py's final-members-20261210/
#: tables/reval-members.json is final-members.json's m5, m6 and m7 rows unchanged, so it carries the same two bare
#: tokens (".union.npz", C-REPEAT's bitwise pattern; "L-5D-PV_e_nuwro.npz", member 7's note's sibling). Cluster
#: products under the job's $PW, not deliverables. Pinned at the table's bytes only. Re-pinned 2026-12-20
#: (DIR-RULING-F0-ROLE-1220; submitted for the director's OK with its sha): the table adds m4e, F0 row 4's
#: s5p_nullexp member in role expectation (make_final_c.row4()); the same two tokens.
#: 2026-12-22, the run periods' part file (eav139; PERIODS-PARTS-1222; the director approved the three triples with the
#: file's sha256): verify-arrays-20261211/parts/periods139.json, an input that lists which members of the periods139 run
#: the class verifier takes, names the three centrals' products. They are cluster products under that run's $PW, not
#: deliverables. Pinned at the file's bytes only.
PERIODS139_PART_TOKENS = ("5b_PA_b-_j-.npz", "5b_PB_b-_j-.npz", "5b_PC_b-_j-.npz")
#: 2026-12-22, its other half (eav139; PERIODS-PARTS-1222; submitted for the director's OK with the file's sha256):
#: parts/periods139r.json names the 30 replicas of the rerun at the KNOWN_ISSUES 113 fix. The same kind of input, pinned
#: the same way.
PERIODS139R_PART_TOKENS = tuple(f"5b_P{p}_b{b}_j-.npz" for p, b0 in (("A", 1001), ("B", 2001), ("C", 3001))
                                for b in range(b0, b0 + 10))
#: 2026-12-23, the director's ruling V2-EXEMPT-1223: 14 records of version 2's run (infra-247), the programs' own output,
#: name input files without a folder. The files are deliberately untracked. Exactly 312 triples, each pinned at its
#: record's bytes: the 20 statistical replicas in six follow-up readouts (120), playlist_term.npz in seven records (7), and
#: the 185 member products in the assembly's readout (185), which are its meta.inputs_sha256 keys. Where each of the 186
#: files is, with its sha256 on record: v2-5d-20261222/untracked-inputs.tsv.
V2_5D = "docs/orchestration/state/v2-5d-20261222/"
V2_REPLICA_TOKENS = tuple(f"data_b{k}_j{100 + k}.npz" for k in range(1, 21))
V2_BANDS = (
    "AGKYxF1pi", "AhtBY", "BhtBY", "CCQEPauliSupViaKF", "CV1uBY", "CV2uBY", "EtaNCEL", "FrAbs_N", "FrAbs_pi",
    "FrCEx_N", "FrCEx_pi", "FrElas_N", "FrElas_pi", "FrInel_N", "FrPiProd_N", "FrPiProd_pi", "GEANT_Neutron",
    "GEANT_Pion", "GEANT_Proton", "HighQ2", "LowQ2", "MFP_N", "MFP_pi", "MaCCQE", "MaNCEL", "MaRES",
    "MinosEfficiency", "MvRES", "NormDISCC", "NormNCRES", "RDecBR1gamma", "Rvn1pi", "Rvn2pi", "Rvp2pi",
    "Theta_Delta2Npi", "VecFFCCQEshape",
)
V2_LATERALS = ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS")
V2_MEMBER_TOKENS = (
    V2_REPLICA_TOKENS
    + tuple(f"S1seed{s}_b{k}_j{100 + k}.npz" for s in (45, 48, 51, 54) for k in range(1, 21))
    + tuple(f"S1_{band}_{u}.npz" for band in V2_BANDS for u in (0, 1))
    + tuple(f"S1_2p2h_{u}.npz" for u in (0, 1, 2))
    + tuple(f"lat_{shift}_{u}_b-_j-.npz" for shift in V2_LATERALS for u in (0, 1))
)
V2_REPLICA_RECORDS = (
    ("fd/gencmp-e/rerun1/chain/chdefs/nopl/readout/fd_g_followup_readout.json",
     "284569092af3e1887c80b47be684abae803453af6c6d1de14e826c24da0c8112"),
    ("fd/gencmp-e/rerun1/chain/chdefs/with/readout/fd_g_followup_readout.json",
     "6f17db498e30809c6cc3ae97f9380acf17df5560b2ba226c36c2b74580be4b82"),
    ("fd/readout/fd_g_followup_readout.json",
     "bf96bab9bd0306f5938e412bc07b9cf75ebed5d75d4a496a42e428aa145a7120"),
    ("fd/with-cpl/readout/fd_g_followup_readout.json",
     "83cbe7f05f2a33f882a727caf20029ea4a313462628db947d3efa7df32d001db"),
    ("fd/with-vf/readout/vf-nopl-E/fd_g_followup_readout.json",
     "ea20c91bf7884726564a43b5afb10dcc976c558c08e5a381d16c1af3e2b56a09"),
    ("fd/with-vf/readout/vf-with-E/fd_g_followup_readout.json",
     "67589852262a1474cb0538ab58fa712b0503156fefd765378e883ae73ec5e7cf"),
)
V2_PLAYLIST_RECORDS = (
    ("fd/with-cpl/block/cpl_block.json",
     "b435cc86cc940b044d5533a66199d421e671a8fe1b1d7154a86e343958fd00e5"),
    ("fd/with-cpl/data-product/fd_data_product_cpl.json",
     "9f40bf2cd01c30864f4046f6a58d5530e6f26ec902a1b994cb5d7e4f414387b9"),
    ("fd/with-cpl/deposit-candidate/deposit.json",
     "cc88074cb3096098937ac3b8e282d38aec3a627f19ae994985d65d8cff3c76fa"),
    ("fd/with-cpl/table/fd_cpl_table.json",
     "1be8c12e5d00d0c5e8f3c4124b128c8637e8907ffbc704725dacd2cfbabe4e11"),
    ("fd/with-vf/data-product/fd_data_product_vf.json",
     "c1b18eeffdaa08d9383d93e746319b8ea507a474091148d6b50250d9223038f2"),
    ("fd/with-vf/deposit-candidate/deposit.json",
     "01e3c8005154b7b06e3d49269d9f768ed6cad63b1e5f9d4dc70ee60bcc7832bc"),
    ("run-inputs/5a.json",
     "d6eb6f8b2bc4339eb8b38052d9fba51be0af9ea701385190db983fd8cd5ca154"),
)
V2_MEMBER_RECORDS = (
    ("s1/readout/s1_assembly.json",
     "5f0667c7004e3279865d50c272cfb333c93d9c61764c54787308ada4701a0445"),
)
#: 2026-12-27, V2-EXEMPT-1223 again for the run with the new covariance (ens-build; the director's OK): the same 14 records and the same
#: 312 names in a second folder, each pinned at its new bytes. Where the files are: v2-5d-own-weights-20261227/untracked-inputs.tsv.
V2_OWN = "docs/orchestration/state/v2-5d-own-weights-20261227/"
V2_OWN_SHA = (
    ("fd/gencmp-e/rerun1/chain/chdefs/nopl/readout/fd_g_followup_readout.json",
     "1b4bfe86b5a5dc8525fa25689dd55f963562dc29e052c230e1c678c01a983806"),
    ("fd/gencmp-e/rerun1/chain/chdefs/with/readout/fd_g_followup_readout.json",
     "adb36a6e475c660bdaa24e85e7a0ad51f5a3977aacdeea114c71b6738e7a189e"),
    ("fd/readout/fd_g_followup_readout.json",
     "32e06072bbeb312b9c8cba7bfc4cc157e06550757db26a7122749f86ba0d2d50"),
    ("fd/with-cpl/readout/fd_g_followup_readout.json",
     "aa82f6ada28c19fde43e6a06e90f27564ae976ccc32b6536e94a48475bb9e940"),
    ("fd/with-vf/readout/vf-nopl-E/fd_g_followup_readout.json",
     "41e8bc5bf0a9dadd346b2771db18c939f232e09a354aec8e1e16896fd82a8baa"),
    ("fd/with-vf/readout/vf-with-E/fd_g_followup_readout.json",
     "ae0d55eea41a4f013f9dd84fb4d8c3bdefab99009e5e020a423f8edc67c88964"),
    ("fd/with-cpl/block/cpl_block.json",
     "e5fa7d838bc6c7c836e18d65945dc085a7ddb54cbbbc99c2d2581ca415084c9e"),
    ("fd/with-cpl/data-product/fd_data_product_cpl.json",
     "50308175bd79ca050298f9146a85a1fd2a44108b1e684ae3eee8a853e2b80ccc"),
    ("fd/with-cpl/deposit-candidate/deposit.json",
     "e6a2a591b80ddcc0998528d3e79e7b3d33878e54a1f297cdd9ed4c09cca49fb0"),
    ("fd/with-cpl/table/fd_cpl_table.json",
     "dd6fc79116f7d6b090928043a5fd2e8b2a1dd6ecc1b58ac8f6dadefc2aa1323c"),
    ("fd/with-vf/data-product/fd_data_product_vf.json",
     "a72401959aec3d5e81586671235e4acb650c6cc29ab48d624895a2cadd4b690e"),
    ("fd/with-vf/deposit-candidate/deposit.json",
     "1584a6002db31c65fcc5a8cd2ff141ed3f26592d3cb1b18ba39900e07e62caf1"),
    ("run-inputs/5a.json",
     "18f3f235d405dfaf399521e6c9b264cceb17f9e8e610026d74fe665f91453332"),
    ("s1/readout/s1_assembly.json",
     "d47169f53193bf06afa9432cf8b2841e38efb0bbc0971bded8b1985760ab1870"),
)
#: The second set of uncertainties in that folder has one such record of its own: 1 triple.
V2_OWN_SECOND = ("without-scaling/fd/with-vf/data-product/fd_data_product_vf.json",
                 "a58fe2a071d1295ee795cb1a5ef7b84751eacb418b514c15cfb5d17aebe6a6a8", "playlist_term.npz")
#: 2026-12-28, the correlation scan's two control values at rho = 0 (limitation-resolver's; the scan of 28 December read exactly these
#: bytes, so they stay as they are). Each names its two inputs without a folder: 4 triples. Both inputs are tracked files:
#: v2-5d-own-weights-20261227/[without-scaling/]projection/projection/projection.npz and precharge-20261125/inputs/replay/release.root.
RHO0_139 = "docs/orchestration/state/v2-5d-own-weights-scan-20261227/rho-scan/"
RHO0_139_SHA = (
    ("rho0.json", "f17e7e08237b4c4bd92de080b02a0e1d4ca3107869fe576915335c6e78be9b63"),
    ("rho0-without-scaling.json", "70097c2de7ae905eca150afef5b13ec6ca72c9e5567c6e6de12588c4951a20c4"),
)
EXEMPT_BARE = frozenset({
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/lr/"
     "lr-members.json", "e0d1f7d37f4004474ce2fe197e6ae7a43b2d6ef0ef8d92e67e0c67633c4eff9a", tok)
    for tok in ENSEMBLE_PILOT_LR_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/"
     "lr-members.json", "82867f79fe8c5c72f4752911585bd03de2791d1e39f3357280b66c8d74eb430c", tok)
    for tok in ENSEMBLE_PILOT_LR_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/repilot-lr-20261209/tables/"
     "final-members.json", "1bcae8add003afb0840f095a27251bcef9951334749876ddd0730a6fcc78ef97", tok)
    for tok in ENSEMBLE_FINAL_LR_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209/tables/"
     "smoke-lr-members.json", "1f779951fb8c3959779b7ace3226d0b592c2b9adfc85f80510bcffb81485b930", tok)
    for tok in ENSEMBLE_FINAL_LR_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/tables/"
     "smoke-final.json", "a179bbdf124afddcb44a505f34a2d7abc834fe3a69183c77142b2ec5dcbe0dbf", tok)
    for tok in ENSEMBLE_FINAL_SMOKE_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/tables/"
     "reval-members.json", "6d61ca9b23b7859b4868da9434d16f20a7ff5c170cff2dbdadaa9e3f5f28c3f8", tok)
    for tok in ENSEMBLE_FINAL_LR_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/model-spread-b-20261211/tables/"
     "model-spread.json", "1f44bad2111ca4dcad62f51e388e26cda225bc58de7d5d4a1ec3f299f0a46784", tok)
    for tok in ENSEMBLE_MS_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/model-spread-b-20261211/tables/"
     "smoke-ms.json", "93d9d74da7b946fcaec3b6fdbaaaa3985ceee8417fc45005f8e27390a090000b", tok)
    for tok in ENSEMBLE_MS_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/model-spread-139-20261218/tables/"
     "model-spread-139.json", "da036e67966053c9ef37b23cb3ab9113152b575c83a8b18c9afbbd84317a5dd1", tok)
    for tok in ENSEMBLE_MS139_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/model-spread-139-20261218/tables/"
     "smoke-ms139.json", "b623928e9ab3da1de7366afc477f30bf66ab7008dd67ac01e326baab9f740233", tok)
    for tok in ENSEMBLE_MS139_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/center2d-v2-20261128/run/center2d.json",
     "b90070e12e544cc160ef8b9e44c21052f331b1e074f926e44a59543977684344", "cov2d_Q_205.npz"),
} | {
    ("docs/orchestration/state/2d-closeout/evw2d-20261124/receipts/run-20261126/post/out/run.json",
     "445482fe642a36b1330214bd019deb6938047d932009cc2c3110aa5b192f4ade", "weights.npz"),
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/g2r/envtest/"
     "envtest.json", "c4a0720d3a12265403d22e273e219d4594b03ba0a592afe671618ed72cbf0272", "runConfig.out"),
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/g2r/prepare/"
     "g2r_prepare.json", "d72facde6b73e854620bce58780928307fcb1fa9b3e921e94f03cbe6ec9ac1dc",
     f"runEventLoopOmniFold_{pl}_universes_full.root")
    for pl in G2R_PREPARE_PLAYLISTS
} | {
    ("docs/orchestration/state/2d-closeout/evw2d-20261124/receipts/mutation-campaign10.json",
     "f9e732db6453eb48a5e69c82cce479136d1df45ec74b9334200572fa3523a1ce", "a.root"),
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/setA-completeness-20261212/"
     "rebuild/out-20261221/item4_cz.json", "9b39659c4179bda9d9591c1163fe3203c56e3fe9e1bf7414daab66ccf624a397", tok)
    for tok in KI113_ITEM4_RB_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/"
     "parts/periods139.json", "fa82ebdcc0a16ee88c4739a20ca0040328e4abe47d35bee2046a4f34dd7878e0", tok)
    for tok in PERIODS139_PART_TOKENS
} | {
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/"
     "parts/periods139r.json", "a7dc677c5ce5ff8fafe535685eeaac4742ccb7d30a274293c59407f793a14c0e", tok)
    for tok in PERIODS139R_PART_TOKENS
} | {
    (V2_5D + rel, digest, tok)
    for records, tokens in ((V2_REPLICA_RECORDS, V2_REPLICA_TOKENS), (V2_PLAYLIST_RECORDS, ("playlist_term.npz",)),
                            (V2_MEMBER_RECORDS, V2_MEMBER_TOKENS))
    for rel, digest in records for tok in tokens
} | {
    (V2_OWN + rel, dict(V2_OWN_SHA)[rel], tok)
    for records, tokens in ((V2_REPLICA_RECORDS, V2_REPLICA_TOKENS), (V2_PLAYLIST_RECORDS, ("playlist_term.npz",)),
                            (V2_MEMBER_RECORDS, V2_MEMBER_TOKENS))
    for rel, _ in records for tok in tokens
} | {(V2_OWN + V2_OWN_SECOND[0], *V2_OWN_SECOND[1:])} | {
    (RHO0_139 + rel, digest, tok) for rel, digest in RHO0_139_SHA for tok in ("projection.npz", "release.root")
})


def is_exempt(receipt, name, text):
    """True only for a pinned (receipt, sha256 of text, token) triple in EXEMPT_BARE."""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return (receipt, digest, name) in EXEMPT_BARE


def bare_citations(text):
    """Artifact-extension tokens with NO directory component, named anywhere in a receipt."""
    return {m for m in PATHLIKE.findall(text) if "/" not in m}


def declared_dirs(text):
    """Values of DECLARED_DIR_KEY string fields anywhere in the receipt's JSON."""
    try:
        doc = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return []
    out, stack = [], [doc]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, str) and v and DECLARED_DIR_KEY.match(str(k)):
                    out.append(v)
                elif isinstance(v, (dict, list)):
                    stack.append(v)
        elif isinstance(o, list):
            stack.extend(o)
    return sorted(set(out))


def resolving_path_citation(receipt, name, text, tracked, root=None):
    """A citation of NAME with a directory, in the same receipt, that resolves; else None.

    An absolute citation resolves when it normalises to a tracked file or lands outside the deliverable
    area (a cluster product, or a product in a checkout's working tree: out of scope, as the module
    docstring says). A relative citation resolves only to a tracked file, as written or beside the
    receipt. A citation that lands in the deliverable area untracked does not resolve: that is the
    trap itself, and `named_artifacts` reports it too.
    """
    here = os.path.dirname(receipt)
    for m in sorted(PATHLIKE.findall(text)):
        if "/" not in m or os.path.basename(m) != name:
            continue
        if m.startswith("/"):
            rel = normalise(m, root)
            if rel in tracked or not rel.startswith(AREA):
                return m
        elif os.path.normpath(m) in tracked or os.path.normpath(os.path.join(here, m)) in tracked:
            return m
    return None


def classify_bare(receipt, name, text, tracked, tracked_dirs, root=None):
    """Resolve ONE bare citation. Returns (state, resolved_to)."""
    here = os.path.dirname(receipt)
    stem = receipt[:-len(".json")] if receipt.endswith(".json") else receipt
    # The flat state/ directory always holds tracked files, so it can only resolve a citation;
    # it is never evidence that the file is MISSING. A receipt's own subdirectory is.
    area_candidates = [(here, here.rstrip("/") + "/" != AREA), (stem, True)]
    offarea = []
    for d in declared_dirs(text):
        rel = normalise(d.rstrip("/"), root)
        if rel.startswith("/"):
            offarea.append(d)
        elif (rel + "/").startswith(AREA):
            area_candidates.append((rel, True))
        else:
            offarea.append(d)
    for d, _ in area_candidates:
        cand = os.path.join(d, name)
        if cand in tracked:
            return "TRACKED", cand
    for d, specific in area_candidates:
        if specific and d in tracked_dirs:
            cited = resolving_path_citation(receipt, name, text, tracked, root)
            if cited:
                return "BY-PATH", cited
            return "MISSING", os.path.join(d, name)
    if offarea:
        return "OFF-AREA", os.path.join(offarea[0], name)
    for m in PATHLIKE.findall(text):
        if "/" in m and os.path.basename(m) == name:
            return "BY-PATH", m
    return "UNRESOLVED", None


def unresolved_digest(rows):
    payload = "".join(f"{r}\t{n}\n" for r, n in sorted(rows)).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _offarea_candidates(receipt, text):
    """The repo-relative paths outside AREA that resolving_path_citation can test for tracking: both
    normalisations of every relative citation with a directory (a superset; only membership is asked)."""
    here, out = os.path.dirname(receipt), set()
    for m in PATHLIKE.findall(text):
        if "/" in m and not m.startswith("/"):
            out.update(c for c in (os.path.normpath(m), os.path.normpath(os.path.join(here, m)))
                       if not c.startswith(AREA))
    return out


def _tracked_among(paths, rev, root):
    """The members of `paths` that git tracks (at `rev`, else in the index), asked path by path with
    `git cat-file --batch-check`: no listing. Tracked = a blob or a gitlink (commit), which is what
    ls-files / ls-tree -r print. A path that is not a normalised in-repo spelling can never appear in
    that output, so it is untracked here too and is not sent (git refuses a path outside the repo).
    A git failure, or an answer of the wrong length, raises: never a silent all-untracked."""
    asked = sorted(c for c in paths if c and "\n" not in c and c not in (".", "..") and not c.startswith(("/", "../"))
                   and os.path.normpath(c) == c)
    if not asked:
        return set()
    r = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype)"], cwd=root, capture_output=True,
                       input="".join(f"{rev or ''}:{c}\n" for c in asked).encode("utf-8", "surrogateescape"))
    kinds = r.stdout.decode("utf-8", "surrogateescape").split("\n")[:-1]
    if r.returncode != 0 or len(kinds) != len(asked):
        raise RuntimeError(f"git cat-file answered {len(kinds)} of {len(asked)} tracked-path queries "
                           f"(rc {r.returncode}): {r.stderr.decode('utf-8', 'replace').strip()}")
    return {c for c, k in zip(asked, kinds) if k in ("blob", "commit")}


def collect(rev=None, root=None):
    """Every citation in every state/*.json receipt, classified, with NO exemption applied. `rev`
    evaluates a historical commit instead of the working tree. That is needed to show the check
    against the cases that motivated it.

    Split from `scan_full` on 2026-12-20 (D02 step B, DIR-OK-CI-SPEED-ORDER-1220): the pins act only as
    a filter over this, in `apply()`, so a caller can apply several pin sets to ONE collection. Reads
    neither EXEMPT_BARE nor is_exempt (test_verify_receipt_artifacts.py pins that)."""
    root = root or repo_root()
    # D02 listing scope (2026-12-20): list the deliverable area only, never the whole tree. Every membership
    # test below asks about an AREA path, except a relative citation that normalises outside AREA
    # (resolving_path_citation); those few are asked path by path (_tracked_among), so `tracked` answers
    # every question it is asked exactly as the whole-tree set did.
    if rev:
        area = set(_run(["git", "ls-tree", "-r", "--name-only", rev, "--", AREA], root).split("\n"))

        def read(f):
            return _run(["git", "show", f"{rev}:{f}"], root)
    else:
        area = set(_run(["git", "ls-files", "--", AREA], root).split("\n"))

        def read(f):
            try:
                with open(os.path.join(root, f), encoding="utf-8", errors="replace") as fh:
                    return fh.read()
            except OSError:
                return ""

    receipts = sorted(f for f in area if f.startswith(AREA) and f.endswith(".json"))
    texts = {f: read(f) for f in receipts}
    tracked = area | _tracked_among(set().union(*[_offarea_candidates(f, x) for f, x in texts.items()]),
                                    rev, root)
    tracked_dirs = {os.path.dirname(t) for t in tracked if t}
    per_receipt = []
    for f in receipts:
        text = texts[f]
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        named = [(rel, rel in tracked) for rel in sorted(named_artifacts(text, root))]
        bare = [(name,) + tuple(classify_bare(f, name, text, tracked, tracked_dirs, root))
                for name in sorted(bare_citations(text))]
        per_receipt.append((f, digest, named, bare))
    return {"n_receipts": len(receipts), "per_receipt": per_receipt}


def apply(collected, exempt=None):
    """`scan_full`'s result for one collection under one pin set (default: EXEMPT_BARE, read at call
    time). A citation is EXEMPT iff (receipt, receipt sha256, token) is in the pin set -- the same
    test as `is_exempt`. Order and content are exactly what the unsplit scan produced."""
    exempt = EXEMPT_BARE if exempt is None else exempt
    findings, unresolved, states, n_paths = [], [], {}, 0
    for f, digest, named, bare in collected["per_receipt"]:
        for rel, is_tracked in named:
            n_paths += 1
            if not is_tracked:
                findings.append({"receipt": f, "artifact": rel,
                                 "why": "named by a tracked receipt, absent from git"})
        for name, state, where in bare:
            if (f, digest, name) in exempt:
                states["EXEMPT"] = states.get("EXEMPT", 0) + 1
                continue
            states[state] = states.get(state, 0) + 1
            if state == "MISSING":
                findings.append({"receipt": f, "artifact": where,
                                 "why": f"bare citation {name!r}; the receipt's evidence directory "
                                        f"is tracked but does not carry it"})
            elif state == "UNRESOLVED":
                unresolved.append((f, name))
    return {"findings": findings, "n_receipts": collected["n_receipts"], "n_paths": n_paths,
            "bare_states": states, "unresolved": unresolved,
            "unresolved_sha256": unresolved_digest(unresolved)}


def scan_full(rev=None, root=None):
    """Every citation in every state/*.json receipt, classified, under the committed pins:
    `apply(collect(rev, root))`. `rev` evaluates a historical commit instead of the working tree."""
    return apply(collect(rev=rev, root=root))


def scan(rev=None, root=None):
    """Return (findings, n_receipts, n_paths); see `scan_full` for the classified detail."""
    r = scan_full(rev=rev, root=root)
    return r["findings"], r["n_receipts"], r["n_paths"]


def historical_cases(root=None):
    """Would this have caught the occurrences that motivated it? Measured, not assumed.

    A check that cannot be shown to fire on the cases it was built for is not evidence, so this
    is reported as its own result rather than asserted in a docstring.
    """
    root = root or repo_root()
    cases = [
        ("87046fe^", "lane B's C_stat: receipt committed, .npz gitignored",
         "GATE5_CSTAT_N50.npz"),
        ("849b70f^", "lane D's cross-check, the commit before the artifact landed",
         "LANED_CSTAT_CROSSCHECK.npz"),
        ("e7aea2c9^", "nine .out evidence files cited by BARE filename, dropped by .gitignore",
         "centring_n50.out"),
    ]
    out = []
    for rev, desc, needle in cases:
        ok = _run(["git", "rev-parse", "--verify", "--quiet", rev], root).strip()
        if not ok:
            out.append({"rev": rev, "desc": desc, "fires": None, "why": "revision not resolvable"})
            continue
        f, _, _ = scan(rev=rev, root=root)
        hit = [x for x in f if needle in x["artifact"]]
        out.append({"rev": rev, "desc": desc, "fires": bool(hit),
                    "findings_at_rev": len(f), "matching": hit[:3]})
    return out


def self_test(root=None):
    """Positive control: a synthetic receipt naming an untracked deliverable MUST be caught.
    A detector that has never detected anything is not evidence."""
    fake = "docs/orchestration/state/__selftest_nonexistent__/OBJECT.npz"
    caught = bool(named_artifacts(json.dumps({"artifact": {"path": fake}})))
    tracked = _tracked_among({fake}, None, root or repo_root())   # asked exactly: no listing (D02 scope)
    # Bare-citation controls on a synthetic tree: one green case, plus MISSING and UNRESOLVED.
    rcpt = AREA + "__selftest__.json"
    t_tracked = {AREA + "__selftest__/probe.py", AREA + "__selftest__/kept.out"}
    t_dirs = {os.path.dirname(x) for x in t_tracked}
    body = json.dumps({"evidence": {"kept.out": {}, "dropped.out": {}}})
    bare = {n: classify_bare(rcpt, n, body, t_tracked, t_dirs)[0] for n in ("kept.out", "dropped.out")}
    lost = classify_bare(AREA + "__elsewhere__.json", "lost.err",
                         json.dumps({"x": "lost.err"}), t_tracked, t_dirs)[0]
    bare_ok = bare == {"kept.out": "TRACKED", "dropped.out": "MISSING"} and lost == "UNRESOLVED"
    # The pinned exemptions are narrow: each triple's token is still classified in another receipt or
    # at another sha256. Each pin is checked against text that does not hash to it.
    narrow = all(not is_exempt(r + ".other", n, "{}") and not is_exempt(r, n, "{}")
                 and not is_exempt(AREA + "__selftest__.json", n, json.dumps({"x": n}))
                 for r, _, n in EXEMPT_BARE)
    return {"synthetic_path_extracted": caught, "and_is_untracked": fake not in tracked,
            "bare_states": dict(bare, **{"lost.err": lost}), "exemptions_narrow": narrow,
            "control_fires": bool(caught and fake not in tracked and bare_ok and narrow)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rev", help="evaluate a git revision instead of the working tree")
    ap.add_argument("--historical", action="store_true",
                    help="report whether this fires on the cases that motivated it")
    ap.add_argument("--json", action="store_true", help="emit a JSON receipt")
    ap.add_argument("--strict", action="store_true",
                    help="exit 3 on ANY unresolved citation, not only on a change to the pinned set")
    ap.add_argument("--list-unresolved", action="store_true",
                    help="print every UNRESOLVED citation and the set's count/sha256")
    a = ap.parse_args(argv)

    root = repo_root()
    ctl = self_test(root)
    r = scan_full(rev=a.rev, root=root)
    findings, unresolved = r["findings"], r["unresolved"]
    hist = historical_cases(root) if a.historical else None
    pinned = (len(unresolved) == UNRESOLVED_COUNT and r["unresolved_sha256"] == UNRESOLVED_SHA256)
    # A historical --rev is compared with nothing: the pin describes the working tree.
    unresolved_fails = bool(unresolved) and (a.strict or (not pinned and not a.rev))

    if a.json:
        print(json.dumps({"findings": findings, "n_receipts": r["n_receipts"],
                          "n_deliverable_paths": r["n_paths"], "bare_states": r["bare_states"],
                          "unresolved": [{"receipt": f, "citation": n} for f, n in unresolved],
                          "unresolved_sha256": r["unresolved_sha256"],
                          "unresolved_matches_pinned_inventory": pinned,
                          "control": ctl, "historical": hist, "rev": a.rev or "working tree"},
                         indent=1, sort_keys=True))
    else:
        where = a.rev or "working tree"
        st = r["bare_states"]
        print(f"RECEIPT-ARTIFACTS :: {r['n_receipts']} receipts scanned at {where}, "
              f"{r['n_paths']} deliverable-area artifact path(s), {len(findings)} missing")
        print("  bare-filename citations: " + ", ".join(
            f"{k} {st.get(k, 0)}"
            for k in ("TRACKED", "MISSING", "OFF-AREA", "BY-PATH", "UNRESOLVED", "EXEMPT")))
        if unresolved:
            tag = ("pinned inventory, UNCHANGED" if pinned else
                   f"DIFFERS from the pinned inventory ({UNRESOLVED_COUNT} / "
                   f"{(UNRESOLVED_SHA256 or 'none')[:12]})")
            print(f"  NOT GREEN: {len(unresolved)} citation(s) UNRESOLVED -- NOT CHECKED ({tag}); "
                  f"sha256 {r['unresolved_sha256'][:12]}. `--list-unresolved` names them.")
        if a.list_unresolved or (unresolved and not pinned and not a.rev):
            for f, n in unresolved:
                print(f"    UNRESOLVED {n}  <- {f}")
            print(f"  UNRESOLVED_COUNT = {len(unresolved)}\n"
                  f"  UNRESOLVED_SHA256 = \"{r['unresolved_sha256']}\"")
        if not ctl["control_fires"]:
            print("  *** the positive control did not fire; this check is not evidence ***")
        for x in findings:
            print(f"  FAIL {x['artifact']}\n       named by {x['receipt']} but not tracked "
                  f"({x['why']}). If it is a deliverable, `git add -f` it; .gitignore excludes "
                  f"*.npz/*.out/*.err/*.log.")
        if hist:
            print("\n  -- would it have caught the cases that motivated it? --")
            for h in hist:
                v = {True: "FIRES", False: "does NOT fire", None: "unresolvable"}[h["fires"]]
                print(f"    {h['rev']:12s} {v:14s} {h['desc']}")
    if not ctl["control_fires"]:
        return 2
    if findings:
        return 1
    return 3 if unresolved_fails else 0


if __name__ == "__main__":
    sys.exit(main())
