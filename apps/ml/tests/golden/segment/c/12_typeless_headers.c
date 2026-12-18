/* Definitions without a return type or with a macro as type: read as a call and a block. */
gen_code(CPUState *cpu, bool search_pc, int n)
{
    int x;
    x = n;
    return x;
}

g_malloc(size_t n_bytes)
{
    void *mem;
    mem = 0;
    return mem;
}

report(int code);

shutdown_hook(int code)
{
    code = code + 1;
    return code;
}
