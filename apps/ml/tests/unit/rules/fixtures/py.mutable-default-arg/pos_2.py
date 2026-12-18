def count(words, seen: set = set()):
    seen.update(words)
    return len(seen)
