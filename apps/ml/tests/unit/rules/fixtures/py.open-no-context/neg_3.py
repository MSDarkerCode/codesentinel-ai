class Log:
    def __init__(self, path):
        self.handle = open(path, "a")


def make(path):
    return open(path)
