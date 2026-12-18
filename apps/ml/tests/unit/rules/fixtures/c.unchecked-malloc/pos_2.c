#include <stdlib.h>

struct node { int value; };

void fill(struct node **slot)
{
    struct node *n;
    n = (struct node *)calloc(1, sizeof(struct node));
    n->value = 1;
    *slot = n;
}
