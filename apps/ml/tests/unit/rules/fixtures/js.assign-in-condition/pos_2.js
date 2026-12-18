function drain(queue, item) {
  while (item = queue.pop()) {
    use(item);
  }
}
