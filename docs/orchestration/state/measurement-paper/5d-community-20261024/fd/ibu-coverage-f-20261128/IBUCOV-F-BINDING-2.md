# IBUCOV-F-BINDING-2: one M for the CPU pilot package and the GPU reproduction

This is the director's binding of 2026-11-30, written by tier3-design. It replaces BINDING-1's M and binds the GPU
package (`gpu-bulk/`) under declaration §15 amendment 5. **The terms are BINDING-1's plus amendment 5.** Every connect
still needs its own cov2d ack (where the declaration requires one) and its own GO from the director.

## The ruling (the director, 2026-11-30)

From now on, IBUCOV-F connects use M = `ac6d62579211e6ca5141c52ff281b1f13d1e8650` (the merge of #1539). That covers
the CPU stage, pilot and fetch-pilot under BINDING-1's terms, and the GPU estimate, repro and fetch-repro under
amendment 5.

**Why one M.** The GPU driver requires its local checkout at M, and the repro also requires the NERSC deploy's HEAD to
equal M. The CPU stage deploys whatever M it is given, as long as its pins hold. So the re-stage and the GPU connects
must share one M, and that M must contain `gpu-bulk/`, which BINDING-1's `199c524a` does not.

**Caps.** 56.4 node-h for CPU (m3246) and 100 GPU node-h (m3246_g), held separately.

**Order.** The order is the manifest fetch, the removal package, the re-stage, the CPU pilot, and then the GPU repro.
The repro gates on a completed pilot, so it is never submitted early just to queue.

## What is bound

Every sha256 below was computed with `git show <commit>:<path> | shasum -a 256`.

**Unchanged from BINDING-1** (identical bytes at `199c524a` and `ac6d6257`):
- `ibucov_f_connect.sh` `2fbd339427f7d63e289521e8ea113abb7af0a849ef6fb8831a7b7969f3afa74e`;
- `ibucov_f_remote.py` `38eb409945a03f1d807d3e6502ea4e39caf1605ed065b68d9dd30e1675e8e729`;
- `ibucov_f_decide.py` `b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34`;
- `ibucov_f_jobs.py` `0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327`;
- `ibucov_f_readout.py` `eaadc323098b18f8a93b450186e3ed1daf56a1c8a3ffe40b8737bb36c08acb6c`;
- `ibucov_f_unit.py` `1da3097d402f106ee860d04d5f8ea5ebe70c9e668aae75af87e79ce9e1d022d4`;
- `config.json` `aabae6a4e94cceb227a2c85853955079de3f63f6920f10dfa3f136d3bf141c1d`.

**Changed: the declaration.** `IBUCOV-F-DECLARATION.md` is now
`151616f219bf3c45961ead943fe5fddfb378145b05b15089319d93a7b041b79c` (it was `64f5e344…`). The change is append-only:
33 lines added and none removed, which is §15 amendment 5 (the GPU reproduction).

**New: the GPU package** (absent at `199c524a`):
- `gpu-bulk/ibucovf_gpu.py` `894f3e351d403a4b76fff72628a9495cd166c5b8a75fce0bc2fcc0727a70eb52`;
- `gpu-bulk/ibucovf_gpu_connect.sh` `412e305611e2cae14035180fd777b4d11d24dd85b9e42244d41c286b344ba369`;
- `gpu-bulk/ibucovf_gpu_connect.template.sh` `66845b0141d014355b2c5b74a1998c9fdf670376c9968a48ae87456d2d1ff70e`;
- `gpu-bulk/make_gpu_driver.py` `a5ff11701315336f07a9db64bf69be3ef01f9a6ce43a04900854303730ae5c90`.

The package's review evidence is in `gpu-bulk/README.md`: 50 tests, 61/61 mutants killed, and three Grok reads.

## What each GO covers

The connects run from a clean, detached checkout of M, with `IBUCOVF_LOG` set:
- CPU, as BINDING-1: `ibucov_f_connect.sh stage | pilot | fetch-pilot <OUT> ac6d6257…`. On 2026-11-29 at `199c524a`, the purge
  ran, and the first stage stopped at the quota gate (92.3 % > 90 %) before any NERSC write
  (`receipts/connects-20261129/`). The re-stage at this M follows the pscratch removal.
- GPU, as amendment 5: `gpu-bulk/ibucovf_gpu_connect.sh estimate | repro | fetch-repro <OUT> ac6d6257…`.
  - The estimate ran on 2026-11-30 (`gpu-bulk/receipts/estimate-20261130/`).
  - The repro needs a completed CPU pilot at this M.

**Not covered:** the GPU bulk driver, which comes after the repro passes and the pilot's reprice.

## Disclosure rule

As in BINDING-1: cov2d's condition 3 applies. No IBU grade, count, label or "APPROXIMATE…" outcome word appears in
shared text outside the ibu-coverage folders, and none reaches tune-generator.
