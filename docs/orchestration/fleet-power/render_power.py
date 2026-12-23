"""render_power.py: render the fleet power predicate into a launcher's text (the director's ruling, 2026-12-13).

Each ACTIVE package's pin generator calls ``apply(text)`` on its connect script's text before it pins or checks it,
so every launcher diff is mechanical and the generator's ``--check`` (hub/gen_check.sh) catches drift from the helper.
Since the fleet portability ruling (the director, 2026-12-14), ``apply`` also renders render_portable.py's block
into an ensemble-form launcher after the predicate, and ``unrender`` undoes both. ``apply_power`` and ``unrender_power`` are the predicate alone.

``apply`` finds the launcher's power gate, which is either
* the eavail139 form: ``PM=$(pmset -g batt) || refuse 3 ...`` and its parse (see E_FIRST), or
* the raw Darwin form: the line ``batt=$("$PMSET" -g batt) || ...`` and the ``case "$batt" in`` statement after it
  (one line ending in ``esac``, or several lines up to the first line that is exactly ``esac``), or
* an already-rendered block between BEGIN and END,
and replaces it with::

    <BEGIN line, naming power_linux.sh and its sha256>
    pp_os=$(/usr/bin/uname -s) || pp_os=
    case "$pp_os" in
    Darwin)
    <the package's Darwin lines, byte-identical>
    ;;
    Linux)
    PP_REPO=$HERE
    <power_linux.sh, verbatim>
    ;;
    *) echo "REFUSED: power: unsupported OS"; exit 3 ;;
    esac
    # <<< fleet power predicate

``apply`` is idempotent. It refuses (raises SystemExit) unless exactly one gate is found, the helper's bytes hash to
HELPER_SHA, and a launcher in the ensemble form defines HERE. Changing the helper means changing HELPER_SHA here and re-running every
generator: one PR, director-approved, like any pin.
"""
import functools
import hashlib
import importlib.util
from pathlib import Path


def _diagnosed(f):
    """malformed launcher text raises SystemExit with a render_power diagnostic, never a bare ValueError"""
    @functools.wraps(f)
    def g(text):
        try:
            return f(text)
        except ValueError as e:
            raise SystemExit(f"render_power: malformed launcher text ({e})")
    return g

HELPER = Path(__file__).resolve().parent / "power_linux.sh"
HELPER_REL = "docs/orchestration/fleet-power/power_linux.sh"
HELPER_SHA = "80966cfabac077300511384c3e11ea66407fcdbf87aab46c83560d7337c3c1e4"
BEGIN_PREFIX = "# >>> fleet power predicate: rendered from " + HELPER_REL + " sha256 "
END = "# <<< fleet power predicate\n"
DARWIN_FIRST = 'batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }\n'
MID = ";;\nLinux)\nPP_REPO=$HERE\n"
#: the eavail139 form (rows 13-15 of the 2026-12-13 table): `PM=$(pmset -g batt)`, then either the ioreg + python parse
#: that ends `echo "$POWER"`, or one `case "$PM" in ... esac` line. Its scripts have no HERE, so the arm finds its own dir.
E_FIRST = 'PM=$(pmset -g batt) || refuse 3 "pmset -g batt failed"\n'
E_MID = ';;\nLinux)\nPP_REPO=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || PP_REPO=\n'
E_POWER = 'echo "$POWER"\n'
FIRSTS = (DARWIN_FIRST, E_FIRST)


def helper_text():
    b = HELPER.read_bytes()
    got = hashlib.sha256(b).hexdigest()
    if got != HELPER_SHA:
        raise SystemExit(f"render_power: {HELPER_REL} is {got}, not the pinned {HELPER_SHA}")
    return b.decode()


def begin_line():
    return BEGIN_PREFIX + HELPER_SHA + "; do not hand-edit\n"


def render(darwin):
    if not darwin.endswith("\n"):
        raise SystemExit("render_power: the Darwin lines do not end a line")
    if darwin.startswith(DARWIN_FIRST):
        mid, after = MID, ""
    elif darwin.startswith(E_FIRST):
        mid, after = E_MID, ('POWER="power: $power"\n' + E_POWER if darwin.endswith("\n" + E_POWER) else "")
    else:
        raise SystemExit("render_power: the Darwin lines do not start with a known pmset line")
    return (begin_line() + 'pp_os=$(/usr/bin/uname -s) || pp_os=\ncase "$pp_os" in\nDarwin)\n' + darwin + mid + helper_text()
            + after + ';;\n*) echo "REFUSED: power: unsupported OS"; exit 3 ;;\nesac\n' + END)


