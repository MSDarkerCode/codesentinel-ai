#include <cstdio>

void read_word(FILE *in)
{
    char word[32];
    fscanf(in, "%[a-z]", word);
}
