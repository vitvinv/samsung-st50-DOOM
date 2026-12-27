#ifndef _STDLIB_H
#define _STDLIB_H
#include "stddef_ext.h"
#define EXIT_FAILURE 1
#define EXIT_SUCCESS 0
#define RAND_MAX 32767
void *malloc(size_t n); void *calloc(size_t a, size_t b); void *realloc(void *p, size_t n); void free(void *p);
void exit(int c); void abort(void); int atexit(void (*f)(void));
int atoi(const char *s); long atol(const char *s); double atof(const char *s);
long strtol(const char *s, char **e, int base); unsigned long strtoul(const char *s, char **e, int base);
int abs(int x); long labs(long x);
char *getenv(const char *n); int system(const char *c);
void qsort(void *b, size_t n, size_t s, int (*c)(const void *, const void *));
int rand(void); void srand(unsigned s);
#endif
