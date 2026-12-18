const path = require("path");
function target(req) {
  return path.join("/srv/uploads", req.params.name);
}
