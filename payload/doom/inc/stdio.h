#ifndef _STDIO_H
#define _STDIO_H
#include <stdarg.h>
#include "stddef_ext.h"
typedef struct _FILE FILE;
extern FILE *stdin, *stdout, *stderr;
#define EOF (-1)
#define SEEK_SET 0
#define SEEK_CUR 1
#define SEEK_END 2
#define BUFSIZ 512
FILE *fopen(const char *p, const char *m);
int fclose(FILE *f);
size_t fread(void *b, size_t s, size_t n, FILE *f);
size_t fwrite(const void *b, size_t s, size_t n, FILE *f);
int fseek(FILE *f, long off, int wh);
long ftell(FILE *f);
int fflush(FILE *f);
int feof(FILE *f);
int ferror(FILE *f);
int fputc(int c, FILE *f);
int fputs(const char *s, FILE *f);
int fgetc(FILE *f);
char *fgets(char *s, int n, FILE *f);
int putchar(int c);
int puts(const char *s);
int printf(const char *fmt, ...);
int fprintf(FILE *f, const char *fmt, ...);
int vfprintf(FILE *f, const char *fmt, va_list ap);
int vprintf(const char *fmt, va_list ap);
int sprintf(char *b, const char *fmt, ...);
int snprintf(char *b, size_t n, const char *fmt, ...);
int vsnprintf(char *b, size_t n, const char *fmt, va_list ap);
int vsprintf(char *b, const char *fmt, va_list ap);
int sscanf(const char *s, const char *fmt, ...);
int fscanf(FILE *f, const char *fmt, ...);
int remove(const char *p);
int rename(const char *a, const char *b);
int setvbuf(FILE *f, char *b, int m, size_t s);
#define putc fputc
#define getc fgetc
#endif
