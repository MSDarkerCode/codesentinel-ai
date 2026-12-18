def parse(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        pass
    return 0
