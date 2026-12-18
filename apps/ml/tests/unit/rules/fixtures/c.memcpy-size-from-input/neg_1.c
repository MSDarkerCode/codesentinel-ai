#include <string.h>

void store(char *dst, const char *src)
{
    char local[16];
    memcpy(local, src, sizeof local);
    memcpy(dst, local, 16);
}
