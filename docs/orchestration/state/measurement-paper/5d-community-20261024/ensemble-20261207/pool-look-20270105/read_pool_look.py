#!/usr/bin/env python3
"""What the look found, from its output:  python3 -B read_pool_look.py <s.out>       inputs-look-20261230's reader, unchanged, with this folder's list."""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("inputs_look_read", HERE.parent / "inputs-look-20261230/read_inputs_look.py")
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
reader.HERE = HERE

if __name__ == "__main__":
    sys.exit(reader.main(sys.argv[1:]))
