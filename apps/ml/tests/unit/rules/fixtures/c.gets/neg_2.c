/* a function with a similar name is not the C library call */
int fgets_like(int a)
{
    int gets_count = a;
    return gets_count + 1;
}
