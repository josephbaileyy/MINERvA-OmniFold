# The one run of HADRONIC-COV-135

The coverage test of the five hadronic spectra in the 135 MeV pseudo-experiments, as `../DECLARATION.md` and `../AMENDMENT-1.md` define it. This page says what ran, not what came out.

- **Run once,** 2026-12-24, 09:09:22Z to 09:13:28Z, return code 0, from main at ba0b814b83dacd3d906a17ba3984d28f9c0aa9ae.
- **Program:** `nd-unfolding/v2_hadronic_cov_run.py run`, sha256 `d40d28ce06ab949832aad2a6514c56aa30897f5b4b1a0a2ae596c4c74a1b7048`, on the director's line of the same day.
- **Its only text output:** "controls passed: 1 2 3 4 5 6; files read at their sha256: 9968", and the three sums below.
- **Committed unread.** The director opens it first.

| file | sha256 |
|---|---|
| `bins.tsv` | `77c46b8300fb40b1211352c45d5dafb2f9ded775f33345b4f2ac05e20ba5e899` |
| `readout.json.txt` | `f5feb52eb0c5da7610d49e8ee3d5b086388c79f749705e53f7c7b04cf021a358` |
| `controls.json.txt` | `c9c4671a7e2e7a9dcb4cb9ac8770e178cdd01cd9ffc84a364ca3cb5c891de37f` |

The program wrote the last two as `readout.json` and `controls.json`, and `controls.json.txt` names them that way. They end in `.txt` here so that the results index doesn't copy their numbers. The bytes are the same.
