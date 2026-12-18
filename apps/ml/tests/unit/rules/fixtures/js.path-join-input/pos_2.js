const fs = require("fs");
const path = require("path");
function load(name) {
  return fs.readFileSync(path.join("/srv/uploads", name));
}
