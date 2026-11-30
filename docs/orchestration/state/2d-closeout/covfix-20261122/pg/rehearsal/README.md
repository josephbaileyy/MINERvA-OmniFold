# COVFIX PG rehearsal gen-spec (cov2d, 2026-11-28)

`gen-spec-rehearsal.json` is the gen-spec that covfix_pg.py takes in the synthetic-seal rehearsal. Its sha256 is
`c3daad1f086a5385e85ee62eb4d0ccb986fdd9384e3c751a5ae05e99ddd15f99`. The rehearsal binding pins it in
`--gen-spec-sha256`.

## Where each value comes from

The director named main `e8e1e10d28fad478ba2393f579247551ab1333b1` (#1472, round 11) as the deploy commit on
2026-11-28. Every value below is read from that commit's objects.

| key | value | source |
|---|---|---|
| `command` | `/pscratch/sd/j/josephrb/covfix-pg/deploy-e8e1e10d28fa/3d-unfolding/genie/pg_generate.sh`, with no arguments | The director confirmed the deploy path on 2026-11-28. covfix_pg appends `--workdir W --seeds W/seeds.json` itself. |
| `command_sha256` | `430112ac…` | `pg_generate.sh` at the deploy commit |
| `tunes` | G21_11a_00_000, G18_02a_00_000 | README-pg.md's seeds.json, and the required patterns |
| `env_keep` | HOME, SLURM_JOB_ID, SLURM_CPUS_ON_NODE | README-pg.md, "Environment it needs" |
| `env_set` | `PG_DEPLOY_PIN` = the deploy commit (first); `PATH=/usr/bin:/bin` | README-pg.md. pg_generate.sh:65-68 refuses unless the deploy's HEAD is `PG_DEPLOY_PIN` and `git status --ignored` is empty. That makes the pin cover pg_verify.py (`4e8754f1…`) and the rest of the deploy. |
| `required` | 131 patterns, 263 files | `../gen-spec-required.json` at the deploy commit (`8b7c4ed9…`), parsed and compared equal |

Neither list names `TMPDIR` or `SCRATCH`.

`GENIE_COMPAT` is not set. pg_pins.json's `compat_libs` directory is `/global/u2/j/josephrb/.genie_compatlibs`, which
is setup_genie_v3.sh's `$HOME` default, as in B3. `ROOT628_*` is not set either.

## The deploy: binding conditions (the director, 2026-11-28)

- **(a) A git checkout.** It sits at exactly the path above, with HEAD = the deploy commit, and is clean, ignored files
  included. It cannot be an unpacked archive, because pg_generate.sh runs `git rev-parse` and `git status` in it.
- **(b) The gen-spec file stays outside the deploy.** An untracked file inside it makes pg_generate.sh refuse.

Creating the deploy is a NERSC write. It gets its own GO in the rehearsal binding.

## Receipt

`check_gen_spec.py` takes covfix_pg.py, covfix_seal.py, pg_generate.sh and gen-spec-required.json from the deploy
commit's git objects. It runs four checks:

1. Each value above against those objects.
2. covfix_pg.load_spec on the same bytes. Only the command path is pointed at the local copy of pg_generate.sh,
   because the Perlmutter path is not on this laptop's filesystem. HOME and both SLURM names are set.
3. **Control 1:** a wrong pin must refuse.
4. **Control 2:** a missing env_keep name must refuse.

`check_gen_spec.out.txt` holds one run: ALL PASS, exit 0.

Three altered copies of the gen-spec were also run once, outside the receipt, and each made the check exit 1. They
changed the u=1 tune to G18_10a_02_11b, one required count from 7 to 6, and PATH to add `/usr/local/bin`.

No secret is involved here. The synthetic passphrase, seed base and salt are made only at the run, under the
rehearsal's Keychain terms.
