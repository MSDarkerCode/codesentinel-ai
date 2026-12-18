#include <stdio.h>

void skip(const char *line)
{
    int value;
    sscanf(line, "%*s %d", &value);
}
