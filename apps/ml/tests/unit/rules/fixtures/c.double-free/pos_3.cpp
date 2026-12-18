#include <cstdlib>

void release(int *items)
{
    free(items);
    items[0] = 0;
    free(items);
}
