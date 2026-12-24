# Fix study, clarification 4: the smooth candidates have no data edge-prep and no D-STRAD step

**By:** the tier3-design lane, 2026-12-21. The director asked for this as a tier3 clarification
(FIXSTUDY-STEP-WALK-1221, item 5). It follows clarifications 1–3 (C2, C3′, C4).

**Applies to:** `FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac714959105b9fa…`), §3.3 (D-STRAD), §3.4 (edge sets),
§7 (data use), §8 (the G5 row), and Amendment 1. Candidates C2 (H-RFF), C3′ (H-SPL) and C4 (H-MLP). It was read at
origin/main `2d4f3e6c299d6bd7a20a5b19a5a3733a9c189cb2`.

**Nothing here changes C1's route.** C1 keeps its data edge-prep (§3.4), its D-STRAD count on data (§3.3), and each
step's own director's GO.

## The question

§3.3 says D-STRAD is read "on data, before G5". §8's G5 row, priced per candidate, says "data edge-prep step first
(§3.4)". Read alone, those two lines could seem to put both steps on every candidate's route to G5. They do not.

## The reading

**1. For C2, C3′ and C4, data edge-prep and D-STRAD do not apply.** Each candidate's route to G5 is G3 → G4 → G5,
with the data fence and the director's GO for G5 (§1.2, §7). It has no edge-prep step and no D-STRAD step before G5.

**Why:**

- **Their scope is the fixed-edge construction.** Both steps sit in §3, "Step (iii): PILOT-FB-S, fixed bins placed
  from simulation".
  - §3.4 builds "one edge set per member input" by §3.1's placement rule. Those are the PILOT-FB-S bound lists for
    clf1, the regressor, clf2 and the refinement.
  - §3.5's witnesses bind "every T1 fit".
  - The smooth candidates are the T0 loop with the refinement replaced: "the hybrid: T0 loop; the refinement replaced
    by S-RFF" (§1.1, :80-83).
  - The T0 loop's LightGBM models build their own bins per fit, so they have no fixed bound list. S-RFF, S-SPL and
    S-MLP have no bins at all. So no candidate here has a §3.4 edge set to build on data.
- **D-STRAD has nothing to count against.**
  - Its potential straddlers are rows whose rounding envelope contains an element of "the role and feature's intended
    upper-bound list: the edges, the zero bounds … and +∞" (§3.3).
  - Without fixed edges there is no intended list.
  - The refinements are continuous in their inputs, so a rounding-scale move cannot cross a discontinuity in them:
    - S-RFF is a cosine feature map;
    - S-MLP is a SiLU network;
    - S-SPL is a cubic B-spline basis on strictly increasing knots, which is twice continuously differentiable at
      every interior knot. Rows are clamped to the boundary values, which is continuous (clarification 2, items 1, 3
      and 5; a tied knot is a STOP).
- **§8 prices D-STRAD once, not per candidate.** Its row ("D-STRAD on data … 0.05", one compute-node count) is outside
  the per-candidate rows. The per-candidate G5 row's "data edge-prep step first (§3.4)" therefore binds only a
  candidate that has §3.4 edge sets, which means C1.
- **§1.4 already scopes the fixed-edge witnesses to C1:** "for C1, the effective-partition witnesses of §3.5".

**2. Every smooth candidate's G5 still keeps the following unchanged:**
- §1.4 in full, with the operand set of erratum 2 (FSD-ERRATUM2-1221);
- the PILOT-FB J/J1–J3 witnesses and the identity witness on every data fit;
- one trial per candidate, in the order C1 → C2 → C3′ → C4 (Amendment 1);
- its own director's GO, decision record and Joseph told (FSD header, §7).

**3. The T0 loop's own bin construction is not exempted from anything.** Its rounding sensitivity is the sensitivity
(T0,R) shares. G3 measures it on pseudo-data, and G5 measures it on data, directly. This clarification removes only a
count that has no defined operand for these candidates.

## The smooth candidates' fitted inputs: built from simulation, never from observed rows

- C2's standardization uses "the simulation template rows' mean and SD (pinned)" (FSD §6.2 :530). The module takes
  them as pinned inputs (clarification 1, §6.2 item by item).
- C3′'s knots are simulation-template quantiles: `spl_refine.template_knots(template_feat, …)`
  (`2d-unfolding/spl_refine.py:60-76`; FSD §6.2 :549; clarification 2, item 5).
- C4 uses the same pinned template mean and SD (clarification 3, item 2).
- None of these reads an observed row, so none is a data read, and none needs a data GO.

**Open item for M1's C3′ install (not ruled here).** `refine_stay_positive_spl` takes `axis_knots` and `pair_knots`
as arguments (`spl_refine.py:181`). The install therefore decides when they are built:
- (a) per member input, once, from its unjittered base template rows, and reused for every jitter, replica and probe
  of that member, as §3.4 does for edges;
- (b) per fit.

Clarification 2, item 5 hashes "the two knot arrays" in C3′'s frozen configuration. That reads as (a) for each member
whose template is fixed. Under (a), the data member's knot arrays are a simulation-only prep, and their sha256 is
pinned in C3′'s G5 configuration before its trial, with no data GO. The choice must be stated, with the director's
OK, before C3′'s M1 install is frozen. The C2 and C4 standardization constants raise the same question.

## Consequences

- **Step walk** (`hub/fixstudy-step-walk-20261221/STEP-WALK.md`, row B13): n/a for C2, C3′ and C4, by this
  clarification.
- **The hybrid G5 driver (M5) and its GO:** no edge sha and no D-STRAD count among the preconditions.
- **The freeze checklist** (`hub/tier3-freeze-checklist-20261221/CHECKLIST-C2-C3P-C4.md`): no item changes. It has
  no D-STRAD or edge-prep item for these candidates.
