function show(box, message) {
  box.innerHTML = DOMPurify.sanitize(message);
}
