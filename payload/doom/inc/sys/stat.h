#include "../stddef_ext.h"
struct stat { long st_size; unsigned int st_mode; };
int mkdir(const char *p, mode_t m);
int stat(const char *p, struct stat *s);
#define S_ISDIR(m) 0
