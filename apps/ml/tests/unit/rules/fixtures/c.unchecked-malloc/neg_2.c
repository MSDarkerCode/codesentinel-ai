#include <stdlib.h>

int fill(int **slot)
{
    int *n;
    n = calloc(4, sizeof(int));
    if (!n) {
        return -1;
    }
    *slot = n;
    return 0;
}
