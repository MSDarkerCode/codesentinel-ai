struct Widget { int size; };

int measure()
{
    Widget *w = new Widget();
    int size = w->size;
    delete w;
    return size;
}
