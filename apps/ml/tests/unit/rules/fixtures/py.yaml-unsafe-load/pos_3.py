import yaml


def read_config(text):
    return yaml.unsafe_load(text)
