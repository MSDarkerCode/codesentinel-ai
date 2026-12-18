#include <string.h>

void build_path(char *out, size_t size, const char *dir)
{
    strncat(out, dir, size - strlen(out) - 1);
}
