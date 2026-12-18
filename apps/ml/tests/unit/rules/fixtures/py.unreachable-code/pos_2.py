def check(value):
    if value < 0:
        raise ValueError("negative")
        value = 0
    return value
