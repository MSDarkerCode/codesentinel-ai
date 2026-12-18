#include <cstdlib>

int total(int *values)
{
    int sum;
    free(values);
    sum = values[0] + values[1];
    return sum;
}
