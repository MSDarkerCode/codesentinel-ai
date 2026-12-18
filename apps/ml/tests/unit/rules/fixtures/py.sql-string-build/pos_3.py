def rename(cursor, new, old):
    cursor.execute("UPDATE users SET name = '{}' WHERE name = '{}'".format(new, old))
