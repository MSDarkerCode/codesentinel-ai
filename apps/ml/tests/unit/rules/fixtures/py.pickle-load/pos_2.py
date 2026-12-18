import shelve


def open_cache(path):
    return shelve.open(path)
