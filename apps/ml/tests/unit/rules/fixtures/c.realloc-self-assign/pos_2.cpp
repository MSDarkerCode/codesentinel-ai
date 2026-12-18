#include <cstdlib>

struct vec { int *items; };

void grow(struct vec *v, size_t n)
{
    v->items = (int *)realloc(v->items, n * sizeof(int));
}
