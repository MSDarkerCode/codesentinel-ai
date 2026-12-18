class Stack:
    def __init__(self):
        self.items = []
        self.size = 0

    def push(self, v):
        self.items.append(v)
        self.size += 1
