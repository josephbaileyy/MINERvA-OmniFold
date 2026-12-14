"""render_portable.py: render the fleet portability blocks into a launcher (the director's ruling, 2026-12-14).

render_power.apply() calls ``apply(text)`` after it renders the power predicate, so every generator that already
renders the predicate also renders these blocks, and its ``--check`` (hub/gen_check.sh) catches drift from them.

Two forms:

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

A launcher in neither form passes through unchanged. Every launcher must end with no macOS-only command left outside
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
P_HELPER, P_SHA = "portable.sh", "c79eb4a6a0fc316a148ef44aec043144e1c515c51c24357ba881692b9ce149bf"
A_HELPER, A_SHA = "awake_linux.sh", "6356a3fd7bd14fecdfa47386401b4214a882059d8ad30b009fde7e7f6a846a56"
P_PREFIX = "# >>> fleet portability: rendered from " + REL + P_HELPER + " sha256 "
P_END = "# <<< fleet portability\n"
A_PREFIX = "# >>> fleet keep-awake: rendered from " + REL + A_HELPER + " sha256 "
A_END = "# <<< fleet keep-awake\n"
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
                      r"\bmd5 |sed -i ''|/usr/libexec/")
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


def a_block():
    return (A_PREFIX + A_SHA + TAIL + A_HEAD + AWAKE_RAW + A_MID + _helper(A_HELPER, A_SHA) + A_TAIL + A_END)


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
    p, a = _one_block(text, P_PREFIX, P_END), _one_block(text, A_PREFIX, A_END)
    if p and a:
        raise SystemExit("render_portable: both an ensemble and an eavail139 portability block")
    if a:
        b0, b1 = a
        block = text[b0:b1]
        h = block.find("\n" + A_HEAD)
        if h < 0 or not block[h + 1 + len(A_HEAD):].startswith(AWAKE_RAW):
            raise SystemExit("render_portable: the keep-awake block does not wrap the caffeinate lines")
        text = text[:b0] + AWAKE_RAW + text[b1:]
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
    for prefix, end in ((POWER_PREFIX, POWER_END), (A_PREFIX, A_END)):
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
    n = raw.count(AWAKE_RAW)
    if n > 1:
        raise SystemExit(f"render_portable: the caffeinate start occurs {n} times, not once")
    if n == 1:
        i = raw.index(AWAKE_RAW)
        if i and raw[i - 1] != "\n":
            raise SystemExit("render_portable: the caffeinate start does not start a line")
        raw = raw[:i] + a_block() + raw[i + len(AWAKE_RAW):]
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
    for name in (P_HELPER, A_HELPER):
        print(hashlib.sha256((DIR / name).read_bytes()).hexdigest(), name)
