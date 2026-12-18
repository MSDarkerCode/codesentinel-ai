function go(req, res) {
  res.redirect(302, req.body.returnTo);
}
