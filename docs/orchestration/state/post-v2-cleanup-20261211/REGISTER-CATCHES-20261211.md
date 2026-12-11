# Rule register, stage 2: catches and misses, 12-10/11

Author: tier3-design, 2026-12-11, for the compute-director. This is a read-only companion to
`~/director-tools/hub/RULE-REGISTER.md` (162 rows read at 09:4xZ 12-11). It does not edit the register.
For each register row it records what TONIGHT's evidence (2026-12-10 00Z to 2026-12-11 ~09:41Z) shows
the rule did: whether it caught something, missed something, or had no event.

## Verdicts

| Verdict | Meaning |
|---|---|
| CAUGHT | The rule or its check stopped a defect of its class tonight. |
| MISSED | A defect of the rule's class got through, or the rule was not followed. The fix is noted where there was one. |
| BOTH | Both of the above happened in the window. |
| APPLIED | The rule was used, and there was nothing to catch. |
| NO EVENT | The rule was not exercised in the evidence read. |
| UNCLEAR | The evidence cannot decide. The cell names what would decide it. |

Totals: APPLIED 51, CAUGHT 14, BOTH 22, MISSED 18, UNCLEAR 2, NO EVENT 55. Total 162; the build script fails if
any register ID is missing or extra.

## Sources and limits

- `D:<n>` means line n of `~/director-tools/hub/resume/director.md`, the director's dated log. Lines 999-1607
  cover the window. Every D cite was mapped by script and spot-checked against the file. PR numbers are
  from `gh pr list` (102 PRs updated since 12-10).
- Eight log lines in the window were not read because they name protected material: D:1192, 1195, 1242, 1245,
  1253, 1339, 1372 and 1578. K08 and K09 may be incomplete for that reason.
- Lane resumes and receipts were not audited. cov2d's and ibu-chi's resumes are under this lane's read ban;
  the others were not read. So NO EVENT means no event in the director's log, not proof that none happened.
  E04 and Q05 in particular need a receipt audit.
- Times are UTC, as the log gives them. The director's 20:4xZ-21:1xZ labels on 12-10 are typed estimates,
  corrected at D:1328.

<!-- absence-ok: "NO EVENT" and "missed" cells describe what the director's 12-10/11 log records about operational rules, not a claim that a physics result does not exist -->

## What tonight says about the rules

