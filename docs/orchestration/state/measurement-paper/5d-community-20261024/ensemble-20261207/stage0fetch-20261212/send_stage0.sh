#!/bin/bash
# The stage0fetch send step (saul), sent on stdin by connect_tapestage.sh as `bash -s send` in fetch mode, after the
# fetch step. Read-only. Its stdout is ONE pax tar stream and nothing else: RECEIPT.json, SHA256SUMS and exactly the
# staged files SHA256SUMS lists (no directory entries, no .REFUSED set-asides) under TOP, which the laptop's pinned
# receiver (recv_stage0.py) reads. Every message goes to stderr. It sends only after the stager's RECEIPT.json has
# exactly one "verdict" key, at the top level, PASS or PARTIAL, and no \u escape anywhere (the stager's ASCII
# json.dumps never writes one; an escaped key could hide the real verdict). The launcher runs it under env -i (no
# BASH_ENV, TAR_OPTIONS or exported function reaches it); TAR_OPTIONS is also unset here, and a failed unset (a
# readonly variable) STOPs. SHA256SUMS is read ONCE: the rows checked are the rows sent. `send2` sends RUN 2's TOP,
# whose groups are rpd and rb; `send3` RUN 3's TOP (ONE group, g5) and `send3h` its fallback's (ONE group, g5h): for a
# one-group run G2 is G1. Run 3's two senders are also bound to their tables' pins (read 7). Read 8: the verdict is
# the top-level one, found by a bracket-depth scan (a nested "verdict" key does not count); RECEIPT.json and SHA256SUMS
# must be regular files; SHA256SUMS's bytes must be exactly the rows checked (no blank row the shell would strip); and
# tar never recurses (a directory swapped in after the checks is sent as an empty entry, which the receiver refuses).
# RUN 4 (`send4`, the director 2026-12-21): TOP4, groups e5b (the 5B tar's 36 members) and elat (the six lat dumps),
# bound to PINS4 as run 3's senders are to theirs. Every e5b pinned row must be sent (a stream group); under a PASS
# receipt every one of the 42 pins; under a PARTIAL only elat rows may be missing (the stager's unstaged elat files).
# Not under set -u.
[ "$#" -eq 1 ] || { echo "STOP usage: send | send2 | send3 | send3h | send4" >&2; exit 2; }
clear_slurm_env() {   # read 6 (D01): the package's ONE clearing of the Slurm client environment, the same text in each script
  cleared=
  for v in $(compgen -e SBATCH_) $(compgen -e SLURM_) $(compgen -e SQUEUE_) $(compgen -e SACCT_) $(compgen -e SCANCEL_) $(compgen -e SCONTROL_); do
    cleared="$cleared $v"; unset "$v"
  done
}
clear_slurm_env
TOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212
# D01 (2026-12-13): run 2's TOP renamed; the 05:17Z TOP ensemble-stage0fetch2-20261212 stays as evidence
TOP2=/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213
TOP3=/pscratch/sd/j/josephrb/ensemble-stage0fetch3-20261213
TOP3H=/pscratch/sd/j/josephrb/ensemble-stage0fetch3h-20261213
TOP4=/pscratch/sd/j/josephrb/ensemble-stage0fetch4-20261221
# read 7 (BLOCKER): run 3's two tables' pinned rows, "<sha256>  <dest>", one per member, for send3 and send3h; run 4's
# (PINS4) for send4.
# --- PINS (written by make_tapestage.py; its --check fails on any drift)
PINS3='8ff4e5e6824f3ba76d292d4bd56eeffd41f0007b83a5e6d777d76a4e0a4f0257  g5/gen5d/genie_cv_xsec5d.npz
12ae97d529adc4736f02ec881f5d957f675af0b2e208f54f65a86a103cb77aec  g5/gen5d/genie_mec_xsec5d.npz
b183fccaf620b798cf068a2e039578332fbcdc945399678f72e974420dca96fc  g5/gen5d/gibuu_cv_xsec5d.npz
3f4c7c6f575fb73d19cdff7586c37ccddd81264f65fadd07fa134f9a91e6953a  g5/gen5d/nuwro_cv_xsec5d.npz
cfa42210dfe9cadc8e9460333316a639bd719c9ae52ab1144be900372a9adcc2  g5/gen5d_fluxfix/genie_cv_xsec5d_full.npz'
PINS3H='8ff4e5e6824f3ba76d292d4bd56eeffd41f0007b83a5e6d777d76a4e0a4f0257  g5h/gen5d/genie_cv_xsec5d.npz
12ae97d529adc4736f02ec881f5d957f675af0b2e208f54f65a86a103cb77aec  g5h/gen5d/genie_mec_xsec5d.npz
b183fccaf620b798cf068a2e039578332fbcdc945399678f72e974420dca96fc  g5h/gen5d/gibuu_cv_xsec5d.npz
3f4c7c6f575fb73d19cdff7586c37ccddd81264f65fadd07fa134f9a91e6953a  g5h/gen5d/nuwro_cv_xsec5d.npz
cfa42210dfe9cadc8e9460333316a639bd719c9ae52ab1144be900372a9adcc2  g5h/gen5d_fluxfix/genie_cv_xsec5d_full.npz'
PINS4='c8bb23496fbc3adce34940936e654a1f9b18b406177c0898986cfc5b1cf7f8cf  e5b/truth/truth_PA.npz
b6462c4a27eba67dbd22b3198b56033fa3a0e689ac4357c14beb61a415d36ce2  e5b/truth/truth_PB.npz
ebf9a39ce54312157c93dde31cae3cc92446921ce2eb5ac52794b729500d5532  e5b/truth/truth_PC.npz
481a16a943f1ed74c1e49969a964dd22f13d57ad5b0ed1fbe9c4e1b2b4050ebe  e5b/unf/PA/5b_PA_b1001_j-.npz
00c271e2a343a853032d9cef3688c71dadb4f7806bec2072bb00672256f28935  e5b/unf/PA/5b_PA_b1002_j-.npz
2dcca63b946a1425aa478032e0f403888c335c4ef0525d3454885d25b077dc90  e5b/unf/PA/5b_PA_b1003_j-.npz
d3ec8e8c70b8a9dbc31482f983408033ec56aa87bce737b891c2997f883ccef0  e5b/unf/PA/5b_PA_b1004_j-.npz
2437a3ce766a7e66d3c0196e8ad2706e6b5bfc2988f58c4885394deee9dca7a2  e5b/unf/PA/5b_PA_b1005_j-.npz
912423272030aa71253082000e998a8a9484e4b3942680d76a3fe1d5c2c6a136  e5b/unf/PA/5b_PA_b1006_j-.npz
b154618d56fc75bea5013b17df5552ea81881c80ca13342a2aa48fa0124a0584  e5b/unf/PA/5b_PA_b1007_j-.npz
05602c3e14fb82ddf6a6607067bdd8cebf1f85946ed1961ad48d0bbc99cbaed6  e5b/unf/PA/5b_PA_b1008_j-.npz
180bc7c275bce6a2d333cf0fb16eacfd40b29243e649f351f1408818edd70fe3  e5b/unf/PA/5b_PA_b1009_j-.npz
023120eba11010dc4b4b6e55659b5d4d39f862f63f57186591bd252903c49db1  e5b/unf/PA/5b_PA_b1010_j-.npz
98a019d14f3150767f6fc2093ac4a3cb5d84335e2fe37f3e3e22eafde94fb6b1  e5b/unf/PA/5b_PA_b-_j-.npz
a7e4592115d11d9457dee2637e9a89cbdcade0548c877d693efc61c469b8ae0d  e5b/unf/PB/5b_PB_b2001_j-.npz
9aa6f3b7040488c52a1e6f90e8fdbdf982c0f6b52d4373be05b880bc191e7f73  e5b/unf/PB/5b_PB_b2002_j-.npz
847ec79df32754532d2910d12bc131fb92f2616ad5d5fac8897dbb2bc49b3d27  e5b/unf/PB/5b_PB_b2003_j-.npz
f0f5840228b54eaf30625bd1a32ee2c899e5f3275fc55eef05bdc20823386261  e5b/unf/PB/5b_PB_b2004_j-.npz
a6fedb8ffb3882de9e6454cbf4138840c08595f00dc856fc98252b71a40287f7  e5b/unf/PB/5b_PB_b2005_j-.npz
c39839f2d642af5c54633c989c9b14dbba7f064b4da2e037c7b5ba409c6ffa65  e5b/unf/PB/5b_PB_b2006_j-.npz
8176fb9713fe54556d0c5ac42c91d048e5faf5375e5033247632ec2f5ca84e02  e5b/unf/PB/5b_PB_b2007_j-.npz
a84794b3be2584fccd01970514f349d9b278475046f2c8aa71eb82c636a1ab49  e5b/unf/PB/5b_PB_b2008_j-.npz
71bedea224698affcaab698e165658baa1679e5c625525dc7abb5c8f8ca314bc  e5b/unf/PB/5b_PB_b2009_j-.npz
a098523180ebcaeb6304ae8b61b7eee65b25b8ce5197a37c6386140df29b6493  e5b/unf/PB/5b_PB_b2010_j-.npz
0c054f65b1380ea4a0802af8eb5f2560bde3e215e0c3958c05b8e0339ef36d33  e5b/unf/PB/5b_PB_b-_j-.npz
dc2e887f5dc2bf58162c93db26d7e9b92f6d53e596dde6eb365d64969eb23ba3  e5b/unf/PC/5b_PC_b3001_j-.npz
845b0113179ef7ac23623f9c055b1438dfb9c218e277028674b08c9813c49e2a  e5b/unf/PC/5b_PC_b3002_j-.npz
5f81c8e3c5332670ec6e0864e9b5b15e59f7f08fab40f7647a437985d0eb0a7f  e5b/unf/PC/5b_PC_b3003_j-.npz
bfbd0b599a946675de7657831f6e7990b99d7318d1dde8514630c025c8cf656b  e5b/unf/PC/5b_PC_b3004_j-.npz
68a91df0ab257145c135977490936a620978eb8b3c573e8fc1cb7a4d70cf42e0  e5b/unf/PC/5b_PC_b3005_j-.npz
4f6d640f090cbfbd57f3395a90025579e5c8eed5c7be7db36614eb03eeda89ba  e5b/unf/PC/5b_PC_b3006_j-.npz
35ce53095557c7f7383ea91020bc72a7bb4b1af7db4d1ac4339eae3301b4863e  e5b/unf/PC/5b_PC_b3007_j-.npz
e513c03fa7b71011a40a4b333f6bb855ee519cd343cd8a643461fa7bb1412b62  e5b/unf/PC/5b_PC_b3008_j-.npz
3b4e73cb3f7be29e598581f764a2896e9441aca5ba7f52579936bb373b64d2f5  e5b/unf/PC/5b_PC_b3009_j-.npz
031971369d34bfa4d6a31909e5a8168dd433975923b9a1e34bbd382f256d56f5  e5b/unf/PC/5b_PC_b3010_j-.npz
e0594420bebcd27cc8b228bfc690af1f1a8afa1272ea720b8ed2fcd6410f5e4a  e5b/unf/PC/5b_PC_b-_j-.npz
b4e9704a00a454c2f41fe1b7804f8ced97679d04aebfeb917ae3a57d7bb7c4a3  elat/dumps/lat_PA.npz
5742f52b42b3d215711602bc1a12703c924544d3f98eacb0908b38917fb54cc8  elat/dumps/lat_PA_bkg.npz
33c6f685e8bcace223953b0af11cab92fce7c89fbff82a5ae553bf98e078e09f  elat/dumps/lat_PB.npz
842622acf2b399205f189e0ba3605cfac4ddcd889ecd081212115289a54736ca  elat/dumps/lat_PB_bkg.npz
1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2  elat/dumps/lat_PC.npz
69c3114448d8e69dbe30915cbae3b98cb5aeb852e125018ed787af52e607e6d5  elat/dumps/lat_PC_bkg.npz'
# --- end PINS
case "$1" in
  send) G1=s0; G2=a3 ;;
  send2) TOP=$TOP2; G1=rpd; G2=rb ;;
  send3) TOP=$TOP3; G1=g5; G2=g5 ;;
  send3h) TOP=$TOP3H; G1=g5h; G2=g5h ;;
  send4) TOP=$TOP4; G1=e5b; G2=elat ;;
  *) echo "STOP usage: send | send2 | send3 | send3h | send4" >&2; exit 2 ;;
