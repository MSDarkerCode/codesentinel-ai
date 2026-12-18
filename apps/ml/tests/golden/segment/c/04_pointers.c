static char *dup(const char *s) {
    char *p = malloc(strlen(s) + 1);
    strcpy(p, s);
    return p;
}

void swap(int *a, int *b) {
    int t = *a;
    *a = *b;
    *b = t;
}
