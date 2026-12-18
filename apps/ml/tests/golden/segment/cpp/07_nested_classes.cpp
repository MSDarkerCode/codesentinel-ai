class Outer {
public:
    class Inner {
    public:
        int get() {
            int v = 1;
            return v;
        }
    };
    int own() {
        int w = 2;
        return w;
    }
};
