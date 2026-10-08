import asyncio
import queue
import random

import aiohttp
from bs4 import BeautifulSoup

async def producer(urls:list, queue: asyncio.Queue, consumer_count: int)->None:
    for url in urls:
        print(f"Кладем {url} в очередь")
        await queue.put(url)
    for i in range(consumer_count):
        await queue.put(None)

async def consumer(name:str, queue: asyncio.Queue[str|None], session: aiohttp.ClientSession)->list:
    page_data = []
    while True:
        url = await queue.get()
        try:
            if url is None:
                print(f"{name}, получил маркер окончания")
                break

            print(f"{name} Делаю парсинг сайта,{url}")
            async with session.get(url, timeout=5) as response:
                if response.status != 200:
                    print(f"[{name}] Ошибка: {url} вернул статус {response.status}")
                    break
                html = await response.text()
                soup = BeautifulSoup(html, "html.parser")
                for quote_block in soup.find_all("div", class_="quote"):
                    text = quote_block.find("span", class_="text").get_text(separator=" ", strip=True).strip("“”")
                    author = quote_block.find("small", class_="author").get_text(separator=" ")
                    page_data.append({"author": author, "text": text})
        except Exception as e:
            print(f"Ошибка {e}")
            return []
        finally:
            queue.task_done()
    return page_data

async def main():
    queue = asyncio.Queue()
    base_url = "https://quotes.toscrape.com/page/"
    urls = [f"{base_url}{str(i)}/" for i in range(1, 11)]

    async with aiohttp.ClientSession() as session:
        await producer(urls, queue=queue, consumer_count=3)
        tasks = [
            asyncio.create_task(consumer("Рабочий 1", queue, session)),
            asyncio.create_task(consumer("Рабочий 2", queue, session)),
            asyncio.create_task(consumer("Рабочий 3", queue, session))
        ]
        await queue.join()
        results = await asyncio.gather(*tasks)
        for i,result in enumerate(results):
            for res in result:
                print(f"Рабочий {i}, результат {res}")
asyncio.run(main())


