#include <stdio.h>
#include <stdlib.h>

void show(char *text)
{
    puts(text);
    free(text);
}
