def first_line(path):
    handle = open(path)
    try:
        return handle.readline()
    finally:
        handle.close()
