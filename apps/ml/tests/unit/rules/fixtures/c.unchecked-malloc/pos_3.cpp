#include <cstdlib>

int *make_table(int n)
{
    int *table = (int *)malloc(n * sizeof(int));
    table[0] = 0;
    return table;
}
