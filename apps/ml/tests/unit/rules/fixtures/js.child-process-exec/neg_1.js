const { execFile } = require("child_process");
function archive(name) {
  execFile("tar", ["czf", "out.tgz", name]);
}
