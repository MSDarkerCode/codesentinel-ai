function read(text) {
  try {
    return JSON.parse(text);
  } catch (error) {
    console.error(error);
  }
}
