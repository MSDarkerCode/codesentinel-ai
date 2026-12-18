#include <stdlib.h>

void grow(char *buf, size_t n)
{
    buf = realloc(buf, n);
    buf[0] = 0;
}
