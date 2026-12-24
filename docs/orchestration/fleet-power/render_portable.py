"""render_portable.py: render the fleet portability blocks into a launcher (the director's ruling, 2026-12-14).

render_power.apply() calls ``apply(text)`` on an ensemble-form launcher after it renders the power predicate, so every
ensemble generator that renders the predicate also renders the portability block, and its ``--check``
(hub/gen_check.sh) catches drift. The keep-awake and ledger forms below are for the eavail139 launchers, which their
own PR ports (#2166, the director 2026-12-14) by calling ``apply`` itself; render_power does not apply them.

Three forms:

* The ensemble form, a launcher with an environment-bound constants block ending ``# --- end of the block``. Right
  after that line goes::

      <P_BEGIN line, naming portable.sh and its sha256>
      <portable.sh, verbatim>
      # <<< fleet portability

  and the launcher's macOS-only call sites become calls of the functions portable.sh defines (CALL_SITES):
  ``TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s`` -> ``pf_epoch "$end"``,
  ``"$STAT" -f '%u %Mp%Lp' "$cur"`` -> ``pf_stat_mp "$cur"``, ``"$STAT" -f '%u %Lp' "$c"`` -> ``pf_stat_lp "$c"``.
  The constants block must define LOCK, CAFF, SNAPROOT and STAT once each (portable.sh reads all four).

* The eavail139 form, a launcher that starts ``/usr/bin/caffeinate -dims -w $$`` (AWAKE_RAW, seven lines). Those
  lines become::

      <A_BEGIN line, naming awake_linux.sh and its sha256>
      pf_os=$(/usr/bin/uname -s) || pf_os=
      case "$pf_os" in
      Darwin)
      <the seven lines, byte-identical>
      ;;
      Linux)
      <awake_linux.sh, verbatim>
      ;;
      *) echo "REFUSED: portability: unsupported OS"; exit 3 ;;
      esac
      # <<< fleet keep-awake

* A launcher with the line ``LEDGER=/Users/josephbailey/.cov2d/window-ledger.tsv`` (LEDGER_RAW; row 15, the order3
  cleanup) gets the same OS dispatch around that line, with ledger_linux.sh as the Linux arm, between
  ``# >>> fleet cov2d ledger`` and ``# <<< fleet cov2d ledger``.

The keep-awake and ledger forms are WRAPS: (raw lines, helper, pinned sha, BEGIN prefix, END). A launcher in no form passes through unchanged. Every launcher must end with no macOS-only command left outside
the Darwin arms, the power block, the constants block and comment lines (RESIDUAL); otherwise SystemExit.
``apply`` is idempotent: it re-renders an existing block from the pinned helper. ``unrender`` is its exact inverse
and refuses a block that is not exactly what ``apply`` would render. Changing a helper means changing its pinned sha
here and re-running every generator, in one director-approved PR, like any pin.
"""
import functools
import hashlib
import re
from pathlib import Path

