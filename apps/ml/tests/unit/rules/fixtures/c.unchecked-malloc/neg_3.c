#include <stdlib.h>

/* the allocation is returned straight to the caller, who must check it */
void *grab(size_t n)
{
    return malloc(n);
}
