# CLOSURE-139, section 7: the five full generator truths, amendment 1

By note-exec, 2026-12-23, as the director asked. **In force only once the director has bound it by this file's sha256.** RECORD.md names the ruling and its date.
It changes two rows of the task list in `FIVE-TRUTHS.md` (sha256 `166cf6010877542ac1cca6db22faab381035c821643e1b0223bac9ba3533241a`) and that file's last line. **Everything else there holds as it is,** and its bytes stay as they are.

**Why:** the setup runs that the first line names stopped on 2026-12-23 at their input check, before any experiment. They made none of the 80 half-simulation files. The runs are submitted a second time, with changed programs and
another setup file (JOINT-139, amendment 3). This text was written before that submission.

| task list | was | is now |
|---|---|---|
| `nd-unfolding/joint139/setupjobs139.py`, commit | `c7e36f6f3a76a18345505f3be35b66620c3d7233` | `a4ba72c59a2325fd1d84ead58841fd7a81b491d9` |
| the same, sha256 | `c4ae1e98f3fcd5037c164e461ce099b0cf482907068a1fa2b5a1c47cd1952cbb` | `51cca69f3289d07930380d984f9b07608111e803cf7f0ed1f2e78310fb144a70` |
| `setup.in.json`, commit | added by `1f4ddb1acf2632eb76cd3356d81cb2947dc81e53` | changed by `ba4fa06424f7c4161edc6039e1d7e80d4e52742a` |
| the same, sha256 | `e3a81a39251e3de033fb03d4d5ef6f4939ec311b0391eef1a41f6160a0f072d7` | `9a7ca524335bb4749149ac67c1370fd06ea93d3a185fbf5c0509a73a13592948` |

**The line below takes the place of the last line of `FIVE-TRUTHS.md`,** which no longer opens anything. It allows the same and no more. With the change of `setup139.py` that comes
with this text, `shifts` also checks the setup file itself. The products come back with `setup.json`, which the submission made from `setup.in.json` by putting the run's folder in place of `@PW@`. `shifts` puts `@PW@`
back, compares the sha256 with the one below, and opens nothing if it is another. This file isn't changed after binding, because `setup139.py` checks its sha256.

TRUTHS-FIVE BOUND setup.in.json 9a7ca524335bb4749149ac67c1370fd06ea93d3a185fbf5c0509a73a13592948 opens the 80 half-simulation files to setup139.py shifts only
