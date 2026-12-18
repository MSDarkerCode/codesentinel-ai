#include <stdio.h>

int count_chars(FILE *in)
{
    int c;
    int n = 0;
    while ((c = getc(in)) != EOF) {
        n++;
    }
    if ((c = n)) {
        return c;
    }
    return 0;
}
