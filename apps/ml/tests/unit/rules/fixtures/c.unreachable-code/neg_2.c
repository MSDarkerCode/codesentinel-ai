int run(int v)
{
    if (v) goto done;
    v = 2;
done:
    return v;
}
