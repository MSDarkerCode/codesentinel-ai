function hoisted() {
  return helper();
  function helper() {
    return 1;
  }
}
