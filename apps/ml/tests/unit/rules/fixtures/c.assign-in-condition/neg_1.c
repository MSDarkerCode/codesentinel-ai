int is_ready(int state, int wanted)
{
    if (state == wanted) {
        return 1;
    }
    return 0;
}
