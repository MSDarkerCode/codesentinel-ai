function outer() {
  const a = 1;
  function inner() {
    const b = 2;
    return b;
  }
  return inner() + a;
}
