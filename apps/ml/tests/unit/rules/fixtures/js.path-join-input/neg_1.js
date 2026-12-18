const fs = require("fs");
function config() {
  return fs.readFileSync("/etc/app.json");
}
