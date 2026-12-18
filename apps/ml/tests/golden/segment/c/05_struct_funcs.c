struct node {
    int val;
    struct node *next;
};

struct node *push(struct node *h, int v) {
    struct node *n = malloc(sizeof *n);
    n->val = v;
    n->next = h;
    return n;
}
