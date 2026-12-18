function copy(items) {
  const out = [];
  items.forEach((item, i) => {
    out[i] = item;
  });
  return out;
}
