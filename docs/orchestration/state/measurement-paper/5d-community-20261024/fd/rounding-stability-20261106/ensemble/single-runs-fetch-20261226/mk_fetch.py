#!/usr/bin/env python3
"""Makes connect_runs.sh and fetch_runs.sh from C4's launcher and fetch script on main, by the replacements below and nothing else.
  mk_fetch.py            writes both files (fetch first: the launcher pins it)
  mk_fetch.py --check    exit 0 only if both files are what this program makes
"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C4 = HERE.parents[3] / "ensemble-20261207/c4-dev-20261224"
PINS = {"connect_products.sh": "25141186a8ab1b79c24430403b17bd92da55480251a325488fdf278d327af16f",
        "fetch_products.sh": "dc5d62af102487766a32457bc34bcf548dda9d7837989d018034de7166d67c6d"}
LIST_SHA = "645138a3be6b08346448a6b0db720bb2929b5d51b599974dc12fbacda3e6710b"
SCRATCH, ROOT, N_FILES = "/pscratch/sd/j/josephrb", "ens1-a1-20261108", 1649


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def source(name: str) -> str:
    b = (C4 / name).read_bytes()
    if sha(b) != PINS[name]:
        raise SystemExit(f"REFUSED: C4's {name} is not the pinned file")
    return b.decode()


def replace(s: str, pairs) -> str:
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"REFUSED: found {s.count(old)} times, not once: {old[:70]!r}")
        s = s.replace(old, new)
    return s


def between(s: str, a: str, b: str) -> str:
    """The text from a (included) to b (not included)."""
    i = s.index(a)
    return s[i:s.index(b, i)]


def fetch(listing: str, scratch: str = SCRATCH, n: int = N_FILES) -> str:
    s = source("fetch_products.sh")
    head = between(s, "# C4's development runs", "P=/pscratch")
    k1 = between(s, 'if [ "$STAGE" = products ]; then', 'echo "host=$(hostname) start=$(date -u +%FT%TZ) root=$R stage=$STAGE"')
    tail = s[s.index('echo "host=$(hostname) start=$(date -u +%FT%TZ) root=$R stage=$STAGE"'):]
    assert "'\"'" not in listing and "END-OF-LIST" not in listing and listing.endswith("\n")
    return replace(s, [
        (head, "# ENS1's single runs (single-runs-fetch-20261226): the read-only fetch, sent on stdin as `bash -s fetch <root's name>`. MADE by mk_fetch.py from\n"
               "# C4's fetch_products.sh. It checks every file against the list below and sends nothing unless all are there and right. Then the files come home as a\n"
               "# tar on stdout, the text on stderr. No file's content is shown. Nothing on the cluster is changed.\n"),
        ("P=/pscratch/sd/j/josephrb\n", f"P={scratch}\n"),
        ("[[ $2 =~ ^c4dev-[0-9]{8}T[0-9]{6}Z$ ]]", f'[ "$2" = {ROOT} ]'),
        ("R=$P/$2; RC=0\n", "R=$P/$2\n"),
        (k1, 'echo "host=$(hostname) start=$(date -u +%FT%TZ) root=$R" >&2\n'
             "LIST=$(cat << 'END-OF-LIST'\n" + listing + "END-OF-LIST\n)\n"
             'n=$(printf \'%s\\n\' "$LIST" | grep -cE "^[0-9a-f]{64}  $R/(refs/)?runs/"); s=$(printf \'%s\\n\' "$LIST" | sha256sum)\n'
             'echo "files listed: $n; sha256 of the list: ${s%% *}" >&2\n'
             f'[ "$n" -eq {n} ] && [ "${{s%% *}}" = {sha(listing.encode())} ] || {{ echo "STOP the list is not the one of {n} files" >&2; exit 3; }}\n'
             'printf \'%s\\n\' "$LIST" | sha256sum -c --quiet --strict >&2 || { echo "STOP a file is missing or changed" >&2; exit 3; }\n'
             'echo "all $n files are right; $(date -u +%FT%TZ)" >&2\n'
             'printf \'%s\\n\' "$LIST" | cut -c67- | sed "s|^$R/||" | tar -chf - --no-recursion --verbatim-files-from -T -; t=("${PIPESTATUS[@]}")\n'
             'echo "tar_rc=${t[3]} end=$(date -u +%FT%TZ)" >&2; exit "${t[3]}"\n'),
        (tail, ""),
    ])


def connect(fetch_text: str) -> str:
    s = source("connect_products.sh")
    head = between(s, "# C4's development runs", "# submit works in one root")
    submit = between(s, '  submit) [ "$#" -eq 3 ]', '  fetch)  [ "$#" -eq 4 ]')
    usage = "submit | fetch <PW name> [--check-only]"
    s = s.replace(submit, "")
    assert s.count(usage) == 2
    s = s.replace(usage, f"fetch {ROOT} [--check-only]")
    return replace(s, [
        (head, "# ENS1's single runs (single-runs-fetch-20261226): the launcher: ONE attached connect to saul. MADE by mk_fetch.py from C4's\n"
               "# connect_products.sh; do not hand-edit. Its gates, snapshot and step are unchanged; one gate\n"
               "# more: the hub's NERSC-STOP file. It has no submit.\n"
               f"#   connect_runs.sh <sha256 of this file named in the GO> <cov2d window token> fetch {ROOT} [--check-only]\n"),
        ("# submit works in one root and submits ONE job on GPU nodes in CPU mode on m3246_g; fetch prints its logs. The\n", "# fetch brings the 1,649 files of FILES.sha256 home as one tar. There is no job. The\n"),
        ("OUTROOT=/Users/josephbailey/estimators-data/c4dev\n", "OUTROOT=/Users/josephbailey/estimators-data/ens1-runs\n"),
        ("REPOROOT=$HERE/../../../../../../..\n", "REPOROOT=$HERE/../../../../../../../../..\nSTOPFILE=/home/agent/director-tools/hub/NERSC-STOP\n"),
        ('[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] ||', '[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || { echo "REFUSED: $STOPFILE exists: no new NERSC step"; exit 3; }\n[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] ||'),
        ("SL=/home/agent/estimators-private/c4-dev/submit_products.sh   # private: the smoke's carries the configurations\n", ""),
        ("SF=$HERE/fetch_products.sh\n", "SF=$HERE/fetch_runs.sh\n"),
        ("SL_SHA=47428413713d9798ecc9b95a16adc7852f6c86ed15614f2ff98b28f5e7566a03\n", ""),
        (f"SF_SHA={PINS['fetch_products.sh']}\n", f"SF_SHA={sha(fetch_text.encode())}\n"),
        ("SCRIPT=$SF; PIN=$SF_SHA; WALL=1200\n", "SCRIPT=$SF; PIN=$SF_SHA; WALL=1800\n"),
        ('[[ "$PWN" =~ ^c4dev-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a c4dev PW name"; exit 2; }\n', f'[ "$PWN" = {ROOT} ] || {{ echo "REFUSED: not ENS1\'s root"; exit 2; }}\n'),
        ('RCMD="exec timeout -k 10 900 nice', 'RCMD="exec timeout -k 10 1500 nice'),
    ])


def main(argv) -> int:
    if argv not in ([], ["--check"]):
        raise SystemExit(__doc__)
    listing = (HERE / "FILES.sha256").read_bytes()
    if sha(listing) != LIST_SHA:
        raise SystemExit("REFUSED: FILES.sha256 is not the list of the director's approval")
    f = fetch(listing.decode())
    made = {"fetch_runs.sh": f, "connect_runs.sh": connect(f)}
    if argv:
        bad = [n for n, t in made.items() if not (HERE / n).is_file() or (HERE / n).read_text() != t]
        print("OK" if not bad else f"DIFFERENT: {' '.join(bad)}")
        return 1 if bad else 0
    for n, t in made.items():
        (HERE / n).write_text(t)
        print(sha(t.encode()), n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
