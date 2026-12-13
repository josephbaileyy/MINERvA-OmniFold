"""render_power.py: render the fleet power predicate into a launcher's text (the director's ruling, 2026-12-13).

Each ACTIVE package's pin generator calls ``apply(text)`` on its connect script's text before it pins or checks it,
so every launcher diff is mechanical and the generator's ``--check`` (hub/gen_check.sh) catches drift from the helper.

``apply`` finds the launcher's power gate, which is either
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
HELPER_SHA, and the launcher defines HERE. Changing the helper means changing HELPER_SHA here and re-running every
generator: one PR, director-approved, like any pin.
"""
import hashlib
from pathlib import Path

HELPER = Path(__file__).resolve().parent / "power_linux.sh"
HELPER_REL = "docs/orchestration/fleet-power/power_linux.sh"
HELPER_SHA = "80966cfabac077300511384c3e11ea66407fcdbf87aab46c83560d7337c3c1e4"
BEGIN_PREFIX = "# >>> fleet power predicate: rendered from " + HELPER_REL + " sha256 "
END = "# <<< fleet power predicate\n"
DARWIN_FIRST = 'batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }\n'
MID = ";;\nLinux)\nPP_REPO=$HERE\n"


def helper_text():
    b = HELPER.read_bytes()
    got = hashlib.sha256(b).hexdigest()
    if got != HELPER_SHA:
        raise SystemExit(f"render_power: {HELPER_REL} is {got}, not the pinned {HELPER_SHA}")
    return b.decode()


def begin_line():
    return BEGIN_PREFIX + HELPER_SHA + "; do not hand-edit\n"


def render(darwin):
    if not darwin.startswith(DARWIN_FIRST) or not darwin.endswith("\n"):
        raise SystemExit("render_power: the Darwin lines do not start with the pmset line")
    return (begin_line() + 'pp_os=$(/usr/bin/uname -s) || pp_os=\ncase "$pp_os" in\nDarwin)\n' + darwin + MID + helper_text()
            + ';;\n*) echo "REFUSED: power: unsupported OS"; exit 3 ;;\nesac\n' + END)


def _raw_span(text):
    """(start, end) of the raw Darwin gate, or None if there is none; SystemExit if it is ambiguous."""
    n = text.count(DARWIN_FIRST)
    if n == 0:
        return None
    if n != 1:
        raise SystemExit(f"render_power: the pmset line occurs {n} times, not once")
    start = text.index(DARWIN_FIRST)
    if start and text[start - 1] != "\n":
        raise SystemExit("render_power: the pmset line does not start a line")
    pos = start + len(DARWIN_FIRST)
    eol = text.index("\n", pos) + 1
    case = text[pos:eol]
    if not case.startswith('case "$batt" in'):
        raise SystemExit("render_power: no `case \"$batt\" in` after the pmset line")
    if case.rstrip("\n").endswith(" esac"):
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
    darwin = block[head:block.index("\n" + MID, head) + 1]
    if _raw_span(text[:b0] + text[b1:]) is not None:
        raise SystemExit("render_power: a raw pmset gate sits outside the rendered block")
    return b0, b1, darwin


def unrender(text):
    """The launcher with its rendered block put back to the Darwin lines it wraps, for tests that diff a launcher
    against its pre-predicate parent. SystemExit unless the block is exactly render() of those lines."""
    b = _block(text)
    if b is None:
        raise SystemExit("render_power: no rendered block")
    b0, b1, darwin = b
    if text[b0:b1] != render(darwin):
        raise SystemExit("render_power: the rendered block is not render() of its Darwin lines")
    return text[:b0] + darwin + text[b1:]


def apply(text):
    if "\nHERE=" not in text:
        raise SystemExit("render_power: the launcher defines no HERE")
    b = _block(text)
    if b is not None:
        b0, b1, darwin = b
        return text[:b0] + render(darwin) + text[b1:]
    span = _raw_span(text)
    if span is None:
        raise SystemExit("render_power: no power gate (pmset line) found")
    return text[:span[0]] + render(text[span[0]:span[1]]) + text[span[1]:]


if __name__ == "__main__":
    print(hashlib.sha256(HELPER.read_bytes()).hexdigest())
