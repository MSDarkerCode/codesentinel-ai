import httpx


def send(url, body):
    return httpx.post(url, json=body, verify=False)
