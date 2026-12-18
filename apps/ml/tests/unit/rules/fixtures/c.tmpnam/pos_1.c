#include <stdio.h>

const char *scratch_name(void)
{
    static char name[L_tmpnam];
    return tmpnam(name);
}
