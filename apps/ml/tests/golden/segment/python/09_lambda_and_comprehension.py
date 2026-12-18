def f(xs):
    ys = [x * 2 for x in xs]
    g = lambda a: a + 1
    return [g(y) for y in ys]
