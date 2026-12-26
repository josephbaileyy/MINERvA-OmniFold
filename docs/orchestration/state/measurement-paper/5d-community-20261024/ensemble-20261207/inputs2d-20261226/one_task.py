"""one_task.py <code copy> <arguments of two_variable_inputs.py>: the program, with every file that Python opens for reading opened without moving its
access time, because other jobs watch the access times of the shared files. ROOT opens the event-loop files itself; those times move."""
import runpy
import sys

code = sys.argv.pop(1)
sys.path[:0] = [f"{code}/nd-unfolding/joint139"]
import noatime139  # noqa: E402

noatime139.install()
sys.path.pop(0)
sys.argv[0] = f"{code}/nd-unfolding/one_program/two_variable_inputs.py"
runpy.run_path(sys.argv[0], run_name="__main__")
