import os


def run(name):
    cmd = f"ls {name}"
    return os.popen(cmd).read()
