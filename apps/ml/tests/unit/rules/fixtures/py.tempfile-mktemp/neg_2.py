import tempfile


def scratch_fd():
    return tempfile.mkstemp()
