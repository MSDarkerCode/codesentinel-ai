import logging


def close(handle):
    try:
        handle.close()
    except OSError:
        logging.warning("close failed")
