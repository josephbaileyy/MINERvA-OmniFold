#!/usr/bin/env python3
"""Targeted rev-12 mutants (as rev 11.1's mutants-r111.txt was targeted): the 'r12' entries (the director's five
REQUIRED, the extra r12 ones, and the retargets of rev-11 mutants whose code rev 12 rewrote), the 'r11.1' entries and
'registry: a pair with no sacct row passes'. Every one must be KILLED. usage: python3 run_mutants_r12_targeted.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["MUT_GUARD"] = os.path.join(HERE, "cov2d_condb_guard.sh")
sys.path.insert(0, HERE)
import mutate_cov2d_condb_guard as m
m.MUTANTS = [t for t in m.MUTANTS if t[0].startswith(("r12", "r11.1")) or t[0] == "registry: a pair with no sacct row passes"]
# EQUIVALENT, so excluded (with the reason printed): 'index(j, id "_") >= 1' cannot differ from '== 1'. An occurrence of
# ID_ at position p >= 2 puts its "_" at p + len(ID) >= len(ID) + 2, i.e. inside substr(j, len(ID) + 2), which the
# anchored suffix regex (digits, or a bracket of [0-9%,-]) then rejects; so both accept exactly the same JobIDs.
EQUIV = {"r12: the id prefix unanchored"}
for n in sorted(EQUIV):
    print(f"EQUIVALENT {n}: an ID_ match at p >= 2 leaves its '_' inside the anchored suffix, which then fails")
m.MUTANTS = [t for t in m.MUTANTS if t[0] not in EQUIV]
print(f"targeted mutants: {len(m.MUTANTS)}")
sys.exit(m.main())
