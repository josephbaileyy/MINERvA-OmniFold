/* Preloaded into the event program: our own event files are opened for reading without moving their access times (O_NOATIME), and without a fallback.
   STEPA_NOATIME is the folder above those files; every other file is opened as usual. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>

static int ours(const char *path, int flags) {
  const char *top = getenv("STEPA_NOATIME");
  return top && *top && path && !strncmp(path, top, strlen(top)) && (flags & O_ACCMODE) == O_RDONLY;
}
#define WRAP(NAME)                                                         \
  int NAME(const char *path, int flags, ...) {                             \
    static int (*next)(const char *, int, ...);                            \
    va_list a; mode_t mode;                                                \
    if (!next) *(void **)&next = dlsym(RTLD_NEXT, #NAME);                  \
    va_start(a, flags);                                                    \
    mode = (flags & O_CREAT) || (flags & O_TMPFILE) == O_TMPFILE ? va_arg(a, mode_t) : 0;          \
    va_end(a);                                                             \
    return next(path, ours(path, flags) ? flags | O_NOATIME : flags, mode); \
  }
#undef open
#undef open64
WRAP(open)
WRAP(open64)
#define WRAPAT(NAME)                                                       \
  int NAME(int at, const char *path, int flags, ...) {                     \
    static int (*next)(int, const char *, int, ...);                       \
    va_list a; mode_t mode;                                                \
    if (!next) *(void **)&next = dlsym(RTLD_NEXT, #NAME);                  \
    va_start(a, flags);                                                    \
    mode = (flags & O_CREAT) || (flags & O_TMPFILE) == O_TMPFILE ? va_arg(a, mode_t) : 0;          \
    va_end(a);                                                             \
    return next(at, path, ours(path, flags) ? flags | O_NOATIME : flags, mode); \
  }
#undef openat
#undef openat64
WRAPAT(openat)
WRAPAT(openat64)
