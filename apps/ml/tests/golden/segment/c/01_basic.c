#include <stdio.h>

int add(int a, int b) {
    int s = a + b;
    return s;
}

int main(void) {
    int r = add(1, 2);
    printf("%d\n", r);
    return 0;
}
