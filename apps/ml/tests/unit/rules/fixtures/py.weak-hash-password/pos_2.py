import hashlib


def make_digest(user, token):
    return hashlib.sha1(token.encode()).hexdigest()
