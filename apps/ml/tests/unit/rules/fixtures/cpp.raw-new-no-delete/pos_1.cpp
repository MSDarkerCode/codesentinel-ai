struct Widget { int size; };

int measure()
{
    Widget *w = new Widget();
    w->size = 3;
    return w->size;
}
