const fs = require("fs");
const path = require("path");
function load(name) {
  const full = path.resolve("/srv/uploads", name);
  if (!full.startsWith("/srv/uploads")) throw new Error("bad path");
  return fs.readFileSync(path.join("/srv/uploads", name));
}
