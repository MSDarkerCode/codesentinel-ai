function makeAdder(body) {
  return new Function("a", "b", body);
}
