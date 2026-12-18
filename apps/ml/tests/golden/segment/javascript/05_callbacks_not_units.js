items.forEach(function (item) {
  console.log(item);
  item.seen = true;
});
const total = items.reduce((acc, it) => acc + it.price, 0);
