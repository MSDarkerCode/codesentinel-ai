#include <string.h>

void store(char *dst, const char *src, size_t len)
{
    memcpy(dst, src, len);
}
