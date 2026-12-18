#ifdef DEBUG
void trace(const char *m) {
    puts(m);
    fflush(stdout);
}
#else
void trace(const char *m) {
    (void)m;
    return;
}
#endif
