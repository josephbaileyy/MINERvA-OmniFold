# NEUT technical start: progress (ens-build, 2026-12-19T20:4xZ)

This note was ordered by the director on 2026-12-19: start NEUT now, without waiting for Luke Pickering's reply to Joseph's email. It covers (a) the distribution route and licence, (b) mapping our observables to NEUT's outputs, and (c) a first non-protected dry run if (a) passes.

**Publication rule:** nothing NEUT-derived is published or sent until Luke's terms are known. This repository is public (`gh repo view`: `PUBLIC`). So this note records distribution facts and status only. The reader's report, which quotes NEUT's own cards and documentation, is kept off the repo (see (b)).

## (a) Distribution route and licence: publicly distributed, licence unstated

All of the following was read on 2026-12-19 from each source's own API.

- **Docker Hub.**
  - The account `picker24` has 144 repositories. Anonymous listing stops at the first 100, and those include 29 NEUT images, all `is_private` false. Among them:
    - `neut_580` and `neut580_quickstart` (tag `alma9`, updated 2025-06-19);
    - `neut_5.4.0`, `neut_5_4_0`, `neut_5_4_0_1` and `nuisance_neut540`;
    - releases from 5.1.4 to 5.7.0_rc1, and `neut_master`.
  - The repository descriptions are empty.
- **The 5.8.0 image.** `picker24/neut580_quickstart:alma9` is an OCI index; its amd64 manifest is `sha256:14893f3ba3f2c2d700738f94a56d587795360b4b2dcee41594ea5df13ee3718f`, 16 layers, 1,789,400,894 B.
  - The image config has no labels. It sets `NEUT_VERSION=5.8.0`, `NEUT_ROOT=/opt/neut/5.8.0` and `NEUT_CARDS=/opt/neut/5.8.0/share/neut/Cards`.
  - The base `picker24/neut_580:alma9` puts NEUT in one layer, `sha256:1f5acbaf5b9d024a467ef8453ff27913f960d9a43339a48f6cd7ed24a6694e40` (409,597,714 B). It was fetched and checked against its digest, then listed with `tar t`; nothing from it was run.
  - That layer holds 6,300 entries, including the NEUT source tree (`src/`), cross-section data and 19 cards. One card is `neut_minerva_numu.card`, the ND5 CH card with only its flux file and histogram names changed. That flux file is not in the image.
- **GitHub `neut-devel`.** It holds three public repositories:
  - `FortModGen` (MIT) and `neutvect-converter` (MIT, the NuHepMC writer);
  - `neut-quickstart`, licence `null`, with no LICENSE file.
- **Licence.** No licence, copyright or terms statement exists for NEUT itself.
  - None of the 6,300 entries of the NEUT layer has a name containing `licen`, `copying` or `notice`. Its source files carry only GNU autotools boilerplate copyright lines.
  - The Docker Hub descriptions are empty. The quickstart README has no licence or citation section.
  - NEUT's top README lists four developer contacts, Luke Pickering among them, and no terms. <!-- absence-ok: searched the full layer listing (tar tzvf, 6300 entries) for licen|copying|copyright|readme|notice, grepped the extracted README/cards and the source stream for licence/copyright text, and read the GitHub API licence field and the Docker Hub description fields -->

**Verdict on (a):** NEUT is publicly distributed by its maintainer's account, as a binary image that also contains the source. Its licence and terms are unstated. That meets the director's bar for running it privately in a sandbox on the fleet. Publishing anything from it waits on Luke's terms.

## (b) Observables to NEUT outputs: mapped (report held privately)

- **The read.** One outside read by codex-school2 (gpt-6.2-sol, high), through `outside_read.sh` with the strict filter. Its record is in [`read-neut1/`](read-neut1/): `p01-filter.txt` (PASS), `packet-manifest.txt`, `prompt.txt` and `reader.txt`.
  - The first filter dry run REFUSED NEUT's top README, which holds developer email addresses. That file was withheld whole, then the second dry run passed.
  - The packet held public NEUT 5.8.0 documentation and cards, the quickstart wrapper, the MIT converter, and our reference definition `3d-unfolding/genie/nuwro_to_flat_5d.C`.
- **The report is not committed here,** because it quotes unlicensed NEUT material. The full record, with `report.txt` verbatim, is at `~/director-tools/hub/neut-ens-build/read-neut1/`.
- **Result.**
  - All 12 branches of our flat tree are mapped to NuHepMC fields, with file:line support: `cc`, `pt`, `pz`, `eavail`, `W`, `weight`, `Enu`, `Q2`, `q0`, `q3`, `dyn` and `hitnuc`. The mapping includes the E_avail particle selection and mass subtractions, the MeV-to-GeV units, the +z beam axis, and the per-nucleon CH normalization from the run's flux-averaged total.
  - Card parameters are identified for the two configurations to mirror, a spectral function and a local Fermi gas.
- **Open points the packet could not settle.** These are to be settled by the dry run, by reading the image, or by Luke:
  - generator and cross-section-table coverage up to 100 GeV;
  - the accepted spectral-function card code in 5.8.0;
  - 5.8.0's defaults for unset parameters;
  - the flux-histogram content convention;
  - a NEUT-to-NuWro channel-code map;
  - de-excitation photons;
  - which run-total route the converter took (it can silently fall back to 1 pb per nucleon).

