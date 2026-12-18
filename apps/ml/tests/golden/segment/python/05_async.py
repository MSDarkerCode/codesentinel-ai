async def fetch(url):
    r = await get(url)
    return r.text
