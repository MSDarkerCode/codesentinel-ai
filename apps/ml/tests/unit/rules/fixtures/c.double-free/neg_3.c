#include <stdlib.h>

void drop(char *p, int again)
{
    free(p);
    p = malloc(8);
    free(p);
}
