# ledger_linux.sh: the Linux arm of a launcher's cov2d ledger path (the director's ruling, 2026-12-14, fleet portability).
# On the fleet, cov2d's guard keeps window-ledger.tsv beside window.lock (its D=$HOME/.cov2d). PROVISIONAL, like the
# LOCK path in portable.sh: cov2d confirms it before any GO. A missing or unreadable ledger refuses at the launcher's
# own ledger gate. render_portable.py pins this file's sha256 and renders it in place of the laptop's LEDGER line.
LEDGER=/home/agent/.cov2d/window-ledger.tsv