def _raw_span(text):
    """(start, end) of the raw Darwin gate, or None if there is none; SystemExit if it is ambiguous."""
    n = sum(text.count(f) for f in FIRSTS)
    if n == 0:
        return None
    if n != 1:
        raise SystemExit(f"render_power: pmset lines occur {n} times, not once")
    first = next(f for f in FIRSTS if f in text)
    start = text.index(first)
    if start and text[start - 1] != "\n":
        raise SystemExit("render_power: the pmset line does not start a line")
    pos = start + len(first)
    eol = text.index("\n", pos) + 1
    nxt = text[pos:eol]
    if first == E_FIRST and nxt.startswith("IO=$(ioreg "):
        close = text.find("\n" + E_POWER, pos)
        if close < 0:
            raise SystemExit("render_power: the eavail139 power parse has no closing `echo \"$POWER\"` line")
        return start, close + 1 + len(E_POWER)
    want = 'case "$batt" in' if first == DARWIN_FIRST else 'case "$PM" in'
    if not nxt.startswith(want):
        raise SystemExit(f"render_power: no `{want}` after the pmset line")
    if nxt.rstrip("\n").endswith(" esac"):
        return start, eol
    close = text.find("\nesac\n", pos)
    if close < 0:
        raise SystemExit("render_power: the multi-line case after the pmset line has no closing `esac` line")
    return start, close + len("\nesac\n")


def _block(text):
    """(b0, b1, darwin) of the one rendered block, or None if there is none."""
    nb = text.count(BEGIN_PREFIX)
    if nb > 1 or text.count(END) != nb:
        raise SystemExit(f"render_power: {nb} BEGIN and {text.count(END)} END markers")
    if nb == 0:
        return None
    b0 = text.index(BEGIN_PREFIX)
    b1 = text.index(END, b0) + len(END)
    block = text[b0:b1]
    head = block.index("\nDarwin)\n") + len("\nDarwin)\n")
    darwin = block[head:block.index("\n;;\nLinux)\nPP_REPO=", head) + 1]
    if _raw_span(text[:b0] + text[b1:]) is not None:
        raise SystemExit("render_power: a raw pmset gate sits outside the rendered block")
    return b0, b1, darwin


@_diagnosed
def unrender_power(text):
    """The launcher with its rendered block put back to the Darwin lines it wraps, for tests that diff a launcher
    against its pre-predicate parent. SystemExit unless the block is exactly render() of those lines."""
    b = _block(text)
    if b is None:
        raise SystemExit("render_power: no rendered block")
    b0, b1, darwin = b
    if text[b0:b1] != render(darwin):
        raise SystemExit("render_power: the rendered block is not render() of its Darwin lines")
    return text[:b0] + darwin + text[b1:]


@_diagnosed
def apply_power(text):
    b = _block(text)
    if b is not None:
        b0, b1, darwin = b
    else:
        span = _raw_span(text)
        if span is None:
            raise SystemExit("render_power: no power gate (pmset line) found")
        b0, b1 = span
        darwin = text[b0:b1]
    if darwin.startswith(DARWIN_FIRST) and "\nHERE=" not in text[:b0]:
        raise SystemExit("render_power: the launcher sets no HERE before its power gate")
    return text[:b0] + render(darwin) + text[b1:]


# The fleet portability family (the director's ruling, 2026-12-14) rides on the same generators: apply() renders the
# power predicate, then, for an ensemble-form launcher (one with an environment-bound constants block), render_portable's
# block; unrender() undoes both, portability first. The eavail139 launchers are ported in their own PR (#2166, the
# director 2026-12-14), which calls render_portable.apply() itself; here they get the predicate only.
_rq_spec = importlib.util.spec_from_file_location("render_portable", Path(__file__).resolve().parent / "render_portable.py")
render_portable = importlib.util.module_from_spec(_rq_spec)
_rq_spec.loader.exec_module(render_portable)


def apply(text):
    """the power predicate (apply_power), then for an ensemble-form launcher the portability block (render_portable)"""
    t = apply_power(text)
    return render_portable.apply(t) if render_portable.ANCHOR in t else t


def unrender(text):
    """the exact inverse of apply(): render_portable.unrender, then unrender_power"""
    return unrender_power(render_portable.unrender(text) if render_portable.ANCHOR in text else text)


if __name__ == "__main__":
    print(hashlib.sha256(HELPER.read_bytes()).hexdigest())
