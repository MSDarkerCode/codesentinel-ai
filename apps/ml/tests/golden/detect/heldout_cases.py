"""Held-out detection snippets: 10 per language, written before the detector was run on them.

This set is never used to tune the detector, the markers or the snippets. It is the honest
accuracy number; `detect/*_cases.py` is a tuned regression set.
"""

CASES = {
    "python": [
        "def clamp(v, lo, hi):\n    return max(lo, min(v, hi))\n",
        "import argparse\n\nparser = argparse.ArgumentParser()\nparser.add_argument('--n', type=int)\n",
        "class Cache:\n    def __init__(self, size):\n        self.size = size\n        self.data = {}\n\n    def get(self, k):\n        return self.data.get(k)\n",
        "for line in open('log.txt'):\n    if 'ERROR' in line:\n        print(line.strip())\n",
        "def parse(s):\n    try:\n        return int(s)\n    except ValueError:\n        return None\n",
        "words = text.split()\nfreq = {w: words.count(w) for w in set(words)}\n",
        "from math import sqrt\n\ndef norm(xs):\n    return sqrt(sum(x * x for x in xs))\n",
        "with open('out.csv', 'w') as f:\n    for row in rows:\n        f.write(','.join(row) + '\\n')\n",
        "@property\ndef name(self):\n    return self._name\n",
        "while queue:\n    node = queue.pop(0)\n    if node not in seen:\n        seen.add(node)\n        queue.extend(graph[node])\n",
    ],
    "javascript": [
        "const debounce = (fn, ms) => {\n  let t;\n  return (...args) => {\n    clearTimeout(t);\n    t = setTimeout(() => fn(...args), ms);\n  };\n};\n",
        "function range(n) {\n  return Array.from({ length: n }, (_, i) => i);\n}\n",
        "import express from 'express';\nconst app = express();\napp.get('/', (req, res) => res.send('ok'));\n",
        "class Queue {\n  constructor() { this.items = []; }\n  enqueue(x) { this.items.push(x); }\n  dequeue() { return this.items.shift(); }\n}\n",
        "const unique = [...new Set(list)];\nconst sorted = unique.sort((a, b) => a - b);\n",
        "async function getUser(id) {\n  const res = await fetch(`/api/users/${id}`);\n  if (!res.ok) throw new Error('failed');\n  return res.json();\n}\n",
        "let total = 0;\nfor (const item of cart) {\n  total += item.price * item.qty;\n}\nconsole.log(total);\n",
        "module.exports = function isEmpty(o) {\n  return Object.keys(o).length === 0;\n};\n",
        "const pick = (o, ...keys) => Object.fromEntries(keys.map(k => [k, o[k]]));\n",
        "document.querySelectorAll('.btn').forEach(b => b.addEventListener('click', onClick));\n",
    ],
    "c": [
        '#include <stdio.h>\n\nint main(void) {\n    int n;\n    scanf("%d", &n);\n    printf("%d\\n", n * n);\n    return 0;\n}\n',
        "typedef struct {\n    char name[32];\n    int age;\n} person_t;\n\nvoid birthday(person_t *p) {\n    p->age++;\n}\n",
        "#define ARRAY_LEN(a) (sizeof(a) / sizeof((a)[0]))\nstatic const int primes[] = { 2, 3, 5, 7 };\n",
        "int gcd(int a, int b) {\n    while (b != 0) {\n        int t = b;\n        b = a % b;\n        a = t;\n    }\n    return a;\n}\n",
        'void *xmalloc(size_t n) {\n    void *p = malloc(n);\n    if (!p) {\n        fprintf(stderr, "oom\\n");\n        exit(1);\n    }\n    return p;\n}\n',
        "struct stack {\n    int top;\n    int items[64];\n};\n\nint pop(struct stack *s) {\n    return s->items[--s->top];\n}\n",
        "#include <ctype.h>\n\nvoid upper(char *s) {\n    for (; *s; s++)\n        *s = toupper((unsigned char)*s);\n}\n",
        "int new = 1;\nint class_id = 2;\nint delete_count = new + class_id;\n",
        "#ifdef _WIN32\n#define SEP '\\\\'\n#else\n#define SEP '/'\n#endif\n",
        'enum state { IDLE, RUNNING, DONE };\n\nconst char *name(enum state s) {\n    switch (s) {\n    case IDLE: return "idle";\n    case RUNNING: return "running";\n    default: return "done";\n    }\n}\n',
    ],
    "cpp": [
        "#include <iostream>\n#include <vector>\n\nint main() {\n    std::vector<int> v{1, 2, 3};\n    for (int x : v) std::cout << x << '\\n';\n}\n",
        "template <typename T>\nclass Matrix {\npublic:\n    Matrix(int r, int c) : rows_(r), cols_(c) {}\n    int rows() const { return rows_; }\nprivate:\n    int rows_, cols_;\n};\n",
        "std::string join(const std::vector<std::string> &parts, const std::string &sep) {\n    std::string out;\n    for (size_t i = 0; i < parts.size(); ++i) {\n        if (i) out += sep;\n        out += parts[i];\n    }\n    return out;\n}\n",
        "namespace geo {\nstruct Point { double x, y; };\ndouble dist(const Point &a, const Point &b);\n}\n",
        "struct S {\n    int f() { return 1; }\n};\n",
        "void inc(int &r) {\n    r += 1;\n}\n",
        "auto cmp = [](const auto &a, const auto &b) { return a.size() < b.size(); };\n",
        "class Logger {\npublic:\n    virtual void log(const std::string &m) = 0;\n    virtual ~Logger() {}\n};\n",
        "#include <memory>\nstd::shared_ptr<Node> make(int v) {\n    return std::make_shared<Node>(v);\n}\n",
        "enum class Level { Low, High };\nconstexpr int limit(Level l) { return l == Level::Low ? 1 : 10; }\n",
    ],
}
