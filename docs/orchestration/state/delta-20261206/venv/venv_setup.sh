# Delta one-time venv setup (director's GO after probe 2). Fed as:
#   ssh -o BatchMode=yes delta 'bash -l -s' < venv_setup.sh
# Writes ONLY under /work/hdd/bhvk/jbailey2/minerva-runs/ (never /work/nvme). The venv dir must be new.
# requirements.lock is sent inline below (its sha256 is checked); --require-hashes pins the exact wheel.
set -u
ROOT=/work/hdd/bhvk/jbailey2/minerva-runs
VENV=$ROOT/venv-cp31212-np1264
LOCK_SHA=1df61873c1dd6517b399b30f8ab458814e06f12d35fa16ad4e8e0a8c3c3dea3d
fail() { echo "REFUSED: $*"; exit 3; }
echo "utc_start $(date -u +%FT%TZ) host $(hostname)"
[ -d /work/hdd/bhvk/jbailey2 ] || fail "/work/hdd/bhvk/jbailey2 missing"
mkdir -p "$ROOT" || fail "cannot create $ROOT"
mkdir "$VENV" || fail "$VENV exists or cannot be created (must be new)"
cat > "$VENV/requirements.lock" <<'LOCK'
numpy==1.26.4 --hash=sha256:675d61ffbfa78604709862923189bad94014bef562cc35cf61d3a07bba02a7ed
LOCK
got=$(sha256sum "$VENV/requirements.lock" | cut -d' ' -f1)
[ "$got" = "$LOCK_SHA" ] || fail "requirements.lock sha256 $got != $LOCK_SHA"
module load cray-python/3.12.12 || fail "module load cray-python/3.12.12"
echo "base_python $(command -v python3) $(python3 -VV)"
python3 -m venv "$VENV/env" || fail "venv creation"
"$VENV/env/bin/python" -m pip install --no-input --disable-pip-version-check --no-deps --only-binary :all: \
    --require-hashes -r "$VENV/requirements.lock" || fail "pip install"
echo "== venv python"; "$VENV/env/bin/python" -VV
echo "== pip freeze"; "$VENV/env/bin/python" -m pip freeze --all
echo "== import check"; "$VENV/env/bin/python" -I -c 'import numpy, sys; print("numpy", numpy.__version__, numpy.__file__); print(sys.prefix)'
echo "== tree"; ls -la "$VENV"
echo "utc_end $(date -u +%FT%TZ)"
echo "SETUP-OK $VENV"
