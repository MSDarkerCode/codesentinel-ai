#include <stdio.h>

void load(char *line, FILE *in)
{
    if (fgets(line, 64, in) == NULL) {
        line[0] = 0;
    }
}
