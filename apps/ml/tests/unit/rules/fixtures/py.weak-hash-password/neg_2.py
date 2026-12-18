import hashlib


def store_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200000)
