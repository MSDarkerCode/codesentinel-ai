#include <cstring>

void copy_name(char *dst, const char *src)
{
    strncpy(dst, src, sizeof(dst));
}
