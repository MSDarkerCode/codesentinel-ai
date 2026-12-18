#include <stdlib.h>

void drop(char *a, char *b)
{
    free(a);
    free(b);
}
