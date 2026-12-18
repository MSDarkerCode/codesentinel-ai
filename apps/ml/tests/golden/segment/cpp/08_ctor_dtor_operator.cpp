struct V {
    V() { init(); reset(); }
    ~V() { release(); done(); }
    bool operator==(const V &o) const {
        bool same = id == o.id;
        return same;
    }
    int id;
};
