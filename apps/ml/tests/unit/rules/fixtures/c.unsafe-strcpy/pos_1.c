#include <string.h>

void set_name(char *out, const char *in)
{
    char local[8];
    strcpy(local, in);
    strcpy(out, local);
}
