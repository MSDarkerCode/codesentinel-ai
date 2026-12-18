const cp = require("child_process");
function ping(host) {
  return cp.execSync(`ping -c 1 ${host}`);
}
