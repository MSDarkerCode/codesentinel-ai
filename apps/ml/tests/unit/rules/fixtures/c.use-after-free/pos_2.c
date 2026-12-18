#include <stdlib.h>

struct item { int count; };

int last_count(struct item *it)
{
    free(it);
    return it->count;
}
