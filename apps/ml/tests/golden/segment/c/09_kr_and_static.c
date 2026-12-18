static inline int sq(int x) {
    int r = x * x;
    return r;
}

static void log_it(const char *m) {
    puts(m);
    fflush(stdout);
}
