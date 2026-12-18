function load(url) {
  fetch(url).then((r) => r.json()).catch(report);
}
