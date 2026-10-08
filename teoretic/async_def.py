import requests
import time
import asyncio
import aiohttp


urls = [
    'https://httpbin.org/delay/2',
    'https://httpbin.org/delay/2',
    'https://httpbin.org/delay/2'
]

def fetch_sing(fetch):
    print(f"Запрашиваю URL: {fetch}")
    requests.get(fetch)
    print(f"Запрос к {fetch} завершен")

start = time.time()
for url in urls:
    fetch_sing(url)
end = time.time()

print(f"\nСинхронное выполнение заняло: {end - start:.2f} секунд.")


async def fetch_sing_async(session, fetch):
    print(f"Запрашиваю URL: {fetch}")
    async with session.get(fetch) as response:
        await response.text()
        print(f"Запрос к {fetch} завершен")

async def main():
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_sing_async(session, url) for url in urls]
        await asyncio.gather(*tasks)

start = time.time()
asyncio.run(main())
end = time.time()
print(f"\nАсинхронное выполнение заняло: {end - start:.2f} секунд.")


async def make_coffee():
    print("Начинаю делать кофе")
    await asyncio.sleep(3)
    print("Кофе готов!")


async def toast_bread():
    print("Начинаю делать тост")
    await asyncio.sleep(2)
    print("Тост готов!")


async def main():
    start_time = time.time()

    # Создаем "корзину" задач, которые должны выполниться одновременно
    # asyncio.gather запускает их все и ждет, пока последняя не завершится
    await asyncio.gather(make_coffee(), toast_bread())

    end_time = time.time()
    print(f"Завтрак приготовлен за {end_time - start_time:.2f} секунд")


asyncio.run(main())