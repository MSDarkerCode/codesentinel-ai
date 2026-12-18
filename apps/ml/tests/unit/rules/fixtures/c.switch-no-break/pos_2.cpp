int cost(int kind)
{
    int total = 0;
    switch (kind) {
    case 0: {
        total += 1;
    }
    case 1:
        total += 2;
        break;
    }
    return total;
}
