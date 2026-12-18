const fs = require("fs");
function download(req, res) {
  res.send(fs.readFileSync(req.query.file));
}
