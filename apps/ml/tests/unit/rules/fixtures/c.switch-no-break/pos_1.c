#include <stdio.h>

void describe(int n)
{
    switch (n) {
    case 1:
        puts("one");
    case 2:
        puts("two");
        break;
    default:
        break;
    }
}
