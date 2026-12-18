#include <stdio.h>

void label(int id)
{
    char text[16];
    sprintf(text, "item-%d", id);
    puts(text);
}
