#include <stdio.h>
#include <stdlib.h>

void show(char *text)
{
    free(text);
    puts(text);
}
