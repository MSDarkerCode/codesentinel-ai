#include <stdlib.h>

void reset(char **slot)
{
    char *old = *slot;
    free(old);
    old = malloc(16);
    old[0] = 0;
    *slot = old;
}
