function close(handle) {
  try {
    handle.close();
  } catch (error) {
    // already closed
  }
}
