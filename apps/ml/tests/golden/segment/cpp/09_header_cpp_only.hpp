#include <vector>
template <class T>
class Stack {
public:
    void push(const T &v) {
        items.push_back(v);
        ++n;
    }
private:
    std::vector<T> items;
    int n = 0;
};