esac
unset TAR_OPTIONS 2>/dev/null || { echo "STOP TAR_OPTIONS cannot be unset (readonly)" >&2; exit 2; }
[ -d "$TOP" ] && [ ! -L "$TOP" ] || { echo "STOP no $TOP" >&2; exit 2; }
for f in RECEIPT.json SHA256SUMS "$G1" "$G2"; do
  [ -e "$TOP/$f" ] && [ ! -L "$TOP/$f" ] || { echo "STOP $TOP/$f is missing or a link" >&2; exit 2; }
done
for f in RECEIPT.json SHA256SUMS; do   # read 8 (BLOCKER a)
  [ -f "$TOP/$f" ] || { echo "STOP $TOP/$f is not a regular file" >&2; exit 2; }
done
nv=$(grep -c -F '"verdict"' "$TOP/RECEIPT.json"); rc=$?
[ "$rc" -eq 0 ] && [ "$nv" = 1 ] || { echo "STOP the receipt has $nv \"verdict\" lines, not 1 (grep rc $rc)" >&2; exit 2; }
grep -q -F '\u' "$TOP/RECEIPT.json"; rc=$?
[ "$rc" -eq 1 ] || { echo "STOP the receipt holds a \\u escape (grep rc $rc)" >&2; exit 2; }
# read 8 (BLOCKER c): the verdict key at bracket depth 1 (directly in the top-level object), outside any string. The
# scan tracks strings and their backslash escapes; the line must also be the stager's own form of it (indent 1).
verdict=$(awk 'BEGIN { d = 0; s = 0; e = 0; n = 0; v = "" }
  { if (!s && d == 1 && match($0, /^ "verdict": "(PASS|PARTIAL)",?$/)) { n++; v = $0; sub(/^ "verdict": "/, "", v); sub(/",?$/, "", v) }
    for (i = 1; i <= length($0); i++) { c = substr($0, i, 1)
      if (s) { if (e) e = 0; else if (c == "\\") e = 1; else if (c == "\"") s = 0 }
      else if (c == "\"") s = 1; else if (c == "{" || c == "[") d++; else if (c == "}" || c == "]") d-- } }
  END { if (n == 1 && d == 0 && !s) print v }' "$TOP/RECEIPT.json")
[ "$verdict" = PASS ] || [ "$verdict" = PARTIAL ] || { echo "STOP the receipt's top-level verdict is not PASS or PARTIAL" >&2; exit 2; }
cd "$TOP" || { echo "STOP cd $TOP" >&2; exit 2; }
PTOP=$(pwd -P) || { echo "STOP pwd" >&2; exit 2; }
sums=$(cat SHA256SUMS) || { echo "STOP cannot read SHA256SUMS" >&2; exit 2; }
files=()
if [ -z "$sums" ]; then
  # read 3: a run that staged no file (every one unstaged) is a PARTIAL with an EMPTY SHA256SUMS (0 bytes): the
  # receipt and the empty sums are sent, so the receiver records the PARTIAL. Under any other verdict, or with blank
  # lines in it, an empty SHA256SUMS refuses.
  [ ! -s SHA256SUMS ] || { echo "STOP SHA256SUMS holds only blank lines" >&2; exit 2; }
  [ "$verdict" = PARTIAL ] || { echo "STOP SHA256SUMS is empty and the receipt is not PARTIAL" >&2; exit 2; }
else
  printf '%s\n' "$sums" | grep -q -v -x -E "[0-9a-f]{64}  ($G1|$G2)/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*(/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*)*"; rc=$?
  [ "$rc" -eq 1 ] || { echo "STOP SHA256SUMS has a malformed row (grep rc $rc)" >&2; exit 2; }
  # read 8 (BLOCKER b): the shell strips trailing newlines from $(cat); tar sends the file. Its bytes must be the rows.
  printf '%s\n' "$sums" | cmp -s - SHA256SUMS || { echo "STOP SHA256SUMS is not exactly its checked rows (a blank row?)" >&2; exit 2; }
  list=$(printf '%s\n' "$sums" | cut -c67-) || { echo "STOP cut" >&2; exit 2; }
  while IFS= read -r f; do
    [ -f "$f" ] && [ ! -L "$f" ] || { echo "STOP $f is not a regular file, or is a link" >&2; exit 2; }
    [ "$(cd "${f%/*}" && pwd -P)" = "$PTOP/${f%/*}" ] || { echo "STOP a link on the path of $f" >&2; exit 2; }
    files+=("$f")
  done <<< "$list"
fi
if [ "$1" = send3 ] || [ "$1" = send3h ] || [ "$1" = send4 ]; then
  # read 7 (BLOCKER): run 3's senders are bound to their own table. Every SHA256SUMS row must be one of that table's
  # pinned rows (sha256 and dest), no row twice. g5h, a stream group whose every member must arrive, also needs a PASS
  # receipt and ALL of its pinned rows. Then every listed file is re-hashed here, before anything is sent (the
  # receiver still checks every byte it gets).
  case "$1" in send3) pins=$PINS3 ;; send4) pins=$PINS4 ;; *) pins=$PINS3H ;; esac
  [ -n "$pins" ] || { echo "STOP no table pins for $1" >&2; exit 2; }
  if [ -n "$sums" ]; then
    printf '%s\n' "$sums" | grep -q -v -x -F -e "$pins"; rc=$?
    [ "$rc" -eq 1 ] || { echo "STOP SHA256SUMS has a row that is not one of the $1 table's pins (grep rc $rc)" >&2; exit 2; }
    [ -z "$(printf '%s\n' "$sums" | sort | uniq -d)" ] || { echo "STOP SHA256SUMS lists a row twice" >&2; exit 2; }
  fi
  if [ "$1" = send3h ]; then
    [ "$verdict" = PASS ] || { echo "STOP send3h needs a PASS receipt (every g5h member must arrive)" >&2; exit 2; }
    [ "$(printf '%s\n' "$sums" | sort)" = "$(printf '%s\n' "$pins" | sort)" ] || { echo "STOP send3h: SHA256SUMS is not exactly the table's pinned members" >&2; exit 2; }
  fi
  if [ "$1" = send4 ]; then
    # run 4: e5b is a stream group, so every one of its pinned rows must be sent; a PASS receipt needs all 42 pins (the
    # rows are distinct pins by the checks above, so an equal count is the whole set); a PARTIAL may lack elat rows only
    [ "$(printf '%s\n' "$sums" | grep -F '  e5b/' | sort)" = "$(printf '%s\n' "$pins" | grep -F '  e5b/' | sort)" ] \
      || { echo "STOP send4: SHA256SUMS is not every e5b pinned member (every e5b member must arrive)" >&2; exit 2; }
    if [ "$verdict" = PASS ]; then
      [ "$(printf '%s\n' "$sums" | grep -c .)" = "$(printf '%s\n' "$pins" | grep -c .)" ] \
        || { echo "STOP send4: a PASS receipt, and SHA256SUMS is not all of the table's pins" >&2; exit 2; }
    fi
  fi
  if [ -n "$sums" ]; then
    command -v sha256sum > /dev/null || { echo "STOP no sha256sum" >&2; exit 2; }
    printf '%s\n' "$sums" | sha256sum -c --strict --quiet - >&2 || { echo "STOP a staged file is not its pinned sha256 (sha256sum -c)" >&2; exit 2; }
  fi
fi
echo "host=$(hostname) send start=$(date -u +%FT%TZ) files=${#files[@]}" >&2
tar -cf - --format=pax --no-recursion RECEIPT.json SHA256SUMS "${files[@]}"
rc=$?
echo "send end=$(date -u +%FT%TZ) tar rc=$rc" >&2
exit $rc
