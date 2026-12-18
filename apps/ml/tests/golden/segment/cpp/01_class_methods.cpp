class Point {
public:
    Point(int x, int y) : x_(x), y_(y) {}
    int x() const {
        int r = x_;
        return r;
    }
private:
    int x_, y_;
};
