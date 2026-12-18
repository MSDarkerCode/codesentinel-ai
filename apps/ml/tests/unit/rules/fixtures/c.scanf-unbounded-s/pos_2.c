#include <stdio.h>

void parse(const char *line)
{
    char key[8];
    int value;
    sscanf(line, "%d %s", &value, key);
}
