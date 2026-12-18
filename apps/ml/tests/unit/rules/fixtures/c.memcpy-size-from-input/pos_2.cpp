#include <cstring>

void store(char *dst, const char *src, int count, int extra)
{
    memmove(dst, src, count + extra);
}