DIR = Path(__file__).resolve().parent
REL = "docs/orchestration/fleet-power/"
P_HELPER, P_SHA = "portable.sh", "acc58daa4a6b8a8bdd72200d3b33f0e9664e3573433e020921a0639c621977cb"
L_HELPER, L_SHA = "ledger_linux.sh", "ad2cdbbbd09fc3d829f1e3c2f98f6ae4fc4d60828c5de225fcfaa62d40760a80"
A_HELPER, A_SHA = "awake_linux.sh", "6356a3fd7bd14fecdfa47386401b4214a882059d8ad30b009fde7e7f6a846a56"
P_PREFIX = "# >>> fleet portability: rendered from " + REL + P_HELPER + " sha256 "
P_END = "# <<< fleet portability\n"
A_PREFIX = "# >>> fleet keep-awake: rendered from " + REL + A_HELPER + " sha256 "
A_END = "# <<< fleet keep-awake\n"
L_PREFIX = "# >>> fleet cov2d ledger: rendered from " + REL + L_HELPER + " sha256 "
L_END = "# <<< fleet cov2d ledger\n"
LEDGER_RAW = "LEDGER=/Users/josephbailey/.cov2d/window-ledger.tsv\n"
TAIL = "; do not hand-edit\n"
ANCHOR = "\n# --- end of the block\n"
CONSTS_START = "# --- environment-bound constants"
NEEDED = ("LOCK", "CAFF", "SNAPROOT", "STAT")
#: (raw macOS text, its rendered replacement, the counts allowed)
CALL_SITES = (
    ('TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s', 'pf_epoch "$end"', (1,)),
    ('"$STAT" -f \'%u %Mp%Lp\' "$cur"', 'pf_stat_mp "$cur"', (1,)),
    ('"$STAT" -f \'%u %Lp\' "$c"', 'pf_stat_lp "$c"', (0, 1)),
)
AWAKE_RAW = ('/usr/bin/caffeinate -dims -w $$ < /dev/null > /dev/null 2>&1 &\n'
             'CAF=$!\n'
             'for _ in 1 2 3 4 5 6 7 8 9 10; do\n'
             '  c=$(ps -o command= -p "$CAF") && [ "$c" = "/usr/bin/caffeinate -dims -w $$" ] && break\n'
             '  c=; sleep 0.2\n'
             'done\n'
             '[ -n "$c" ] || refuse 3 "caffeinate -dims did not start"\n')
A_HEAD = 'pf_os=$(/usr/bin/uname -s) || pf_os=\ncase "$pf_os" in\nDarwin)\n'
A_MID = ";;\nLinux)\n"
A_TAIL = ';;\n*) echo "REFUSED: portability: unsupported OS"; exit 3 ;;\nesac\n'
#: macOS-only commands that must not survive outside a Darwin arm (non-comment lines only)
RESIDUAL = re.compile(r"date -j |stat -f |\bioreg\b|/usr/bin/caffeinate|DARWIN_USER_TEMP_DIR|/private/var/folders|"
                      r"\bmd5 |sed -i ''|/usr/libexec/|/Users/josephbailey/\.cov2d/")
POWER_PREFIX = "# >>> fleet power predicate: rendered from "
POWER_END = "# <<< fleet power predicate\n"


def _diagnosed(f):
    """malformed launcher text raises SystemExit with a render_portable diagnostic, never a bare ValueError"""
    @functools.wraps(f)
    def g(text):
        try:
            return f(text)
        except ValueError as e:
            raise SystemExit(f"render_portable: malformed launcher text ({e})")
    return g


def _helper(name, pin):
    b = (DIR / name).read_bytes()
    got = hashlib.sha256(b).hexdigest()
    if got != pin:
        raise SystemExit(f"render_portable: {REL}{name} is {got}, not the pinned {pin}")
    return b.decode()


def p_block():
    return P_PREFIX + P_SHA + TAIL + _helper(P_HELPER, P_SHA) + P_END


def wraps():
    """(raw, helper name, pinned sha, BEGIN prefix, END), read at call time so a test can repin a sha"""
    return ((AWAKE_RAW, A_HELPER, A_SHA, A_PREFIX, A_END), (LEDGER_RAW, L_HELPER, L_SHA, L_PREFIX, L_END))


def w_block(raw, helper, pin, prefix, end):
    return prefix + pin + TAIL + A_HEAD + raw + A_MID + _helper(helper, pin) + A_TAIL + end


def a_block():
    return w_block(*wraps()[0])


def _one_block(text, prefix, end):
    """(b0, b1) of the one block between prefix and end, or None; SystemExit if the markers are not paired once."""
    nb, ne = text.count(prefix), text.count(end)
    if nb > 1 or ne != nb:
        raise SystemExit(f"render_portable: {nb} '{prefix.strip()}' and {ne} '{end.strip()}' markers")
    if nb == 0:
        return None
    b0 = text.index(prefix)
    if b0 and text[b0 - 1] != "\n":
        raise SystemExit("render_portable: a BEGIN marker does not start a line")
    return b0, text.index(end, b0) + len(end)


def _consts(text):
    c0 = text.find(CONSTS_START)
    c1 = text.find(ANCHOR)
    if c0 < 0 or c1 < c0:
        raise SystemExit("render_portable: the ensemble form needs a constants block before '# --- end of the block'")
    return text[c0:c1 + 1]


