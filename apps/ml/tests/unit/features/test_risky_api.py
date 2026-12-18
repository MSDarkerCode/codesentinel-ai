"""Risky-API features 28-35, values computed by hand against `api_lists.v1.json`."""

from __future__ import annotations

from tests.unit.features.helpers import only, vector

C = """\
void f(char *s, char *fmt) {
  char b[8];
  strcpy(b, s);
  memcpy(b, s, 3);
  printf(fmt);
  printf("ok");
  sprintf(b, fmt, s);
  snprintf(b, 8, "%s", s);
  system(s);
  FILE *h = fopen(s, "r");
  fopen("a.txt", "r");
  int r = rand();
}
"""
PYTHON = """\
def p(q, name, raw):
    os.system(q)
    subprocess.run(q, shell=True)
    subprocess.run(q)
    eval(raw)
    pickle.loads(raw)
    yaml.load(raw)
    yaml.load(raw, Loader=yaml.SafeLoader)
    cur.execute("SELECT * FROM t WHERE n = '" + name + "'")
    cur.execute(f"SELECT {name}")
    cur.execute("SELECT 1")
    cur.execute("SELECT %s" % name)
    cur.execute("SELECT {}".format(name))
    open(name)
    open("fixed.txt")
    random.random()
"""
JAVASCRIPT = """\
function j(a, b) {
  eval(a);
  new Function(a);
  child_process.exec(a);
  setTimeout("x()", 5);
  setTimeout(a, 5);
  re.exec(a);
  el.innerHTML = a;
  document.write(a);
  el.insertAdjacentHTML("beforeend", a);
  const q = <div dangerouslySetInnerHTML={a} />;
  db.query("SELECT " + a);
  db.query(`SELECT ${a}`);
  db.query("SELECT 1");
  fs.readFile(a, cb);
  fs.readFileSync("x");
  Math.random();
  node.unserialize(a);
}
"""
NAMES = (
    "api_copy",
    "api_format",
    "api_exec",
    "api_deserialize",
    "api_sql_concat",
    "api_file",
    "api_random",
    "api_html_sink",
)


def test_c_risky_apis() -> None:
    # copy: strcpy, memcpy, sprintf. format: printf(fmt) and sprintf(b, fmt, s) have a variable
    # format; printf("ok") and snprintf(.., "%s", ..) do not. exec: system. file: fopen(s, ..).
    assert only(vector(C, "c"), *NAMES) == {
        "api_copy": 3,
        "api_format": 2,
        "api_exec": 1,
        "api_deserialize": 0,
        "api_sql_concat": 0,
        "api_file": 1,
        "api_random": 1,
        "api_html_sink": 0,
    }


def test_python_risky_apis() -> None:
    # exec: os.system, subprocess.run(shell=True), eval (subprocess.run(q) is not).
    # deserialize: pickle.loads, yaml.load(raw) (the SafeLoader call is not).
    # sql: "+", f-string, "%" and .format (the literal is not). file: open(name).
    assert only(vector(PYTHON, "python"), *NAMES) == {
        "api_copy": 0,
        "api_format": 0,
        "api_exec": 3,
        "api_deserialize": 2,
        "api_sql_concat": 4,
        "api_file": 1,
        "api_random": 1,
        "api_html_sink": 0,
    }


def test_javascript_risky_apis() -> None:
    # exec: eval, new Function, child_process.exec, setTimeout("x()") (re.exec is not).
    # html: innerHTML =, document.write, insertAdjacentHTML, dangerouslySetInnerHTML.
    # sql: "+" and a template literal. file: fs.readFile(a). deserialize: x.unserialize.
    assert only(vector(JAVASCRIPT, "javascript"), *NAMES) == {
        "api_copy": 0,
        "api_format": 0,
        "api_exec": 4,
        "api_deserialize": 1,
        "api_sql_concat": 2,
        "api_file": 1,
        "api_random": 1,
        "api_html_sink": 4,
    }


def test_reading_inner_html_is_not_a_sink() -> None:
    assert vector("function f(el) { return el.innerHTML; }\n", "javascript")["api_html_sink"] == 0


def test_a_method_named_like_a_c_api_on_an_object_is_not_a_call_to_it() -> None:
    assert vector("void f(Buf *b) { b->strcpy(1); }\n", "c")["api_copy"] == 0


def test_language_mask_zeroes_the_features_that_do_not_apply() -> None:
    # `eval(x)` in C is not a C exec call, and rows 28/29 are C/C++ only.
    values = vector("def f(x):\n    return strcpy(x, x)\n", "python")
    assert values["api_copy"] == 0
