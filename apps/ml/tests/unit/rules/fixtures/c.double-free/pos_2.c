#include <stdlib.h>

struct box { char *data; };

void release(struct box *b, int n)
{
    free(b->data);
    n = n + 1;
    free(b->data);
}
