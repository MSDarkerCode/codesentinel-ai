def load(path):
    try:
        return open(path).read()
    except Exception as error:
        print(error)
        return None
