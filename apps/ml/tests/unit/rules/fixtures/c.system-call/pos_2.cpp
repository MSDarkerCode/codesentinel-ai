#include <cstdio>

FILE *list(const char *dir)
{
    return popen(dir, "r");
}
