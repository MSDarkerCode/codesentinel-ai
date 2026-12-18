#include <stdio.h>

FILE *scratch_file(void)
{
    return tmpfile();
}
