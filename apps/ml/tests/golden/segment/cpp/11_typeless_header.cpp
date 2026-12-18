// A definition without a return type next to a class method.
class Box {
public:
    int size() const { int s = 3; return s; }
};

init_box(int n)
{
    int total;
    total = n * 2;
    return total;
}
