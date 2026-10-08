import aiohttp
import asyncio
from bs4 import BeautifulSoup
url= "https://quotes.toscrape.com/page/"
async def fetch(url, session:aiohttp.ClientSession, sem:asyncio.Semaphore):
    async with sem:
        try:
            async with session.get(url, timeout=5) as response:
                if response.status != 200:
                    print(f"Ошибка, {url}, вернул статус {response.status}")
                    return []
                html = await response.text()
                soup = BeautifulSoup(html, "html.parser")
                page_data = []
                for qoute_block in soup.find_all("div", class_="quote"):
                    text = qoute_block.find("span", class_="text").get_text(separator=" ", strip=True).strip("“”")
                    author = qoute_block.find("small", class_="author").get_text(separator=" ")
                    page_data.append({"author": author, "text": text})
                return page_data
        except Exception as e:
            print(f"Ошибка, {e} ")
            return []

async def main():
    base_url = "https://quotes.toscrape.com/page/"
    urls = [f"{base_url}{str(i)}/" for i in range(1, 11)]
    sem = asyncio.Semaphore(3)
    async with aiohttp.ClientSession() as session:
        tasks = [asyncio.create_task(fetch(url, session, sem)) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for i, result in enumerate(results):
            for res in result:
                print(f"Страница {i}, результат {res}")


asyncio.run(main())