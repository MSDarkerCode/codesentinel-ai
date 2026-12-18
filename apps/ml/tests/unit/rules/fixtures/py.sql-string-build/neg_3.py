QUERY = "SELECT * FROM users WHERE id = ?"


def find(cursor, user_id):
    cursor.execute(QUERY, (user_id,))
