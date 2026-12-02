# FDBIAS Amendment A: the per-truth adapter package v2 (2026-12-02; for round-2 reads and the director's binding)

**By** limitation-resolver, under the director's ruling (b) of 2026-12-02 and the v2 GO of the same day, which followed
the round-1 reads (Grok 1477c69d; codex-school 425e72a8). A0-L (record b5d82620) found:
- three native build truths: nominal, W2, W3;
- two needing adapter (i): W1, stage0c_gibuu;
- five needing adapter (ii): the A7 truths;
- closure_nuwro UNKNOWN.

The GiBUU family is empty without adapters. Nothing in this package changes A0-L's HELD verdict. **The director binds
(i) and (ii) separately, by their own files and shas.**

**v1 stays in place, SUPERSEDED-BY v2.** It is evidence: `../a0l/run/ERRATUM.md` cites `fdbias_truths.py` b48cd039.
| v1 file (unchanged) | sha256 | SUPERSEDED-BY |
|---|---|---|
| `fdbias_truths.py` | `b48cd039c3d7a20ffb438fc12a7aab4531d3fb0ba09ded14d2822b215323315d` | `fdbias_core.py` + `adapter_i.py` + `adapter_ii.py` |
| `test_fdbias_truths.py` | `8e4f022450cc1c2d0ebdf56332623424908f482f9fe936f0cae6f97285dbd8e9` | `test_adapters.py` |
| `mutants_fdbias_truths.py` | `34a6f5f283ebcee29236538a959f3eb54845c8d40b8b30d3f651baf239927c51` | `mutants_adapters.py` |
| `receipts/harness.txt`, `receipts/mutants.txt` | (v1 receipts) | `receipts/harness-v2.txt`, `receipts/mutants-v2.txt` |

v1 is not to be run or bound.

