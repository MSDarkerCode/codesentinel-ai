#include <stdio.h>

void report(FILE *out, char *message)
{
    char line[64];
    snprintf(line, sizeof line, message);
    fprintf(out, line);
}
