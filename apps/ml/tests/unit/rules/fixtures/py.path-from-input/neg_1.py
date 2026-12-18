import os


def read_upload(name):
    path = os.path.realpath(os.path.join("/srv/uploads", name))
    if not path.startswith("/srv/uploads/"):
        raise ValueError("outside the upload folder")
    with open(os.path.join("/srv/uploads", name)) as handle:
        return handle.read()
