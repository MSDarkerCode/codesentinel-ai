import pickle


def read_session(blob):
    return pickle.loads(blob)
