#include <stdio.h>

void set_name(char *out, size_t size, const char *in)
{
    snprintf(out, size, "%s", in);
}
