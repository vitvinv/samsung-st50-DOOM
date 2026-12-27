/* Minimal freestanding libc for the Doom payload, on top of the camera firmware API (payload/fw.h). */
#define FW_NO_LIBC_NAMES
#include "../fw.h"
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <errno.h>
#include <signal.h>
#include <math.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

int errno;
typedef unsigned int jmp_buf_t[12];
extern int setjmp(void *); extern void longjmp(void *, int);
jmp_buf_t exit_env; int exit_env_valid; int exit_code;

/* ---------------- memory: bump arena over one big firmware block ---------------- */
static u8 *arena, *arena_ptr, *arena_end;
int arena_init(u32 size) { arena = fw_malloc(0, size, 0, "doom", 0); if (!arena) return 0; arena = (u8 *)(((u32)arena + 15) & ~15u); arena_ptr = arena; arena_end = arena + size - 32; return 1; }
u32 arena_free(void) { return (u32)(arena_end - arena_ptr); }
void *malloc(size_t n) {
    n = (n + 15) & ~15u;
    if (arena_ptr + n + 16 > arena_end) return 0;
    u32 *h = (u32 *)arena_ptr; h[0] = n; arena_ptr += n + 16; return h + 4;
}
void free(void *p) { (void)p; }
void *calloc(size_t a, size_t b) { void *p = malloc(a * b); if (p) memset(p, 0, a * b); return p; }
void *realloc(void *p, size_t n) { if (!p) return malloc(n); u32 o = ((u32 *)p)[-4]; if (n <= o) return p; void *q = malloc(n); if (q) memcpy(q, p, o); return q; }

