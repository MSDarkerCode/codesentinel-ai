const { exec } = require("child_process");
function archive(name) {
  exec("tar czf out.tgz " + name);
}
