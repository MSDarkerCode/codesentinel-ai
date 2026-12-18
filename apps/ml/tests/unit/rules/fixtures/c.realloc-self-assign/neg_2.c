#include <stdlib.h>

char *resize(char *old, size_t n)
{
    char *fresh;
    fresh = realloc(old, n);
    return fresh;
}
