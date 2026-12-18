#include <cstdlib>

char *make_path(char *pattern)
{
    return mktemp(pattern);
}
