# The producer root is explicit (ens-build, 2026-12-10)

**What broke.** The pilot-c re-smoke: ens_pvl_unfold's producer directories are `("nd-unfolding/pv-ladder",
"nd-unfolding")`. `ens_capture.origins_after` scanned `Path(dirs[0]).resolve().parent`, which for pvl is
`<repo>/nd-unfolding`. That is not a git top level, so m7's clean writer run got `module_origins_after` pass=false
(member rc 9, job rc 3). s5p, s5n and ll5d_b passed only because their one directory's parent is the checkout. The
line came in `ef599627`, and its only test used the one-dir shape. `tracked_origins` also derived its roots
(`{d.parent for d in dirs}`); for pvl it passed only because `<repo>` happened to be among them.

**The fix (ibu-chi's design, the director's ruling).**
- `producer_first` returns `ProducerDirs`, a list with `.root`: the explicit `--producer-repo`.
- `origins_after`, `tracked_origins` and `check_module_origins` take `root=`. `origins_after` with no root FAILS the
  run ("no explicit producer root"); nothing derives a root.
- All four wrappers store `mods["_producer_root"] = dirs.root` and pass it to both checks.
- `RunMode.check_loaded` refuses `_producer_dirs` without `_producer_root`, and checks only the module entries of
  `mods`.
- §8's re-unfolds run `ensemble_data.py --writer s5p_numerics` (`run_latredump.py:543`), which calls neither check,
  so §8 never hit this. It is re-pinned here only because its login pins the five changed blobs.

**Tests.** `test_code_guard.ProducerRootTwoDirs` (5) loads each wrapper's real `load_modules` on a stub producer
(pvl in its two-dir shape) and tests each rule. One test per wrapper checks that `run()` passes the recorded root
(4). All 9 are RED at `5b3316d5` (`red-at-5b3316d5.txt`; pvl fails with the re-smoke's own error) and green here.
Per file, the 9 ensemble suites pass (293). Run in one pytest process, 57 fail at main as well as here (cross-file
interference, which this change neither causes nor fixes).

**Mutants.** `mutants_producer_root.py`: 14, on a `git archive HEAD` mirror. Run 1 at `677927de`
(`mutants-producer-root-run1.txt`): BASELINE PASS, 14 of 14 killed, each by its intended test. P1 is the bug itself
(re-deriving from `dirs[0]`). One class is not here because it is equivalent: re-deriving inside
`check_module_origins` for the three one-dir wrappers, where `dirs[0].parent` IS the checkout.

**Re-pins in this PR.** §8 `latredump_login.sh` and LL5D `ll5d_login.sh` each pin five of the changed blobs, and
their connect scripts' SL pins move with them (`fill_pins.py --check` and `fill_ll5d_pins.py --check` are current).
`copy_login.sh` pins none of them. Pilot-c's `login_c.sh` pins them too: ibu-chi re-pins it in its own PR after this
merges (the director).
