#include <stdio.h>

void label(int id)
{
    char text[16];
    snprintf(text, sizeof text, "item-%d", id);
    puts(text);
}
