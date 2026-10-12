import time

import requests
import aiohttp
import asyncio
urls = ["https://quotes.toscrape.com/page/1/","https://quotes.toscrape.com/page/2/","https://quotes.toscrape.com/page/3/","https://quotes.toscrape.com/page/4/","https://quotes.toscrape.com/page/5/"]
def check_url(url):
    try:
        response = requests.get(url)
        return response
    except Exception as e :
        print(e)
        raise  e

def main():
    start_time = time.time()
    responses = []
    for url in urls:
        response = check_url(url)
        responses.append(response)
    end_time = time.time()
    print(f"Время выполнения синхронных запросов, {end_time - start_time}")

async def check_url1(url ,session):
    try:
        async with session.get(url) as response:
            return response
    except Exception as e :
        print(e)
        raise e

async def main2():
    start_time = time.time()
    async with aiohttp.ClientSession() as session:
        tasks = [check_url1(url,session) for url in urls]
        responses = await asyncio.gather(*tasks)
        end_time = time.time()
    print(f"Время выполнения синхронных запросов, {end_time - start_time}")

if __name__ == "__main__":
    main()
    asyncio.run(main2())
