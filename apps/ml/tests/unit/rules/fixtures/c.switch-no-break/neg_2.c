#include <stdio.h>

void describe(int n)
{
    switch (n) {
    case 1:
    case 2:
        puts("one or two");
        break;
    case 3:
        puts("three");
        /* fall through */
    case 4:
        puts("three or four");
        break;
    default:
        break;
    }
}
