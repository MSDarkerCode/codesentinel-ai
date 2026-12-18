#include <stdlib.h>

void drop(char *p)
{
    free(p);
    p = NULL;
    free(p);
}
