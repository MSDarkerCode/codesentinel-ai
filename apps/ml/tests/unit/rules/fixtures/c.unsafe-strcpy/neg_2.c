#include <string.h>

void set_name(char *out, const char *in)
{
    strncpy(out, in, 7);
    out[7] = 0;
}
