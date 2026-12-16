// LD_PRELOAD shim for boot16: keeps a prepared /tmp/boot.sav instead of deleting and truncating it.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdarg.h>
#include <string.h>
static int isSave(const char *p) { return p && strcmp(p, "/tmp/boot.sav") == 0; }
int remove(const char *p) {
    static int (*real)(const char *);
    if (isSave(p)) return 0;
    if (!real) real = dlsym(RTLD_NEXT, "remove");
    return real(p);
}
#define WRAP(name) \
int name(const char *p, int flags, ...) { \
    static int (*real)(const char *, int, ...); \
    va_list ap; va_start(ap, flags); int mode = va_arg(ap, int); va_end(ap); \
    if (!real) real = dlsym(RTLD_NEXT, #name); \
    if (isSave(p)) flags &= ~O_TRUNC; \
    return real(p, flags, mode); }
WRAP(open)
WRAP(open64)
