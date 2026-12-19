The F0 pre-verdict gate's real output on the committed 20261218 receipts (the fixture for the class verifier).

- Checkout: af2592ab3d343b220c4054fdcd7e2e455b648cdf, the lane head that holds this run's inputs. This directory was added in the next commit.
  The tree was clean before the run (git status --porcelain empty).
- Command, run from gates/, 2026-12-19T05:50:45Z to 2026-12-19T05:50:45Z:
    python3 -I -B f0_preverdict.py --fetch ../fetch-run-20261218/fetch-20261218T232159Z \
        --expect-fetch-sha256 81677b60286f4e1c07d0b50afc9724289ff0154d9718892303ca0399be6c9c17 \
        --submit ../submit-run-20261218/submit-20261218T203233Z \
        --expect-submit-sha256 6408b54680704184bace297aa323a0a1fafd195c6812269eed51fcbf6ba536f6
- Results:
  - rc=1 (rc.txt); stderr was empty.
  - out.txt is the stdout, sha256 76ea6328dc8f3b03bb9f04670504711f5a2452a5c445711e607e50a00538512f.
  - f0_preverdict.py sha256 58b31a9ec66dd4779ff507622a513b46ba0ae133c48cd95873ce42061caffa7d, which is the GATE-RESULT code=.
  - 222 BIND lines. Their sha256, each line with its newline, is 31d7934023d42b09258bbc2e869f22379a53369a2a3492c7671df4bb6113440d; that recomputes the GATE-RESULT bind=.
- VERDICT FAIL is the expected result on this legacy fetch: R-RUNREC fails, and R-INPUT, R-RUN, R-ARGV, R-CODE,
  R-PRODUCT and R-DONE fail for 222/222 with "run record not in the fetch" (gates/README.md). A PASS needs the (B)
  fetch of the HELD PW.
