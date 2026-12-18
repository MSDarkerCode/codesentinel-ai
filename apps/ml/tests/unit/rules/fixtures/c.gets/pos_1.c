#include <stdio.h>

int read_name(void)
{
    char name[16];
    gets(name);
    return name[0];
}
