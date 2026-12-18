import os


def read_upload(name):
    with open(os.path.join("/srv/uploads", name)) as handle:
        return handle.read()