1. **The heaviest miss class is fixtures that never touched the real path.** L01, C18, C22, N04 and R09 all
   point at the same incidents:
   - §8 run 1 exit 3: a fake wrapper hid the roots guard (D:1165).
   - LL5D smoke 1 defects (a) and (b) (D:1528).
   - The T1 probe's set -u exit, hidden by a stubbed setup (D:1301).
   - eav139 C-EXACT under the wrong environment (D:1168).
   - The T0 spec covered only argv inputs, so rho_npz was never staged (D:1335).

   Each failed cheaply on NERSC or in smoke, except T0 full (2.22 CPU node-h) and §8 run 2 (cancelled after
   20 min on GPU). The real-path tests added afterwards (#2027, #2034, #2029) reproduce the failures
   red→green.
2. **The second cluster is the cap gaps.** D08, Q07 and N03 share one case: §8 ran unwatched from 17:27Z to
   20:41Z, and its start+10 was lost (D:1326, D:1331). The backup rule now exists, but it has not been
   exercised.
3. **Several gates were found defective live, though all failed closed.** Two examples:
   - The login pins were not checked in CI before #1953 (C08, D:1008).
   - cov2d guard r11 refused every window once arrays were live (R18, D:1484).

   Both now have planted trials.
4. **Disk and duplicate sessions recur.** C14, D14, D15 and D18 cover four disk warnings, including the VM at
   100% (D:1189), and two duplicate lane owners (D:1400-1402).
5. **Read caps look too tight, not too loose.** C19 and E05 are the evidence:
   - #2016 took 18 reads and #2025 took 9 rounds, and each round found real defects (D:1562, D:1543).
   - #2016's reads 13-18 stayed MEDIUM although each one closed new defects, which E05 says should have
     moved the next read to HIGH.

   This is input for the post-v2 "too heavy / too weak" review, not a verdict.
<!-- absence-ok: scope statement about which rules tonight's log exercised, not a claim that a result does not exist -->
6. **Rules with no event tonight (NO EVENT, 55) are untested by tonight's evidence.** That includes most of
   the desk rows K01-K21: K21's known breach is dated 12-09, outside the window.

## Rows

<!-- absence-ok: verdict cells report what the director's 12-10/11 log records about operational rules; C20 quotes a wrong absence claim that was corrected, it does not make one -->
| ID | Verdict | Tonight's event | Cite |
|---|---|---|---|
| E01 | APPLIED | Joseph put model/effort with ops; ops kept the director's critical-path floor in its decision 1. | D:1462 D:1463 |
| E02 | CAUGHT | HIGH reads found new defects: #2034 read 6 (hard links to sealed inodes), eav139 MAT read (4 rounds to CONFIRMED). No matched medium read, so the catch is not attributable to the effort level. | D:1591 D:1516 |
| E03 | CAUGHT | MEDIUM closure reads kept finding real defects: #2016 reads 13-18 each closed new ones; the verify package reached GO-READY at MEDIUM read 9. | D:1562 D:1543 |
| E04 | NO EVENT | Many read lines name model+effort (TASK-13 gpt-6.2-sol medium; Copilot gpt-6-luna; mai-code-2-flash). Others name only the account ("HIGH read 3 on school2"). Receipts not audited. | D:1471 D:1250 D:1333 D:1579 |
| E05 | MISSED | #2016 reads 13-18 stayed MEDIUM although each closed NEW defects; the rule says the read after a new defect goes HIGH. The director had just narrowed HIGH to new blockers outside accepted classes. | D:1531 D:1522 D:1562 |
| E06 | APPLIED | check_lane_effort.py built and tested (model+effort, planted negatives); refreshed lanes spawned at high. No violation seen. | D:1465 D:1480 D:1545 |
| E07 | NO EVENT | No change of tier3's effort recorded in the window. | - |
| E08 | NO EVENT | fs4-readout ran on bailey FABLE on 12-10 (~07Z), before the rule (12-11 03:18Z). No Fable lane after it. | D:1132 D:1463 |
| E09 | APPLIED | Refreshes at due points: tier3 (329k), cov2d (272k, fresh context), ibu-chi (291k, after its PR:head). | D:1050 D:1051 D:1414 D:1426 D:1502 D:1545 |
| E10 | APPLIED | spawn_fresh_lane.sh and spawn_lane.sh now pass --effort (default high); later spawns carry it. | D:1464 D:1465 |
| E11 | NO EVENT | - | - |
| E12 | NO EVENT | Superseded in the window: Joseph removed the 07-06 max-model policy. | D:1461 D:1478 |
| O01 | MISSED | Stage 1 found AGENTS.md:99-108 still reserving compute decisions for Joseph (stale vs DECISION-20261130c/-20261209e). Fixed by #2021 (merge 6f4ffbb7). | D:1477 D:1493 PR #2021 |
| O02 | APPLIED | ops_merge_gate.py live on #2018: rc 1 (no Phase 2 activation), as designed. | D:1480 |
| O03 | NO EVENT | Note PRs went through director-note throughout; the RC12 lane mix-up was about a lane, not note ownership. | D:1040 |
| O04 | APPLIED | note/v1 rounds merged under director-note with exact heads relayed (#1967, #1977, #2031). | D:1134 D:1219 D:1572 |
| O05 | MISSED | Director-note's REPLY.md requests went unseen ~04:35-05:31Z (two PR:heads); a :13/:33/:53 poll cron fixed it. Earlier the first IAP write failed rc 1 before the file channel was set and verified. | D:1520 D:1234 D:1236 D:1246 |
| O06 | APPLIED | Lane B's stage-1 register went to the director, who routed findings (ops tests, tier3 doc PR, desk for Joseph). | D:1469 D:1476 D:1477 |
| C01 | BOTH | Caught: R1 hosted FAILED (S1 inventory missing); #2010 FAILED (exemption ratchet 30 != 31); #1970 had no hosted run (CONFLICTING) and was refused. Missed: #2020 was queued before its CI was read (zsh set-- slip); SUCCESS was confirmed afterwards. | D:1173 D:1435 D:1228 D:1495 |
| C02 | NO EVENT | Not audited. PR:head lines usually carry head + run id. | - |
| C03 | NO EVENT | No local CI was run. | - |
| C04 | NO EVENT | Hosted runner apt-zsh failures (#2001 attempt 1, #2004) were runner infrastructure; both reran green. | D:1394 D:1405 |
| Q01 | UNCLEAR | Order applied at real caps (codex-school capped 02:00Z -> school2; Joseph set the full order 02:42Z). fs4-readout's ref-free read 1 (a v2 critical read) went to Copilot after a Grok limit; its time relative to 02:00Z is not recorded. | D:1440 D:1443 D:1449 |
| Q02 | APPLIED | Copilot first for routine reads (ibu-chi T1 second reader; LR's Copilot reads). | D:1199 D:1212 |
| Q03 | APPLIED | codex-personal was requested and declined by Joseph, so not used. LR's move to personal (12-09 22:58Z) was verified from Joseph's words. | D:1010 D:1448 D:1449 |
| Q04 | APPLIED | Grok lines marked SUPERSEDED in lane briefs. | D:1492 |
| Q05 | NO EVENT | Not audited against receipts (see E04). | - |
| Q06 | CAUGHT | ops probes found Grok unusable (HTTP 429) while openusage showed 0%; removed from the order before a critical read relied on it. | D:1491 D:1492 |
| Q07 | BOTH | Caught: the cov2d window held across the 16:4x cap was routed to its successor first. Missed: §8 start+10 and end checks were lost across the 17:27-20:41Z cap (see D08). | D:1275 D:1326 D:1331 |
| O07 | APPLIED | The director held LR's final-members smoke on the LL5D rerun-check finding, then lifted the hold on a cited caller grep. | D:1528 D:1532 |
| O08 | NO EVENT | - | - |
| O09 | NO EVENT | fs4-readout was a new lane, not a director. | D:1132 |
| O10 | APPLIED | Outside contact left to Joseph: Zenodo RC12 upload, the Overleaf 'Pull GitHub changes' for Ben, asking MINERvA about IMD, an allocation request. | D:1043 D:1120 D:1311 D:1333 |
| O11 | MISSED | LR committed and pushed ssh-keygen -L cert output (c1-cert.txt). Ruled not a credential; removed from the receipts PR; main had 33 more listings (kept, exempt by exact path). Hook #1965 (73b94ab7) now refuses them. | D:1122 D:1124 PR #1965 |
| O12 | CAUGHT | check_director_addr caught literal socket addresses in resumes (ibu-chi.md:6, tier3-design.md:574, ens-build.md:2); each was fixed. | D:1240 D:1337 D:1338 D:1334 |
| O13 | APPLIED | Questions to Joseph went as non-blocking items with defaults (codex-personal; IMD definition). | D:1260 D:1448 |
| O14 | NO EVENT | eav139 81768 exited before the handover message arrived; nothing was lost. | D:1402 |
| O15 | NO EVENT | - | - |
| O16 | NO EVENT | Grok was removed from routing on 12-11; the rule is moot. | D:1492 |
| C05 | CAUGHT | Actual merge state was checked before requeue: the false chain STOP 'no merge line' on #1966 (GitHub MERGED); #1939 network STOPs (head re-checked, attempt 3). | D:1261 D:1044 D:1045 |
| C06 | NO EVENT | No unapproved workflow PR. A latent gap (approval keyed by PR number, not head) was found by stage 1 and fixed: ALLOW_WORKFLOW_PR=<PR>:<head>. | D:1039 D:1111 D:1476 |
| C07 | APPLIED | Trial merge + manifest + Seeds before merges, e.g. #1982/#1993 on ef5181c0 (manifest rc 0, seeds rc 0). | D:1282 |
| C08 | BOTH | Missed: #1905/#1907/#1917 moved bound blobs and hosted CI ran no login-pin test, leaving 4 logins stale at main (12-09/10). Caught after hosted gate #1953 (a39cbbd5): #2004 bounced (LOGIN-PINS FAIL); #2010 bounced twice (FAIL 2; rc 97 conflict). queue-after now runs pins on the trial under merge.lock; first live use #2012 pins_rc=0. | D:1008 D:1111 D:1112 D:1362 D:1429 D:1445 D:1476 D:1487 |
| C09 | CAUGHT | Exact-path pin checks found stale pins: pilot-c 32/5 stale after #1952; login_c 2 tables not at head; #2010 login_f SUMS not ACTIVE. ACTIVE->FROZEN kept current (pilot-c #1976; §8 #2000). | D:1013 D:1070 D:1429 D:1206 D:1345 |
| C10 | NO EVENT | No rebase, amend or force-push recorded. | - |
| C11 | NO EVENT | - | - |
| C12 | MISSED | #1961 carried a stale MANIFEST (a silenced, nonexistent --write flag); §8 check_packing output was missing from committed receipts (added in #2000). Both caught later by review. | D:1134 D:1326 D:1345 |
| C13 | APPLIED | #1980's local gate ran at the pre-merge head, so the hosted run at the exact head was taken as the gate. | D:1232 |
| C14 | MISSED | Worktree growth twice drove disk warnings (7 new worktrees -13 GB/45 min; ibu-chi 4 worktrees). Standing rule set: one working + one launch worktree per lane. | D:1133 D:1397 D:1447 |
| C15 | APPLIED | Removals were lsof/process-checked and never --force; lane-b removed only after lsof + ancestor + clean. (The director removed 4 idle worktrees of other lanes, each clean and pushed.) | D:1056 D:1140 D:1403 D:1570 |
| C16 | BOTH | Caught: director re-measures of shas before every GO (e.g. login_c 2 pins not at head). Missed: the director proposed changing the A2 header to BOUND although DECISION-20261209b had bound A2/A3 (that edit would have broken check_sources); tier3 declined. | D:1013 D:1030 D:1386 |
| C17 | BOTH | Caught: universes verdict states bytes/wall as DERIVED, not counted; desk corrected 'with uncertainties'. Missed until corrected: desk's claim that LightGBM already ran CPU-only on GPU nodes (one log line). | D:1576 D:1357 D:1313 |
| C18 | BOTH | Caught: the ORIGINS check ran real load_modules and was RED at 5b3316d5. Missed: tests stubbed the setup (T1 probe set -u), faked the wrapper (§8 exit 3) and faked LL5D callees (smoke 1). | D:1053 D:1165 D:1301 D:1528 |
| C19 | BOTH | Cap applied: #2010 'no read 7'; #2034 'one more HIGH = LAST'; A3 'no further read'. Cap exceeded: fs4 #2016 took 18 reads and verify #2025 9 rounds, and each round found real defects. The cap looks too tight for first packages (stage-2 input). | D:1429 D:1591 D:1373 D:1562 D:1543 |
| C20 | MISSED | The director told Joseph no 5D-on-published-grid result existed; proj5d-published-20261207 did. Corrected next entry. | D:1153 D:1155 |
| C21 | APPLIED | 33 cert listings on main kept and exempted by exact path; nothing rewritten. | D:1124 |
| C22 | BOTH | Missed: bound ensemble blobs moved without re-pinning callers (PIN BREAK); the allowed-roots guard broke run_latredump (§8 exit 3); the exact-product-set rerun-check (3305e3b0f) broke member_checks (LL5D smoke 1). Caught: #2004's bound-blob change was refused by LOGIN-PINS until callers were re-pinned. | D:1008 D:1165 D:1528 D:1362 D:1364 |
| C23 | BOTH | Caught fail-closed: fence printed 'FENCE: CLEAR' vs required 'RESULT: CLEAR' (refused); bare jobid.txt --out refused; masked remote tar rc checked by command. Missed: the director's typed entry times (20:5x-21:1xZ) were really before 20:47Z, relabelled; LR header time wrong. | D:1118 D:1142 D:1239 D:1328 D:1391 |
| C24 | NO EVENT | - | - |
| C25 | NO EVENT | - | - |
| C26 | NO EVENT | No local CI. Mutant campaigns are under D16. | - |
| C27 | APPLIED | Each refusal stopped that attempt and the cause was repaired: #2004 waiter killed and re-pinned; #2010 x3 re-pushed; #1969 MANIFEST conflict re-merged. | D:1172 D:1362 D:1429 D:1445 |
| C28 | BOTH | Caught: the receipt-author hook needed a lane identity on the director's merge commit (af58113c). Missed: #2028's merge commit was made under the default identity with no hooks (checks re-run, noted). | D:1016 D:1584 |
| C29 | APPLIED | ibu-chi's edit to test_check_login_pins went through director review in #1976. | D:1206 |
| C30 | APPLIED | #1946 hosted CI was dispatched explicitly (run 48453071027). | D:1051 |
| C31 | APPLIED | The absence-claim pre-commit check flagged the C6 design ('never started'); a scoped absence-ok waiver went in §0 of C6-TESTKIT-DESIGN.md (9cc92075). | tier3 lane/launcher-inventory-20261211 @9cc92075 |
| N01 | BOTH | Caught: the C1 window was refused locally on the fence-output mismatch before any NERSC contact. Missed: fs2_div 62939335 was submitted on a windowless ack, absent from cov2d's registry, so every window refused (cancelled under GO). | D:1118 D:1119 D:1034 D:1035 |
| N02 | BOTH | Caught: fs2_div's protected inputs (of_inputs_5d.npz, bkg_dump.npz) were found at ack and staged; ensarra*, ensvrfy* and fs4_t1_ notices were acked. Missed: fs2_div's windowless family (see N01). | D:1009 D:1034 D:1290 D:1446 D:1554 |
| N03 | BOTH | Caught by smoke before production: pilot-c origins bug (re-smoke FAIL); LL5D 3 defects (smoke 1). Missed: T0 smoke lacked the row kinds that failed T0 full (2.22 node-h); §8 run 3 live start+10 not done (30-min spacing + cap); T1 probe failed in 21 s. | D:1052 D:1528 D:1325 D:1326 D:1296 |
| N04 | BOTH | Missed: eav139 pilot C-EXACT premise (uproot in root_6_28) proven only locally; T1 probe set -u premise tested on a stubbed setup. Caught: LR's 'ls -d 2>/dev/null' fetch line replaced fail-closed at review; /pscratch realpath premise PASS on real records. | D:1168 D:1301 D:1146 D:1130 |
| N05 | CAUGHT | Gates fired: (iii) G2 wall-projection STOP (31 s); T0 full [stab] STOP (secondary to the real failure). Caps rebound formally (12 -> 15 -> 30 CPU node-h; binding-2 cap rulings). | D:1149 D:1171 D:1305 D:1309 D:1424 |
| N06 | CAUGHT | Fences held: fs2_div protected inputs; (iii) derived files opening protected originals by path (erratum 3); ens_capture.SHARED scan gap gated; T0 entry audit hook refused the unstaged rho_npz open at runtime. | D:1009 D:1034 D:1101 D:1335 |
| N07 | APPLIED | Failed or refused windows got one diagnosed retry: ssh 255 on hotspot; status rc 2 pre-connect (OUTDIR; JOBIDS args); guard r11 array-row refusal stopped windows until rev 12. | D:1047 D:1265 D:1295 D:1484 D:1504 |
| N08 | BOTH | Missed: eav139 C-EXACT ran under root_6_28 without uproot (pilot 1 FAILED 11:0). Caught/applied: pilot 2 start+10 verified py310/uproot 5.6.9/numpy 2.2.6; ORIGINS check on callee origin. | D:1160 D:1168 D:1268 D:1053 |
| N09 | APPLIED | OUTs committed unread throughout (e.g. b734fefa, 79aa9c74, 9994f065). | D:1033 D:1089 D:1509 |
| N10 | NO EVENT | - | - |
| N11 | APPLIED | Inconsistent scheduler states questioned (sacct JobHeldUser vs squeue Priority); m3246 balance read as an upper bound. | D:1145 D:1296 D:1311 |
| N12 | APPLIED | Cancels only under a named director GO: fs2_div 62939335; §8 run 2 main/repeat (DIR-GO-LATREDUMP2-CANCEL). | D:1034 D:1035 D:1229 D:1237 |
| N13 | APPLIED | Hotspot/travel: curl check before any NERSC step; Joseph home on Wi-Fi recorded. | D:1012 D:1046 |
| N14 | CAUGHT | LL5D debug GO blocked at scoping: plan.json null fields and gates ll5d_pilot_part/a3_binding/a2_binding/rerun_class_pass refuse, so the pilot part was built first. | D:1348 D:1349 |
| N15 | NO EVENT | - | - |
| N16 | NO EVENT | - | - |
| D01 | APPLIED | Status pushed by ops via the wrapper (62913f6, cert line). | D:1540 |
| D02 | CAUGHT | test_public_refusal.sh found the public check accepted a socket/local path (schema.py fixed). ops: 0 matching lines in 196 status-site commits, so nothing was disclosed. | D:1480 D:1481 |
| D03 | NO EVENT | - | - |
| D04 | APPLIED | Cap projections carried n; the director declined to act on n=2 fits (00:39Z, 03:41Z). One plan used an n=1 fit as a conditional (16:01Z). | D:1263 D:1425 D:1432 D:1481 |
| D05 | APPLIED | Failures dated by sacct start/end (e.g. pilot-c re-smoke 01:03:19-01:26:38Z). | D:1047 D:1417 |
| D06 | BOTH | Idle lanes got pull-forward work (eav139, LR, ens-build, fs4-readout, tier3), but eav139 sat idle 1.6 h and tier3 1.7 h before it, past the hourly check. | D:1068 D:1540 D:1523 D:1322 |
| D07 | APPLIED | No pauses/moves at OVER; the 22:39Z moves were on real STALLED lines with reset >1 h. | D:1241 D:1397 D:1403 |
| D08 | MISSED | §8 main/repeat ran unwatched 17:27-20:41Z through a cap; the backup rule was adopted afterwards from this case. | D:1326 D:1331 |
| D09 | CAUGHT | ens-build 83100 was TERMed only after its mutant pid 47527 exited, so the campaign was not killed; ops checked children before TERMing ops 96168. | D:1400 D:1407 D:1332 |
| D10 | BOTH | Missed: no watchdog for personal (LR) until started; school watchdog ALLOW lacked fs4-readout. Caught: 12-11 17:33Z expiry found and all 3 extended (--until 1797271200); hourly check_watchdogs.sh. | D:1170 D:1436 D:1437 D:1438 |
| D11 | NO EVENT | - | - |
| D12 | APPLIED | meter_cap_watch planted-condition test (ops). | D:1480 |
| D13 | MISSED | 22:08Z 12-10 status query found no (A) array package and no owner on the critical path; the step-7 class verify on NERSC was also unowned (04:43Z). Both owned afterwards; check_v2_owners.py. | D:1368 D:1375 D:1506 |
| D14 | MISSED | cov2d plants scratch grew to 20.9 GB (one QDIR per plant not deleted); tier3 2.4 GB temp clone. Cleared by literal path. | D:1133 D:1300 D:1302 |
| D15 | MISSED | Hub VM disk reached 100% ~09:25Z 12-10 with no prior alert; director-note freed 32 GB; ops asked for a VM floor. | D:1189 |
| D16 | APPLIED | Campaigns ran under the 2-campaign ceiling and slot order (load 7.3-10/10 recorded). | D:1358 D:1416 D:1533 D:1553 |
| D17 | UNCLEAR | Laptop campaigns over 10 min ran locally (tier3 ~16 min, ens-build ~45-60 min, eav139 ~1.2 h); whether each was VM-eligible is not recorded. | D:1019 D:1386 D:1412 D:1421 |
| D18 | MISSED | Duplicate owners: bailey ens-build 57980 and eav139 57961 opened while the school sessions still worked. Resolved as standby/handover. | D:1400 D:1401 D:1402 |
| D19 | NO EVENT | - | - |
| D20 | APPLIED | Waiters and old sessions stopped by recorded pid (waiter 1727, waiter 95789, sessions 43783/27391/41111). | D:1228 D:1241 D:1362 |
| D21 | APPLIED | Estimates split machine/lane/gates (fs4-readout T0 tests 0.3/2.5/0.5 h). | D:1099 D:1341 |
| D22 | APPLIED | TASK-13 headless on school2 with cwd, private TMPDIR, stdin closed. | D:1471 |
| D23 | APPLIED | Delta reads on excerpt packets ('excerpts only'). | D:1423 |
| D24 | NO EVENT | - | - |
| D25 | NO EVENT | - | - |
| D26 | NO EVENT | Network flakes on hotspot handled by curl checks, not the Wi-Fi test. | D:1044 D:1045 |
| D27 | MISSED | A stale-mtime REFRESH row for rc12-rewrite in the ops feed (session already exited). | D:1167 |
| D28 | NO EVENT | - | - |
| D29 | NO EVENT | - | - |
| D30 | NO EVENT | - | - |
| D31 | NO EVENT | - | - |
| D32 | MISSED | A zsh set-- slip queued #2020 before its CI read; merge_chain printed a false STOP 'no merge line' on #1966. | D:1495 D:1261 |
| R01 | APPLIED | The register campaign started with owner, due time and stage gates; #2016's read budget was set. | D:1468 D:1531 |
| R02 | BOTH | Caught: verdict receipt marks bytes/wall DERIVED. Missed: check_packing output absent from §8 receipts until #2000. | D:1576 D:1326 |
| R03 | NO EVENT | - | - |
| R04 | NO EVENT | - | - |
| R05 | NO EVENT | - | - |
| R06 | APPLIED | Overleaf pushes recorded with old..new heads and ls-remote, pushurl re-disabled (01:36Z, 10:37Z, 11:24Z 12-10). | D:1043 D:1203 D:1219 |
| R07 | APPLIED | RC12 rename: bytes unchanged, replay verify PASS py3.12+3.11, negctl 23/23. | D:1062 |
| R08 | APPLIED | An author's rejection of a BLOCKER required an independent delta read (#2012 A1/A2 CONFIRM); LR's §7.2 reader uses independent code. | D:1422 D:1453 D:1434 |
| R09 | MISSED | Fixtures missed the real path four times: stubbed setup (T1 probe); fake wrapper (§8); T0 spec covered only argv inputs (unstaged rho_npz, 2.22 node-h); T0 smoke lacked the failing row kinds. C6 testkit #2029 and the 12-class T0 queue tests are the response. | D:1301 D:1165 D:1335 D:1325 D:1342 |
| R10 | CAUGHT | A 2:47 verify of ~46 GB was challenged; counts turned out derived, not measured, and the receipt says so. C-PUBLISH row-by-row check of #1961. | D:1569 D:1576 D:1104 |
| R11 | NO EVENT | The register grew to 162 rows; no playbook trim in the window. | - |
| R12 | BOTH | Missed then caught: the G4(c) union first counted 12 unsupported J members (corrected to 22). Caught: m1-float64 refused as a duplicate product identity. | D:1126 D:1139 D:1479 |
| R13 | APPLIED | Director handoffs via BRIEF files (11:35Z, 16:30Z update) and checked director.addr. | D:1224 D:1227 D:1274 |
| R14 | APPLIED | Joseph decided the undefined-truth definition; IMD-as-signal delegated and ruled with cites. | D:1260 D:1333 |
| R15 | MISSED | Joseph had to correct 'app D' to 'App A' (appD_* prints as Appendix A). | D:1496 |
| R16 | APPLIED | Relayed widenings (M01a-c) were not treated as approval; co-author approval recorded 'per Joseph'. | D:1393 D:1561 D:1566 |
| R17 | APPLIED | P1 REUSE x3 verified from receipt before the T0 full request; the step (iii) rerun witness diff was ruled on committed json. | D:1205 D:1272 |
| R18 | BOTH | Applied: guard r12 deployed after the OLD guard failed 29 plants; queue-after pin step planted stale pin rc 1; P01 filter ALL TRIPPED. Missed: guard r11 had no array-row trial, so it refused every window once arrays were live. | D:1503 D:1476 D:1568 D:1484 |
| K01 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K02 | NO EVENT | Relays reached the director marked 'via desk' / 'RELAYED'; first-line form not checked. | D:1561 D:1563 D:1566 |
| K03 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K04 | APPLIED | Desk corrected its own claim (LightGBM on GPU nodes) to the single log line it rests on. | D:1313 |
| K05 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K06 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K07 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K08 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K09 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K10 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K11 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K12 | NO EVENT | Joseph's status questions were answered by the director; desk's reads not visible here. | D:1365 |
| K13 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K14 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K15 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K16 | APPLIED | Joseph: the compute-director may spend the allocation; cap 15 -> 30 CPU node-h ruled. | D:1309 |
| K17 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K18 | APPLIED | Joseph put model/effort with ops; the director withdrew its tiers as a ruling. | D:1462 |
| K19 | APPLIED | codex-personal asked for and declined by Joseph; not used. | D:1448 D:1449 |
| K20 | NO EVENT | No desk event for this rule in the director's 12-10/11 log. | - |
| K21 | NO EVENT | The known event (desk search surfacing blinded comments) is dated 2026-12-09, outside this window. None recorded 12-10/11. | register K21 row |
| L01 | BOTH | Missed: fake wrappers hid §8 exit 3 (roots guard, 12-10) and LL5D smoke-1 defects (a)(b); a stubbed setup hid the T1 probe set -u exit. Caught after the rule: RealDataRoots/FetchTails (#2034), RealRerunCheck (#2027), RealMemberChecks (1662-row manifest, mutant killed with the smoke-1 signature); C6 #2029 (24 real-callee tests, mutants 10/10 and 11/11). Test-environment note: GNU stat/find are absent on macOS, so C6 needs host shims. | D:1165 D:1301 D:1528 D:1530 D:1541 D:1579 PR #2029 (bb9daa0b) |
| L02 | BOTH | Missed: pilot-c's --gres=none fix not carried to §8 run 2 (members serial; run cancelled after 20 min); fetch defect (c) still in final-members fetch_f.sh:35-41 (found by the inventory, not a sweep). Caught: ens-build's sweep found the LL5D packing bug before any GO (#1993); a caller grep cleared final-members of the rerun-check bug. | D:1229 D:1235 D:1269 D:1532 D:1548 |
| L03 | MISSED | The motivating case, before the rule: run_latredump was 'safe' until ensemble_data gained its roots guard (§8 exit 3). The same exposure was recorded for ll5d-launch (inventory F3). No new event. | D:1165 D:1548 D:1549 |
| L04 | CAUGHT | Found at design time (C6 R6: fill_ll5d_pins.py:34 globs nd-unfolding/ensemble/*.py). #2029 put all test files in <pkg>/c6/; hosted LOGIN-PINS OK; no bound file changed. | D:1551 D:1581 PR #2029 (bb9daa0b) |
| M01 | MISSED | director-note broadcasts with tmux send-keys on the VM (desk report). Director-bailey types only into its own pane (/remote-control, 11:38Z 12-10 and 04:03Z 12-11). | D:1231 D:1489 D:1559 |
| M01a | APPLIED | The relayed widening was recorded and not acted on without Joseph's direct word. | D:1561 |
| M01b | APPLIED | The attribution line was withdrawn; the director keeps messages by default and does not answer prompts in peer panes. | D:1563 |
| M01c | APPLIED | Recorded, not adopted by director-bailey; no prompt answered from another session in the log. | D:1566 |
| P01 | CAUGHT | Filter self-test ALL TRIPPED, clean PASS; the drop-derivative mutant was MISSED (register row). No outside send in the window. | D:1567 D:1568 |

## Addendum (second commit): receipt audit for E04/Q05, and the two UNCLEAR rows

Requested by the director after the first commit. The rows above are left as first committed; the verdicts below
replace those for E04, Q05, Q01 and D17. Revised totals: APPLIED 51, CAUGHT 14, BOTH 22, MISSED 22, UNCLEAR 0,
NO EVENT 53 (total 162).

### Read-record population

- Read records added to main since 2026-12-10T00:00Z: 57 directories holding a reader's output (report, header,
  run or command file). Two kinds:
  - 48 Codex records;
  - 9 Copilot-only records.
- Listed from `git log origin/main --since=2026-12-10T00:00:00Z --diff-filter=A` with the usual exclusions; run,
  stage and realchain directories were dropped.
- Fields were scanned by script over every file except the prompt, then spot-read (arrays-a read-r1 header,
  refree read-13, final-members README).
- final-members' 7 reads (#2010) have no read directory. Its README §§ "Second read 1" and "Delta read 1-6" record
  account, model and effort in each heading, but commit no report or command.

<!-- absence-ok: field-count audit of committed read records (which header fields a record carries), not a claim that a physics result does not exist -->
| Field | Codex records (48) | Copilot records (9) |
|---|---|---|
| account | 48 | 9 |
| exact model | 48 (gpt-6.2-sol) | 9 (resolved from usage.json; --model auto passes none) |
| effort | 48 (Codex header "reasoning effort: high/medium") | 1 (eavail139 b2-a2-r2, --reasoning-effort) |
| exact command (argv) | 2 (step4 t0-code read-codex-school-1; latredump inputroot-fix read-1) | 3 (t1-probe, latredump gresfix, eav139 diag-copilot-1) |

### E04: MISSED (Copilot reads)

- **Codex:** every record carries the exact model and effort.
- **Copilot:**
  - 8 of 9 records carry no effort.
  - All 9 pass no model: they use `--model auto`, and the model is only known afterwards, from usage.json.
  - Three of these are reads the director ruled on: ibu-chi's IMD/Ref [7] records and the T1 readout second read.
  - The Copilot part of refree read-1 is a tenth case, inside a Codex directory: mai-code-2-flash, no effort.
- **Records with no read directory at all:** #2034 reads 3-6 (PR open) and cov2d's reads (not read: ban).

### Q05: MISSED (command)

- **Account and model:** recorded in all 57 records and in the final-members README.
- **Exact command:** recorded in 5 of 57.
  - Codex records usually keep only the CLI header (workdir, model, sandbox, effort), not the argv.
  - So the packet path and flags (`-C`, `-c model_reasoning_effort`, `--sandbox`) cannot be replayed from most
    records.
- **The family-count half of the rule:** NO EVENT. No record counts codex-school plus codex-school2 as two
  independent families. Their reads are sequential rounds, not a claimed pair.

### Q01: MISSED (resolved from the read-1 record)

- **Read 1 of the reference-free leg** (refree-leg-20261210/read-1, committed in f16f6958047d8e058004103506463bcaec45683d
  at 2026-12-11T01:57:25Z):
  - It ran on codex-school (gpt-6.2-sol, high) and stopped with "Your workspace is out of credits" after 178,889
    tokens (codex-school-and-grok-no-report.txt). That was a real school limit.
  - The next step in the order was codex-school2. Instead the lane probed Grok (free limit) and ran a targeted
    Copilot read (mai-code-2-flash).
  - Its own DISPOSITIONS.txt says the full-packet questions had "NO second reader yet".
- **Read 2** (cf3c0c75) then ran the full packet on codex-school2 at high, so the miss cost one round, not a
  missing read.
- **Timing:** the director logged the codex-school session cap at 02:00:12Z and "per rule, critical reads now on
  codex-school2" (D:1440). Read 1's limit came minutes before that line, under the same rule.

### D17: MISSED (probable)

**Campaigns over 10 min that ran on the laptop** (receipts and the director's log):

| Campaign | Time | Where it ran | Cite |
|---|---|---|---|
| ens-build pilot-part mutant run 3 (35 mutants) | 23:35:39 to 00:17:26Z, ~42 min | | mutants-run3.txt |
| ens-build pilot-part mutant run 4 (53 mutants) | ~60 min | | D:1423 |
| fs4-readout refree 124 mutants | about 1 h | laptop mirror /Users/…/wt-ens-refree-mirror | mutants-refree-leg.txt:2 |
| eav139 release mutants | 08:14:27 to 08:47:15Z, ~33 min | | release-mutants-20261211/README.txt |
| eav139 (A) campaign (257+75) | ~1.2 h | | D:1421 |
| tier3 T0 fix clean-clone campaign | 22:00:02 to 22:15:47Z, ~16 min | | t0-fix/receipts-aff61292 |

<!-- absence-ok: scope of which local campaigns this audit assessed, not a claim that a physics result does not exist -->
- The director's approvals name them as local runs, against the laptop load ceiling (D:1358, D:1412).
- tier3's C6 mutants ran 08:49-08:53Z, under 10 min, so they are not counted.
- cov2d's guard-r12 154 mutants are not assessed: read ban.

**Eligibility, judged from the rule's three exceptions** (H/resume/ops-director.md:66-80; H/VM-PARITY-20261209.md:35-45):
- **No NERSC, cert or COVFIX touch:** the runners are test-only.
- **No macOS-only tool:** the runners use none. C6 has GNU paths and needs no BSD stat.
- **No hard-coded laptop python:** mutants_pilot_part.py, mutants_final_c.py and mutants_eavail139_b2.py take
  `sys.executable`. None is on the VM record's hard-coded list.

So by the rule's own terms these were VM-eligible. No receipt records an exemption or a reason for staying local.

**Why "probable":**
- Test-level dependencies were not checked file by file. The T0 campaign used a LightGBM 4.6.0 venv and numpy
  2.2.6 besides the laptop's 1.26.4, which the VM may lack; the rule allows adding them at the laptop's version.
- The receipts do not record the host.

A decisive check is a dry run of one of these campaigns through vm_parity.sh at its committed head.
