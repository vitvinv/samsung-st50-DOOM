#ifndef _UNISTD_H
#define _UNISTD_H
#include "stddef_ext.h"
int access(const char *p, int m); char *getcwd(char *b, size_t n); int isatty(int fd);
#define R_OK 4
#define W_OK 2
#define F_OK 0
#define STDIN_FILENO 0
#define STDOUT_FILENO 1
#define STDERR_FILENO 2
#endif