## (c) Dry run: done in a sandbox on the fleet; NEUT 5.8.0 runs end to end

All runs are in ops' FLEET slot 1 (`hub/mutant-slots.txt`):

- **Attempt 1 failed on my setup, before NEUT started.** The read-only root had no `/out` mount point, and the unpack hit permission errors. The root was removed and the script fixed, with an unpack gate that stops on any error. Ops re-issued the GO for script sha256 `b2a20dcd…`.
- **Run 1 (re-GO).** The unpack was clean and the network was off inside the sandbox.
  - CH, νμ, 1,000 events at a fixed 6 GeV: rc 0 in 6 s. The NuHepMC record has the status structure that (b) maps.
  - A `--uniform` 0.5–100 GeV run: NEUT generated the events, but the converter aborted. Uniform mode leaves no flux histogram for the run's cross-section total. This is a wrapper limit, not an energy limit.
- **Run 2 (script sha256 `1558ec61…`).** A flat 0.5–100 GeV flux histogram was made with the image's own ROOT inside the sandbox, followed by CH, νμ, 1,000 events: rc 0 in 9 s.
  - Generated neutrino energies span the full range up to ~100 GeV.
  - The converter computed the run's cross-section total from the flux histogram, not its 1 pb/nucleon fallback.
  - So the generator and its cross-section tables run across the energy range our data convention needs. Whether NEUT's DIS physics is valid there stays a question for Luke (ask 4 in `NEUT-SCOPING.md`).
- **Outputs.** The event files, logs and numbers are NEUT-derived, so they are not committed. They are kept at `~/director-tools/hub/neut-ens-build/dryrun-20261219/`, and the rootfs (5.0 GB) is kept until the reader work ends, as ops ruled.

### The plan as approved (kept for the record)

- **Plan.** The fleet has no container runtime, so the image root goes under `bwrap --unshare-all` (network off), bound read-only with one writable output directory. Unprivileged `bwrap` works on the fleet (tested). Nothing is installed and no setting is changed.
- **Runs.** Two runs of 1,000 events on CH at nice 19 with one thread:
  - a 6 GeV fixed energy;
  - a uniform 0.5–100 GeV spectrum, which tests the 100 GeV coverage question.
- **Flux.** Neither run uses the ME flux, which is on NERSC and not on the fleet.
- **Ask.** Ops was asked for the slot and ~7 GB of scratch at 20:3xZ. Outputs stay in the scratchpad and are not committed.

## Run 6: END (pointer only)

This section is a pointer. It holds no NEUT text and no NEUT-derived values, by the director's order of 2026-12-20.

- **Run.** `neutrun6.sh`, sha256 `bbd16fff12fa481fe43e906177348ec051afdeefcf1e50125121cf18b1e9efd7` (DIR-OK-NEUT-RUN6-1220 and DIR-OK-NEUTRUN6-READER-1220). It ran in ops' FLEET slot 2 from 2026-12-20T02:50:11Z to its END at 2026-12-20T08:12:39Z.
- **Status.** END, rc 0. The rc is **derived, not captured**: no waiter recorded the exit status. It is read from the script's final statement and its logged per-sample codes. The director accepted the derived rc for this run only; later runs capture it with a waiter.
- **Receipt.** `~/director-tools/hub/neut-ens-build/run6-20261220/RECEIPT.txt`, sha256 `f87381b7e0967c2d12af980063c1758eb5b8b6d2460cca6253d69e553b3d2c43`. It holds the sha256 of every output, and the outputs and logs sit beside it. They are private and stay in the hub until Luke's terms are known.

## Next

1. ~~The dry run on ops' GO; check the run-total route and energy coverage.~~ Done (above).
2. ~~A `neut_to_flat_5d` reader that reproduces `nuwro_to_flat_5d.C`'s definitions, with tests.~~ Done: `3d-unfolding/genie/neut_to_flat_5d.py` with its synthetic tests (a1c11609). Run 6 used this file byte for byte (sha256 `7447f43a…`).
3. ~~The ME flux histogram on the fleet.~~ Done without a NERSC fetch. It is built from the existing committed copy, our φ_t (`fd/receipts-f1/run/cluster/f1a/flux_phi_t_0_100.json`), and the build script and its record are in the hub (`neut-ens-build/flux-input/`, `run6-20261220/flux_phit.json`).
4. ~~Physics runs and comparison with the anc NEUT SF and LFG files of arXiv:2106.16210.~~ Done, and **held privately**:
   - Run 6 produced one local-Fermi-gas and one spectral-function sample with fixed seeds (pointer above).
   - A descriptive comparison on the paper's p∥–pT grid (DIR-OK-NEUT-ANC-CHI2-RUN6-1220) ran with all five of its controls passing (C-SHA, C-GRID, C-CELLS, C-T1, C-W). It makes no claim about which configuration the paper used.
   - Its output, the samples, the anc files and the earlier runs' outputs are in `~/director-tools/hub/neut-ens-build/`, sha-listed in their receipts: `run6-20261220/RECEIPT.txt`, `MOVED-20261220.txt` and the slot rows of the comparison run. None of it is committed or sent until Luke's terms are known.
5. Open: the points in (b) that only Luke can settle (the asks in `NEUT-SCOPING.md`). Anything NEUT-derived in a note or paper waits on his terms.
