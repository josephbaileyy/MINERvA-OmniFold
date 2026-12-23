import ctypes, re, numpy
for p in sorted({l.split()[-1] for l in open("/proc/self/maps") if "openblas" in l}):
    lib = ctypes.CDLL(p)
    for n in ("openblas_get_corename64_", "openblas_get_corename", "scipy_openblas_get_corename64_"):
        if hasattr(lib, n): f = getattr(lib, n); f.restype = ctypes.c_char_p; print(n, f().decode())
