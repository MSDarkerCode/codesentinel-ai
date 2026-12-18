import random


def helper(size):
    password = random.randint(0, 10 ** size)
    return password
