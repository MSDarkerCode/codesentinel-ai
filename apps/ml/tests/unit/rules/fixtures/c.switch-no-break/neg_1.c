#include <stdio.h>

void describe(int n)
{
    switch (n) {
    case 1:
        puts("one");
        break;
    case 2:
        puts("two");
        return;
    default:
        break;
    }
}
