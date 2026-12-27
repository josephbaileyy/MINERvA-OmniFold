"""A stand-in for ROOT, for the small case only. The programs import ROOT and switch its graphics off, and these steps
use nothing else of it. Anything else stops the program: a case that needs ROOT must run with the real one."""


class _Graphics:
    @staticmethod
    def SetBatch(on):
        if on is not True:
            raise RuntimeError("the stand-in for ROOT has no graphics")


gROOT = _Graphics()


def __getattr__(name):
    if name.startswith("__"):                       # Python's own questions about a module
        raise AttributeError(name)
    raise RuntimeError(f"this step uses ROOT.{name}: run the small case with the real ROOT")
