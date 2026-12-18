#include <stdio.h>

/* the destination is a pointer parameter, not a fixed array of this function */
void label(char *text, int id)
{
    sprintf(text, "item-%d", id);
}
