int find(const int *items, int n)
{
    for (int i = 0; i < n; i++) {
        if (items[i] == 0) {
            break;
            n = i;
        }
    }
    return n;
}
