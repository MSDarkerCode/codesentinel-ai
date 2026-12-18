#include <string.h>

void build_path(char *out, const char *dir, const char *name)
{
    strcat(out, dir);
    strcat(out, name);
}
