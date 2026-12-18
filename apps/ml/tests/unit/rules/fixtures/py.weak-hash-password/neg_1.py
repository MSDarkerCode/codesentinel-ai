import hashlib


def file_checksum(data):
    return hashlib.md5(data).hexdigest()
