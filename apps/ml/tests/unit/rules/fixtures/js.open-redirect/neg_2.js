function go(req, res) {
  const target = allowed.get(req.query.next) || "/";
  res.redirect(target);
}
