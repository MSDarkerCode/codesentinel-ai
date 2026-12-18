#include <string.h>

struct header { int a; int b; };

void clear(struct header *h)
{
    memset(h, 0, sizeof(*h));
}