/* ---------------- string ---------------- */
void *memcpy(void *d, const void *s, size_t n) {
    u8 *a = d; const u8 *b = s;
    if ((((u32)a | (u32)b) & 3) == 0) { while (n >= 16) { u32 *x = (u32 *)a; const u32 *y = (const u32 *)b; x[0] = y[0]; x[1] = y[1]; x[2] = y[2]; x[3] = y[3]; a += 16; b += 16; n -= 16; } while (n >= 4) { *(u32 *)a = *(const u32 *)b; a += 4; b += 4; n -= 4; } }
    while (n--) *a++ = *b++;
    return d;
}
void *memmove(void *d, const void *s, size_t n) {
    u8 *a = d; const u8 *b = s;
    if (a == b || !n) return d;
    if (a < b || a >= b + n) return memcpy(d, s, n);
    while (n--) a[n] = b[n];
    return d;
}
void *memset(void *d, int c, size_t n) {
    u8 *a = d; u32 v = (u8)c; v |= v << 8; v |= v << 16;
    while (n && ((u32)a & 3)) { *a++ = (u8)c; n--; }
    while (n >= 16) { u32 *x = (u32 *)a; x[0] = x[1] = x[2] = x[3] = v; a += 16; n -= 16; }
    while (n >= 4) { *(u32 *)a = v; a += 4; n -= 4; }
    while (n--) *a++ = (u8)c;
    return d;
}
int memcmp(const void *a, const void *b, size_t n) { const u8 *x = a, *y = b; for (; n; n--, x++, y++) if (*x != *y) return *x - *y; return 0; }
void *memchr(const void *s, int c, size_t n) { const u8 *p = s; for (; n; n--, p++) if (*p == (u8)c) return (void *)p; return 0; }
size_t strlen(const char *s) { const char *p = s; while (*p) p++; return p - s; }
char *strcpy(char *d, const char *s) { char *r = d; while ((*d++ = *s++)) ; return r; }
char *strncpy(char *d, const char *s, size_t n) { size_t i = 0; for (; i < n && s[i]; i++) d[i] = s[i]; for (; i < n; i++) d[i] = 0; return d; }
int strcmp(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return (u8)*a - (u8)*b; }
int strncmp(const char *a, const char *b, size_t n) { for (; n; n--, a++, b++) { if (*a != *b) return (u8)*a - (u8)*b; if (!*a) return 0; } return 0; }
int strcasecmp(const char *a, const char *b) { while (*a && tolower((u8)*a) == tolower((u8)*b)) { a++; b++; } return tolower((u8)*a) - tolower((u8)*b); }
int strncasecmp(const char *a, const char *b, size_t n) { for (; n; n--, a++, b++) { int d = tolower((u8)*a) - tolower((u8)*b); if (d) return d; if (!*a) return 0; } return 0; }
char *strchr(const char *s, int c) { for (;; s++) { if (*s == (char)c) return (char *)s; if (!*s) return 0; } }
char *strrchr(const char *s, int c) { const char *r = 0; for (;; s++) { if (*s == (char)c) r = s; if (!*s) return (char *)r; } }
char *strstr(const char *h, const char *n) { size_t l = strlen(n); if (!l) return (char *)h; for (; *h; h++) if (!strncmp(h, n, l)) return (char *)h; return 0; }
char *strcat(char *d, const char *s) { strcpy(d + strlen(d), s); return d; }
char *strncat(char *d, const char *s, size_t n) { char *e = d + strlen(d); while (n-- && *s) *e++ = *s++; *e = 0; return d; }
char *strdup(const char *s) { size_t n = strlen(s) + 1; char *p = malloc(n); if (p) memcpy(p, s, n); return p; }
char *strerror(int e) { (void)e; return "error"; }
int toupper(int c) { return (c >= 'a' && c <= 'z') ? c - 32 : c; }
int tolower(int c) { return (c >= 'A' && c <= 'Z') ? c + 32 : c; }
int isspace(int c) { return c == ' ' || (c >= 9 && c <= 13); }
int isdigit(int c) { return c >= '0' && c <= '9'; }
int isupper(int c) { return c >= 'A' && c <= 'Z'; }
int islower(int c) { return c >= 'a' && c <= 'z'; }
int isalpha(int c) { return isupper(c) || islower(c); }
int isalnum(int c) { return isalpha(c) || isdigit(c); }
int isxdigit(int c) { return isdigit(c) || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'); }
int isprint(int c) { return c >= 32 && c < 127; }
int ispunct(int c) { return isprint(c) && !isalnum(c) && c != ' '; }
int abs(int x) { return x < 0 ? -x : x; }
long labs(long x) { return x < 0 ? -x : x; }
long strtol(const char *s, char **e, int base) {
    long v = 0; int neg = 0; while (isspace((u8)*s)) s++;
    if (*s == '-') { neg = 1; s++; } else if (*s == '+') s++;
    if ((base == 0 || base == 16) && s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) { s += 2; base = 16; } else if (base == 0) base = (s[0] == '0') ? 8 : 10;
    for (;; s++) { int d = isdigit((u8)*s) ? *s - '0' : isalpha((u8)*s) ? tolower((u8)*s) - 'a' + 10 : 99; if (d >= base) break; v = v * base + d; }
    if (e) *e = (char *)s;
    return neg ? -v : v;
}
unsigned long strtoul(const char *s, char **e, int base) { return (unsigned long)strtol(s, e, base); }
int atoi(const char *s) { return (int)strtol(s, 0, 10); }
long atol(const char *s) { return strtol(s, 0, 10); }
double atof(const char *s) { return (double)atoi(s); }   /* shortcut: integers only (config floats are not needed) */
char *getenv(const char *n) { (void)n; return 0; }
int system(const char *c) { (void)c; return -1; }
sighandler_t signal(int s, sighandler_t h) { (void)s; (void)h; return 0; }
int atexit(void (*f)(void)) { (void)f; return 0; }
static unsigned rnd = 1;
int rand(void) { rnd = rnd * 1103515245u + 12345u; return (rnd >> 16) & 32767; }
void srand(unsigned s) { rnd = s; }
time_t time(time_t *t) { time_t v = fw_ticks() / 1000; if (t) *t = v; return v; }
int access(const char *p, int m) { (void)m; return fw_filesize(p) ? 0 : -1; }
char *getcwd(char *b, size_t n) { (void)n; b[0] = 'I'; b[1] = ':'; b[2] = '\\'; b[3] = 0; return b; }
int isatty(int fd) { (void)fd; return 0; }
int mkdir(const char *p, mode_t m) { (void)p; (void)m; return -1; }
int stat(const char *p, struct stat *s) { u32 n = fw_filesize(p); if (!n) return -1; s->st_size = n; s->st_mode = 0; return 0; }
void qsort(void *b, size_t n, size_t s, int (*c)(const void *, const void *)) {
    u8 *a = b, tmp[64];
    for (size_t i = 1; i < n; i++) { memcpy(tmp, a + i * s, s); size_t j = i; while (j > 0 && c(a + (j - 1) * s, tmp) > 0) { memcpy(a + j * s, a + (j - 1) * s, s); j--; } memcpy(a + j * s, tmp, s); }
}
double fabs(double x) { return x < 0 ? -x : x; }

/* ---------------- exit ---------------- */
void exit(int c) { exit_code = c; if (exit_env_valid) longjmp(exit_env, 1); for (;;) fw_sleep(1000); }
void abort(void) { exit(-99); }

/* ---------------- stdio ---------------- */
struct _FILE { void *h; u32 pos, size; int writable, eof, err, kind; };
static FILE f_in, f_out = { 0, 0, 0, 1, 0, 0, 1 }, f_err = { 0, 0, 0, 1, 0, 0, 1 };
FILE *stdin = &f_in, *stdout = &f_out, *stderr = &f_err;
#define LOGSZ 65536
char dlog[LOGSZ]; u32 dlog_n;
char dline[96];                                   /* last output line, shown on the LCD during init */
static void log_out(const char *s, int n) {
    for (int i = 0; i < n; i++) {
        char c = s[i];
        if (dlog_n < LOGSZ - 1) dlog[dlog_n++] = c;
        static int li;
        if (c == '\n') {
            dline[li] = 0; li = 0;
            char disp[48]; int k = 0; while (k < 44 && dline[k]) { disp[k] = dline[k]; k++; } while (k < 44) disp[k++] = ' '; disp[44] = 0;
            draw_text(0x10, 0xd0, 1, disp);
        } else if (li < 90 && c >= 32) dline[li++] = c;
    }
}
static void fixpath(const char *p, char *o) {
    int i = 0; if (!(p[0] && p[1] == ':')) { o[i++] = 'I'; o[i++] = ':'; o[i++] = '\\'; }
    if (p[0] == '.' && (p[1] == '/' || p[1] == '\\')) p += 2;
    for (; *p && i < 120; p++) o[i++] = (*p == '/') ? '\\' : *p;
    o[i] = 0;
}
FILE *fopen(const char *p, const char *m) {
    char path[128]; fixpath(p, path);
    static FILE pool[8]; FILE *f = 0;
    for (int i = 0; i < 8; i++) if (!pool[i].kind) { f = &pool[i]; break; }
    if (!f) return 0;
    memset(f, 0, sizeof *f);
    if (m[0] == 'r') { f->h = fw_open(path, 0); if (!f->h) return 0; f->size = fw_filesize(path); }
    else { f->h = fw_open(path, 9); if (!f->h) f->h = fw_open(path, 1); if (!f->h) return 0; f->writable = 1; }
    f->kind = 2; return f;
}
int fclose(FILE *f) { if (!f || f->kind != 2) return -1; fw_close(f->h); f->kind = 0; return 0; }
size_t fread(void *b, size_t s, size_t n, FILE *f) {
    if (f->kind != 2 || !s || !n) return 0;
    u32 want = s * n, got = 0;
    if (f->pos >= f->size) { f->eof = 1; return 0; }
    if (want > f->size - f->pos) want = f->size - f->pos;
    int r = fw_read(f->h, b, want, &got);
    if (r != 0 && r != 9) { f->err = 1; return 0; }
    f->pos += got; if (got < s * n) f->eof = 1;
    return got / s;
}
size_t fwrite(const void *b, size_t s, size_t n, FILE *f) {
    if (f->kind == 1) { log_out(b, s * n); return n; }
    if (f->kind != 2 || !f->writable) return 0;
    if (!fw_write(f->h, b, s * n)) return 0;
    f->pos += s * n; return n;
}
int fseek(FILE *f, long off, int wh) {
    if (f->kind != 2) return -1;
    long np = wh == SEEK_SET ? off : wh == SEEK_CUR ? (long)f->pos + off : (long)f->size + off;
    if (np < 0) return -1;
    if (!f->writable) { fw_seek(f->h, (u32)np); }
    f->pos = (u32)np; f->eof = 0; return 0;
}
long ftell(FILE *f) { return f->kind == 2 ? (long)f->pos : -1; }
int fflush(FILE *f) { (void)f; return 0; }
int feof(FILE *f) { return f->eof; }
int ferror(FILE *f) { return f->err; }
int fputc(int c, FILE *f) { char ch = (char)c; return fwrite(&ch, 1, 1, f) ? c : -1; }
int fputs(const char *s, FILE *f) { return fwrite(s, 1, strlen(s), f) ? 1 : -1; }
int fgetc(FILE *f) { u8 c; return fread(&c, 1, 1, f) ? c : -1; }
char *fgets(char *s, int n, FILE *f) { int i = 0; while (i < n - 1) { int c = fgetc(f); if (c < 0) break; s[i++] = c; if (c == '\n') break; } s[i] = 0; return i ? s : 0; }
int putchar(int c) { return fputc(c, stdout); }
int puts(const char *s) { fputs(s, stdout); return fputc('\n', stdout); }
int remove(const char *p) { (void)p; return -1; }
/* no firmware rename/delete known: rename = copy (the source file stays and is simply overwritten next time) */
int rename(const char *a, const char *b) {
    FILE *in = fopen(a, "rb"); if (!in) return -1;
    FILE *out = fopen(b, "wb"); if (!out) { fclose(in); return -1; }
    static char blk[4096]; size_t n; int bad = 0;
    while ((n = fread(blk, 1, sizeof blk, in)) > 0) if (fwrite(blk, 1, n, out) != n) { bad = 1; break; }
    fclose(in); fclose(out); return bad ? -1 : 0;
}
int setvbuf(FILE *f, char *b, int m, size_t s) { (void)f; (void)b; (void)m; (void)s; return 0; }

/* ---------------- printf family ---------------- */
static void put(char **p, char *end, size_t *tot, char c) { if (*p < end) *(*p)++ = c; (*tot)++; }
int vsnprintf(char *buf, size_t n, const char *fmt, va_list ap) {
    char *p = buf, *end = n ? buf + n - 1 : buf; size_t tot = 0;
    for (; *fmt; fmt++) {
        if (*fmt != '%') { put(&p, end, &tot, *fmt); continue; }
        fmt++;
        int left = 0, zero = 0, plus = 0, space = 0, alt = 0, width = 0, prec = -1, lng = 0;
        for (;; fmt++) { if (*fmt == '-') left = 1; else if (*fmt == '0') zero = 1; else if (*fmt == '+') plus = 1; else if (*fmt == ' ') space = 1; else if (*fmt == '#') alt = 1; else break; }
        if (*fmt == '*') { width = va_arg(ap, int); if (width < 0) { left = 1; width = -width; } fmt++; } else while (isdigit((u8)*fmt)) width = width * 10 + *fmt++ - '0';
        if (*fmt == '.') { fmt++; prec = 0; if (*fmt == '*') { prec = va_arg(ap, int); fmt++; } else while (isdigit((u8)*fmt)) prec = prec * 10 + *fmt++ - '0'; }
        while (*fmt == 'l' || *fmt == 'h' || *fmt == 'z' || *fmt == 'j' || *fmt == 't') { if (*fmt == 'l') lng++; fmt++; }
        char tmp[40]; const char *s = tmp; int len = 0; char sign = 0; const char *pre = "";
        switch (*fmt) {
        case '%': tmp[0] = '%'; len = 1; break;
        case 'c': tmp[0] = (char)va_arg(ap, int); len = 1; break;
        case 's': s = va_arg(ap, const char *); if (!s) s = "(null)"; while (s[len] && (prec < 0 || len < prec)) len++; break;
        case 'd': case 'i': { int v = va_arg(ap, int); u32 u = v < 0 ? -(u32)v : (u32)v; if (v < 0) sign = '-'; else if (plus) sign = '+'; else if (space) sign = ' ';
            char *q = tmp + 40; do { *--q = '0' + u % 10; u /= 10; } while (u); s = q; len = tmp + 40 - q; if (prec >= 0 && zero) zero = 0; break; }
        case 'u': case 'x': case 'X': case 'o': case 'p': {
            u32 u = va_arg(ap, u32); u32 b = (*fmt == 'u') ? 10 : (*fmt == 'o') ? 8 : 16; const char *dg = (*fmt == 'X') ? "0123456789ABCDEF" : "0123456789abcdef";
            if (*fmt == 'p') { pre = "0x"; } else if (alt && u && b == 16) pre = (*fmt == 'X') ? "0X" : "0x";
            char *q = tmp + 40; do { *--q = dg[u % b]; u /= b; } while (u); s = q; len = tmp + 40 - q; break; }
        default: tmp[0] = '?'; len = 1; break;
        }
        int numzeros = 0;
        if ((*fmt == 'd' || *fmt == 'i' || *fmt == 'u' || *fmt == 'x' || *fmt == 'X' || *fmt == 'o') && prec > len) numzeros = prec - len;
        int total = len + numzeros + (sign ? 1 : 0) + (int)strlen(pre);
        int pad = width > total ? width - total : 0;
        if (!left && !zero) while (pad--) put(&p, end, &tot, ' ');
        if (sign) put(&p, end, &tot, sign);
        for (const char *q = pre; *q; q++) put(&p, end, &tot, *q);
        if (!left && zero && *fmt != 's' && *fmt != 'c') while (pad--) put(&p, end, &tot, '0');
        else if (!left && zero) while (pad--) put(&p, end, &tot, ' ');
        while (numzeros--) put(&p, end, &tot, '0');
        for (int i = 0; i < len; i++) put(&p, end, &tot, s[i]);
        if (left) while (pad--) put(&p, end, &tot, ' ');
        (void)lng;
    }
    if (n) *p = 0;
    return (int)tot;
}
int vsprintf(char *b, const char *f, va_list ap) { return vsnprintf(b, 0x7fffffff, f, ap); }
int snprintf(char *b, size_t n, const char *f, ...) { va_list ap; va_start(ap, f); int r = vsnprintf(b, n, f, ap); va_end(ap); return r; }
int sprintf(char *b, const char *f, ...) { va_list ap; va_start(ap, f); int r = vsnprintf(b, 0x7fffffff, f, ap); va_end(ap); return r; }
int vfprintf(FILE *fp, const char *f, va_list ap) { char t[512]; int r = vsnprintf(t, sizeof t, f, ap); int n = r < (int)sizeof t ? r : (int)sizeof t - 1; fwrite(t, 1, n, fp); return r; }
int vprintf(const char *f, va_list ap) { return vfprintf(stdout, f, ap); }
int fprintf(FILE *fp, const char *f, ...) { va_list ap; va_start(ap, f); int r = vfprintf(fp, f, ap); va_end(ap); return r; }
int printf(const char *f, ...) { va_list ap; va_start(ap, f); int r = vfprintf(stdout, f, ap); va_end(ap); return r; }
/* shortcut: sscanf understands only one %d/%i/%x/%o conversion with optional literal prefix (all Doom needs) */
int sscanf(const char *s, const char *fmt, ...) {
    va_list ap; va_start(ap, fmt); int *out = va_arg(ap, int *); va_end(ap);
    while (*fmt && *fmt != '%') { if (*fmt == ' ') { while (isspace((u8)*s)) s++; } else { if (*s != *fmt) return 0; s++; } fmt++; }
    if (*fmt != '%') return 0; fmt++; while (*fmt == 'l') fmt++;
    int base = *fmt == 'x' ? 16 : *fmt == 'o' ? 8 : (*fmt == 'i') ? 0 : 10;
    char *e; while (isspace((u8)*s)) s++;
    long v = strtol(s, &e, base); if (e == s) return 0; *out = (int)v; return 1;
}
int fscanf(FILE *f, const char *fmt, ...) { (void)f; (void)fmt; return EOF; }

/* ---------------- 64-bit division (no compiler-rt in this link) ---------------- */
unsigned long long __udivmoddi4(unsigned long long n, unsigned long long d, unsigned long long *rem) {
    unsigned long long q = 0, r = 0;
    if (d == 0) { if (rem) *rem = 0; return 0; }
    if (!(n >> 32) && !(d >> 32)) { u32 a32 = (u32)n, b32 = (u32)d; if (rem) *rem = a32 % b32; return a32 / b32; }
    for (int i = 63; i >= 0; i--) { r = (r << 1) | ((n >> i) & 1); if (r >= d) { r -= d; q |= 1ULL << i; } }
    if (rem) *rem = r; return q;
}
unsigned long long __udivdi3(unsigned long long n, unsigned long long d) { return __udivmoddi4(n, d, 0); }
unsigned long long __umoddi3(unsigned long long n, unsigned long long d) { unsigned long long r; __udivmoddi4(n, d, &r); return r; }
long long __divdi3(long long n, long long d) { int neg = (n < 0) ^ (d < 0); unsigned long long q = __udivmoddi4(n < 0 ? -n : n, d < 0 ? -d : d, 0); return neg ? -(long long)q : (long long)q; }
long long __moddi3(long long n, long long d) { unsigned long long r; __udivmoddi4(n < 0 ? -n : n, d < 0 ? -d : d, &r); return n < 0 ? -(long long)r : (long long)r; }

/* ---------------- soft-float stubs: Doom only touches floats in mouse/FPS-debug code paths that never run here ---------------- */
u32 __addsf3(u32 a, u32 b) { (void)a; (void)b; return 0; }
u32 __mulsf3(u32 a, u32 b) { (void)a; (void)b; return 0; }
u32 __divsf3(u32 a, u32 b) { (void)a; (void)b; return 0; }
u32 __floatsisf(int a) { (void)a; return 0; }
int __fixsfsi(u32 a) { (void)a; return 0; }
unsigned long long __floatsidf(int a) { (void)a; return 0; }
unsigned long long __extendsfdf2(u32 a) { (void)a; return 0; }
u32 __truncdfsf2(unsigned long long a) { (void)a; return 0; }
int __ltdf2(unsigned long long a, unsigned long long b) { (void)a; (void)b; return 0; }
