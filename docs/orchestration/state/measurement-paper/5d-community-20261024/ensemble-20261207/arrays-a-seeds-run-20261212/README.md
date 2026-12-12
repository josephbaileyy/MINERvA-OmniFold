# §7 (A) arrays, class seeds (DEF 135): the run record

The run of the package `../arrays-a-20261210/` (class `seeds`, 80 members, the DEF 135 reproduction of the committed
C_seed references) at M `f0fdc911aaf4b631ab58e8b3cacd925991b4a42e`, launcher `connect_arrays_a.sh` sha256
`38c43d77e2e281da255d3af277a9a434578d7387b276aee581a33a19f9bc9e21`. Every OUT here was committed before it was read.

| Step | GO | Record |
|---|---|---|
| Debug smoke | DIR-GO-ARRAYSA-SEEDS-DEBUG-20261212 | `debug-20261212T020959Z/` (job 63049284, `ensarradbg_see`) |
| Debug fetch | DIR-GO-ARRAYSA-SEEDS-DEBUGFETCH-20261212 | `fetch-20261212T024651Z/`, `packing-fetch-20261212T024651Z.txt` |
| Verdict | ruled PASS by the director (2026-12-12) | `debug-verdict-20261212.txt` |
| Submit | DIR-GO-ARRAYSA-SEEDS-SUBMIT-20261212 | pending: (a) the debug PASS is MET; (b) LL5D re-smoke 4's main + repeat terminal |

## The plan's time basis (the director's ruling on the debug verdict, 2026-12-12)

The smoke confirmed the plan: every member step was under 999 s (799 s × 1.25). The seeds steps are slower than the
basis: 904.3–924.3 s (driver clock), the slowest 924.254 s, which is **15.7 % over pilot-c's 799 s basis** and 74.7 s
under the 999 s bound. The universes class's slowest debug step was 803.3 s (`../arrays-a-run-20261211/
debug-verdict-20261211.txt`). The director accepted this as within the plan: the four seeds steps span about 2 %, so a
999 s crossing needs a member about 8 % slower than any seen. At the measured maximum, main's 4,500 s TL holds its 4
waves at 3,724 s (83 %).

**For the next seeds-class plan (DEF 139):** use the MEASURED 924 s step as the basis, not 799 s (the director,
2026-12-12).
