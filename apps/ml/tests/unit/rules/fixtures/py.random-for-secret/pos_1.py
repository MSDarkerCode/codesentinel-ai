import random
import string


def make_token():
    return "".join(random.choice(string.ascii_letters) for _ in range(24))
