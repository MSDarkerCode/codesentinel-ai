int drain(int *queue)
{
    int item;
    while (item = *queue++) {
        item = item + 1;
    }
    return item;
}
