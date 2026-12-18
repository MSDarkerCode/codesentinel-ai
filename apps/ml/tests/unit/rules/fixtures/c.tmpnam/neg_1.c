#include <stdlib.h>

int scratch_fd(char *pattern)
{
    return mkstemp(pattern);
}
