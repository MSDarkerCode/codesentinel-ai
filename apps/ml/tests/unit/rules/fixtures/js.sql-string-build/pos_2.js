function remove(db, id) {
  return db.execute(`DELETE FROM items WHERE id = ${id}`);
}
