import tempfile


def scratch():
    handle = tempfile.NamedTemporaryFile(suffix=".txt")
    return handle
