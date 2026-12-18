def load(path):
    try:
        return open(path).read()
    except BaseException as error:
        print(error)
        return None
