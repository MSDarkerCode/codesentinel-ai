#include <stdio.h>

char *read_line(char *line, FILE *in)
{
    return fgets(line, sizeof line, in);
}
