"""Started by Python itself when this folder is on PYTHONPATH: write down every file the program opens or imports.

MINIMAL_SET_LOG names the file to append to. The programs themselves are not changed."""
import os
import sys

_log = os.environ.get("MINIMAL_SET_LOG")
if _log:
    _fd = os.open(_log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    _seen = set()

    def _hook(event, args):
        if event != "open" or not isinstance(args[0], (str, bytes)):
            return
        path = os.path.realpath(os.fsdecode(args[0]))
        if path not in _seen:
            _seen.add(path)
            os.write(_fd, (path + "\n").encode())

    sys.addaudithook(_hook)
