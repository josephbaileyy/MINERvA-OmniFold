# ll5d-pilot-part-20261210: the LL5D pilot part (INACTIVE package)

The design is `DESIGN.md` and the scope `SCOPING.md`. This README holds only the package's re-pin records. The package
is not a live launch package: `check_login_pins` does not list it as ACTIVE (the director, 2026-12-16). Its successor
`ll5d-datacentral-mprime-20261213` generates its own login and connect from these files (`make_dc.py`). Launching
this package again would need a fresh GO.

## Re-pin 2026-12-16: ENSEMBLE-DECLARATION.md revision 4.8 (ibu-chi; the director's ruling on §0.1)

DIR-RULING-INPUTS-139-REBIND-20261216 adds a line beside ENSEMBLE-DECLARATION §0.1, which makes revision 4.8.
`login_part.sh`'s BOUND block pinned the declaration, so the director ruled: fix now and re-pin with a record, never
defer to protect a pin.

- `login_part.sh`: the ONE BOUND row `ENSEMBLE-DECLARATION.md` is changed from `d931bfd7991861e432d6ff02ea638e5ff25f7907fa9773cfc6054ec5c5900db2`
  to `8eaa04c5de1e73f61c962294ac7ed5b77f3cfa5de081283deb2922619ca931e9`. The file's sha256 goes from `4379b7be…` to
  `08b6c63e2e647260ca39e8ac9e5cf5474199e3b56ed78678f610ec740c271f84`.
- `connect_part.sh`: `SL_SHA` is changed to that login sha256. The file's sha256 goes from `4a9b9cd0…` to
  `7c3ecdaadbb0cc2453fdc7d53365066903f6c3bae7a7deaadbdf387042360b74`.
  The old values stay in the committed run records of `ll5d-pilot-part-run-20261211/`, which record what ran.
- Both rows were changed by hand, not by `make_pilot_part.py --write`, because the generator cannot run at main:
  - `make_pilot_part.py --check`/`--write` stop with `ValueError: too many values to unpack (expected 2)` at
    `mlt.build(...)`. Its dependency's return signature changed after this package.
  - `test_pilot_part` is red at clean main `4f5e7267` with 72 failures and errors in 69 tests: 48 are that ValueError,
    and 18 are the VM's `/` failing the plain-directory gate.
  - The failure set is IDENTICAL before and after this re-pin, so the re-pin adds none. It is pre-existing, and the package is
    inactive. It is tracked as KNOWN_ISSUES KI-137 (owner: ibu-chi, due 2026-12-21).
- The successor is unaffected: `make_dc.py --check` prints the same output before and after (CHECK PASS), and
  `test_dc` runs 136 tests OK.
- D01 (`git grep -l <sha> -- '*.sh' '*.py' '*.json'`): the old declaration sha is in 0 files, and the new one in 1
  (`login_part.sh`).
