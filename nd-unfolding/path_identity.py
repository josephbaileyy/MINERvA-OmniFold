"""Directory identity for the combine's namespace check (KNOWN_ISSUES KI-118).

``same_dir(got, want)`` answers "do these two spellings name the SAME directory?" by identity, not by spelling.

The check it replaces compared ``os.path.normpath(got)`` with ``os.path.normpath(want)``. normpath is purely
lexical, which is wrong both ways:

- a symlink alias of the right directory spells differently, so it was falsely REFUSED;
- normpath collapses ``<link>/..`` to the link's lexical parent without following the link, so a path that
  really resolves somewhere else could falsely PASS.

So both sides go through ``os.path.realpath``. Both sides, because resolving only one would compare a resolved
path with an unresolved spelling, and every symlink anywhere in ``want`` (a /pscratch or $HOME alias, say) would
refuse a correct ``got``. When both paths exist, ``os.path.samefile`` must also agree: realpath alone cannot see
two different spellings of one inode (bind mounts, case-insensitive volumes). If one exists and the other does
not, they are not the same directory.

An empty or None argument is never a directory name here. ``os.path.dirname("x.npz") == ""`` would mean the
current directory, and a missing directory in a glob must fail closed rather than silently match the CWD.

Standard library only.
"""
import os


def same_dir(got, want):
    """True only if ``got`` and ``want`` name the same directory (realpath on both sides; samefile when both
    exist). Empty or None on either side is False."""
    if not got or not want:
        return False
    if os.path.realpath(got) != os.path.realpath(want):
        return False
    got_exists, want_exists = os.path.exists(got), os.path.exists(want)
    if got_exists != want_exists:
        return False
    if got_exists:
        return os.path.samefile(got, want)
    return True
