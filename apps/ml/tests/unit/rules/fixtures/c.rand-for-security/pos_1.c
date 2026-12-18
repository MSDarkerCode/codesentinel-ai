#include <stdlib.h>

void make_token(char *out, int n)
{
    for (int i = 0; i < n; i++) {
        out[i] = 'a' + rand() % 26;
    }
}