| file | sha256 | role |
|---|---|---|
| `fdbias_core.py` | `4ff601a7013b73bad0ea0d7abadd2f4e5076b808f261805a43e91a33812ed668` | The common core. `open_bound` loads ratios by pin through `../manifest/readset.py`. `adapted()` is the checked call path. It imports neither adapter, and never `s5p_truths`. |
| `adapter_i.py` | `7b6aa3756ace8d7e1fb56ef0f4e47bff64930caf571122daa8a178a50dc91ad3` | Adapter (i): W1 and stage0c_gibuu, model `eavail_shape`, schema `s5n-eavail-ratio/1`. It installs nothing. |
| `adapter_ii.py` | `02eeff6af29259854b625df2b4e6a598cfca26c4d1fdec4d26391a48dbfc1f15` | Adapter (ii): the five A7 truths, `coarse_ratio` or `fine_ratio` through `s5p_truths.install`. Only it imports `s5p_truths`, pinned at `40b6506d…`. |
| `test_adapters.py` | `156d8dec550e5a985afe695d873a99aefa2a7891719b917e9ef6a76ccf03b5bd` | The harness: 31 cases, each with an expected value (`receipts/harness-v2.txt`) |
| `mutants_adapters.py` | `304507a01fdb8414a836f2516708fdc057a07cf2d050bd2f6e78beb3d1fd64bc` | 25 mutants, each killed by its named target test (`receipts/mutants-v2.txt`). One more is listed, not run: **unbound-ok** (drop `Session.ratio`'s unbound-truth refusal) is *equivalent by design*, because the patched `experiment()` behind it refuses the same truth with the same message. |

## The checked call path, and its limits

- `open_bound(truths, adapters)` checks:
  - a clean tree;
  - every pinned code file (core: `fd_1b_toys` 869a65c3, `s5n_pseudo` 8981f97b, `fd_f0_regrade` 0dfa722c, `s5e_candidate`
    bda8c48c, `s5e_deform` 6726ff99, `readset.py`; plus `s5p_truths` 40b6506d when (ii) is enabled);
  - the manifest `c44a1d75…`.

  It then loads each truth's ratio from the manifest by fd_f0_regrade's own pin, parsed from the hashed bytes, and
  checks the schema per class. Its read set is exactly those files.
- `adapted(bound, adapters)` yields a `Session` whose `experiment`, `half_truth` and `truth_weight` supply the bound ratio
  themselves. While the scope is open, `fd_1b_toys.experiment` and `fd_1b_toys.half_truth` also refuse any (truth, ratio)
  pair that is not the bound one, compared by canonical sha256. So a caller who loads W1 and passes the GiBUU ratio
  under W1's label is refused. Nominal must come with None, and a truth not bound in the scope is refused.
- **Single-threaded use only.** The patches are process-global:
  - re-entry and nesting are refused from any thread;
  - calls from a thread other than the opener's are refused;
  - a `from fd_1b_toys import experiment` (or `truth_model`) taken inside a scope keeps the patched object after the
    scope ends. Import modules, never their attributes.

  For parallel work, use separate processes.
- **Patched, and restored on exit whether normal or not:**
  - `fd_1b_toys.truth_model`, `.experiment` and `.half_truth`;
  - `s5n_pseudo.truth_weight` and `.TRUTHS`, only if (ii) is enabled.

  `fd_1b_toys.run`'s native `s5e_candidate.install` is not this package's. The harness applies it first.
- **Separation.** `fd_1b_toys` itself loads `s5p_truths` at import: `fd_1b_toys.py:69` imports `s5p_nullexp`, whose line 61
  imports `s5p_truths`. So it is in `sys.modules` for any driver. Adapter (i) never imports it (checked on its AST),
  never imports adapter (ii), and never installs it.

## What the harness shows

- **Identity:** with both adapters, nominal, W2 and W3 give exactly fd_1b_toys's unpatched outputs, in toy and
  derivation mode, and `truth_model` still answers them as before. This uses synthetic inputs on the real 5D grid.
- **Adapter (i):** the W1 and stage0c_gibuu weights both equal `s5n_pseudo.eavail_ratio_weight` and are non-trivial. W1's
  derivation-mode truth equals `build_full` at that weight.
- **Adapter (ii):**
  - A7_mnvtune's weight equals `s5p_truths.hypothesis_weight`, and it is exactly 1 (finding A).
  - A synthetic coarse ratio exercises `coarse_ratio`.
  - **A synthetic fine npz** exercises `fine_ratio`: the dispatch, every row's weight against an independent cell
    lookup, and the npz digest refusal.
  - **The real fine ρ arrays are untested locally**, because they are on pscratch. <!-- absence-ok: scope of this local harness; the real-rho cases are named A0-N items -->
- **Binding, guard, pins, reads, undo:** see `receipts/harness-v2.txt`. Each refusal is checked by its message.

## Findings and A0-N items

1. **A7_mnvtune is nominal under this construction (ρ = 1 in all 243 cells; pin `ceea00e7…`).** Kept as bound and
   inherited from F0 (`fd_f0_regrade.py:103,135,611`). Both round-1 reads said it DOUBLE-WEIGHTS nominal in the GENIE
   family (2/5 against 1/5). The build-set amendment is drafted separately, for its own read and the director's ruling.
2. **A0-N items (NERSC, read-only, under a fresh cov2d ack and the director's GO):**
   - the 4 fine A7 truths' real-ρ positive cases. Their `rho_npz` paths are listed in each committed fine ratio's
     `rho_npz.path`, and are checked against cov2d's protected-path list first;
   - `s5p_truths.load_fine_rho` hashes the npz and then reopens it (TOCTOU), and `s5p_truths` stays unedited. A0-N reads
     the npz bytes once and checks them;
   - NuWro's fine null allows zero ρ (`s5p_truths.py:256-258`). A0-N checks whether any zero cell meets a required row.

## Price

Unchanged from v1. (i) rides A3's pilot: 2 truths × 3 items, **0.19 node-h**. (ii): 5 truths × 3 items, **0.47 node-h**,
plus A0-N's read-only truth-side read. Both are shares of the 33-item pilot. **CPU budget (the director, 2026-12-02):
price against the m3246 project remainder, 108.2 node-h at 15:37Z (receipt 4efbced1), shared by every lane. Put bulk
work on m3246_g or Delta.**
