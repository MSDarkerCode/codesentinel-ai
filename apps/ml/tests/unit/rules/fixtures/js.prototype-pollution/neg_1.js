function merge(target, source) {
  for (const key in source) {
    if (key === "__proto__") continue;
    target[key] = source[key];
  }
  return target;
}
