# stage0fetch fence and plants at M f67ff013 (cov2d, 2026-12-12)

M = f67ff01319069adeae86eb2d6753c8bf4513c835 (#2111 merged). connect_tapestage.sh at M: sha256 4c00b743….

| file | what |
|---|---|
| fence_stage0fetch.py | the fence, sha256 c46dcdd7… (D01 PROBE-REWRITE revision) |
| fence-out-real-f67ff013.txt | the real fence at M: one RESULT line, `RESULT: CLEAR` |
| plants_stage0fetch.py | the plants file AFTER the plant-82 fix (sha256 5f34e4b8…); the run-1 file was c2302546… |
| plants-run1-378.txt | run 1, all 378 plants + baseline + fail-closed, 09:27:42Z–10:49:03Z: 377 OK, 1 MISS (plant 82) |
| plants-rerun-plant82.txt | the targeted rerun of plant 82 alone (PLANTS_ONLY), 10:49:21Z–10:50:01Z: OK, ALL PLANTS TRIPPED |
| stale-want-check.txt, stale_want_check.py | D01 sweep for stale want-strings |
| times.txt | start/end/rc of both runs |

## Plant 82 (acting director's ruling, option a)

- Plant: `INVENTORY central sha changed` (plants file line 288).
- Old want: `central / of_inputs rows`.
- New want: `central / of_inputs / bkg_dump rows`, the gate that actually tripped in run 1 (fence line 575, renamed when
  the bkg_dump item was added at rev e44c32bb). Run 1 shows that plant with rc=1, 4 gates, that gate among them; the
  want-string was stale, not the fence.
- The only other change to the plants file: a `PLANTS_ONLY` filter (exact names, one per line) for a targeted rerun.
  The fence is unchanged at c46dcdd7.

## D01 sweep for the same kind of stale want-string

`stale_want_check.py` lists every literal plant whose want is not a literal substring of the fence source (86 of the 285
literal entries; most are messages composed at run time) together with that plant's run-1 verdict. All but plant 82 are
OK in run 1, meaning their want matched a gate the fence at c46dcdd7 actually emitted; the 93 generated plants were all
OK too. Plants hit: 1 (plant 82), so the rerun set is plant 82 alone.

## Result

378/378 = 377 tripped in run 1 (plants-run1-378.txt) + 1 tripped in the rerun of plant 82 (plants-rerun-plant82.txt).
Two runs, not one.
