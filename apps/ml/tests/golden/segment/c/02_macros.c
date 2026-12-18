#include <stdlib.h>
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#define N 10

int biggest(int x, int y) {
    int m = MAX(x, y);
    return m;
}
