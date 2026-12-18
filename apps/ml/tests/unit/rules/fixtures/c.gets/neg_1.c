#include <stdio.h>

int read_name(void)
{
    char name[16];
    fgets(name, sizeof name, stdin);
    return name[0];
}
