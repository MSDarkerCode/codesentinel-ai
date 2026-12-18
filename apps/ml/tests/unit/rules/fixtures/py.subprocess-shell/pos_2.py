import subprocess


def listing(path):
    return subprocess.getoutput(f"ls {path}")