def _strip(text):
    """the launcher with any portability block removed and its call sites put back: (raw text, form or None)."""
    p = _one_block(text, P_PREFIX, P_END)
    for raw, _, _, prefix, end in wraps():
        a = _one_block(text, prefix, end)
        if not a:
            continue
        if p:
            raise SystemExit("render_portable: both an ensemble block and a '%s' block" % end.strip())
        b0, b1 = a
        block = text[b0:b1]
        h = block.find("\n" + A_HEAD)
        if h < 0 or not block[h + 1 + len(A_HEAD):].startswith(raw):
            raise SystemExit("render_portable: the '%s' block does not wrap its Darwin lines" % end.strip())
        text = text[:b0] + raw + text[b1:]
    if p:
        b0, b1 = p
        if not text[:b0].endswith(ANCHOR):
            raise SystemExit("render_portable: the portability block is not right after '# --- end of the block'")
        text = text[:b0] + text[b1:]
        for raw, new, _ in CALL_SITES:
            if raw in text:
                raise SystemExit(f"render_portable: a raw `{raw}` sits beside a rendered block")
            text = text.replace(new, raw)
    return text


def _residual(text):
    """refuse a macOS-only command on a non-comment line outside the Darwin arms, power block and constants block"""
    for prefix, end in ((POWER_PREFIX, POWER_END),) + tuple((w[3], w[4]) for w in wraps()):
        b = _one_block(text, prefix, end)
        if b:
            text = text[:b[0]] + text[b[1]:]
    p = _one_block(text, P_PREFIX, P_END)
    if p:
        text = text[:p[0]] + text[p[1]:]
    if CONSTS_START in text and ANCHOR in text:
        c = _consts(text)
        text = text.replace(c, "", 1)
    bad = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#") and RESIDUAL.search(ln)]
    if bad:
        raise SystemExit("render_portable: macOS-only commands outside a Darwin arm: " + " | ".join(bad[:5]))


def _render(raw):
    """raw (no portability block) -> rendered"""
    if ANCHOR in raw:
        if raw.count(ANCHOR) != 1:
            raise SystemExit("render_portable: '# --- end of the block' occurs more than once")
        consts = _consts(raw)
        for k in NEEDED:
            n = len(re.findall(rf"^{k}=", consts, re.M))
            if n != 1:
                raise SystemExit(f"render_portable: the constants block defines {k} {n} times, not once")
        for r, new, allowed in CALL_SITES:
            n = raw.count(r)
            if n not in allowed:
                raise SystemExit(f"render_portable: `{r}` occurs {n} times, not {' or '.join(map(str, allowed))}")
            if new in raw:
                raise SystemExit(f"render_portable: the launcher already has `{new}` outside a rendered block")
            raw = raw.replace(r, new)
        i = raw.index(ANCHOR) + len(ANCHOR)
        raw = raw[:i] + p_block() + raw[i:]
    for w in wraps():
        n = raw.count(w[0])
        if n > 1:
            raise SystemExit(f"render_portable: `{w[0].splitlines()[0]}` occurs {n} times, not once")
        if n == 1:
            i = raw.index(w[0])
            if i and raw[i - 1] != "\n":
                raise SystemExit(f"render_portable: `{w[0].splitlines()[0]}` does not start a line")
            raw = raw[:i] + w_block(*w) + raw[i + len(w[0]):]
    _residual(raw)
    return raw


@_diagnosed
def apply(text):
    return _render(_strip(text))


@_diagnosed
def unrender(text):
    """The launcher with its portability blocks and call sites put back to the raw macOS text, for tests that diff a
    launcher against its parent. SystemExit unless the text is exactly apply() of that raw text."""
    raw = _strip(text)
    if _render(raw) != text:
        raise SystemExit("render_portable: the portability rendering is not apply() of its raw text")
    return raw


if __name__ == "__main__":
    for name in (P_HELPER, A_HELPER, L_HELPER):
        print(hashlib.sha256((DIR / name).read_bytes()).hexdigest(), name)
