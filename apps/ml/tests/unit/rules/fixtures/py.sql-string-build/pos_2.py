def remove(db, user_id):
    db.execute("DELETE FROM users WHERE id = " + user_id)
