#include <stdlib.h>

void reuse(char *text)
{
    free(text);
    text = NULL;
    if (text == NULL) {
        text = malloc(4);
    }
    free(text);
}
